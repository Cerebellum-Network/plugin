# Lifecycle: create, exec, files, events, usage

Docs (`https://docs.<domain>`, see [network.md](network.md)): `/sandboxes/run-commands.md`, `/sandboxes/files-and-logs.md`,
`/sandboxes/events-and-webhooks.md`, `/sandboxes/resources-and-billing.md`, `/sandboxes/usage.md`.

## Create

| Option (CLI / SDK) | Notes |
|---|---|
| `--image` / `image=` | any public image; private: `--registry-credential` (a `registry` secret) |
| `--cpu`, `--memory` / `cpu=`, `memory=` | the request: guaranteed and billed while it runs (default 0.25 vCPU, 128 MiB) |
| `--cpu-limit`, `--memory-limit` | the most it may use; use above the request is billed as used; reaching the memory limit ends it (exit kind `oom`) |
| `--disk` / `disk=` | writable disk in MiB (default 512); `/tmp` is in memory |
| `--timeout` / `timeout=` | seconds (CLI also `10m`, `1h`); default 300; 0 = none |
| `--idle-timeout` / `idle_timeout=` | ends it after that long with no exec or file call |
| `--env K=V` / `env=` | not secret: never a key |
| `--label k=v` / `labels=` | find, filter and bill runs; an agent's sandboxes always get `agent=<name>` ([the rule](../SKILL.md#label-every-agents-sandboxes)); the `cere.` prefix is reserved, except `cere.agent` for an agent's own secrets ([egress-and-secrets.md](egress-and-secrets.md#secrets)) |
| `--retain PATH` / `retain=cere.Retain([...], on="any", ttl_s=86400)` | files readable after the end, up to 64 MiB, 24 h by default |
| `--idempotency-key` / `idempotency_key=` | a retried create answers the same sandbox |
| `--workdir` | default `/workspace` |

`create` waits until the sandbox runs (`starting` → `running`), usually 1 to 15 s (image pull). Sizing for Python
agents: 0.5 vCPU / 512 MiB request, 1 vCPU / 1 GiB limit is enough for an agent framework and pip; Node and
Claude Code want 1 vCPU / 1 GiB and 2 to 3 GiB disk.

## Exec and files

- `cere sandbox exec ID [--env K=V] [--workdir] [--timeout] -- cmd...` streams and exits with the command's code;
  `--stdin` pipes local stdin (`cere sandbox exec $ID --stdin -- python - < script.py`).
- Exec timeout: default 1 h, 0 = none. At the timeout the call answers `timed_out` but the command is not killed.
- Detached: `cere sandbox exec ID --detach [--idempotency-key K] -- cmd` → exec id; `cere sandbox attach ID EX`,
  `exec-status`, `execs`. SDK: `ex = sb.exec(..., detach=True)`, `ex.stream()`, `ex.output()`, `ex.wait()`,
  `sb.get_exec(id)`. At most 16 at once; the node keeps the last 4 MiB of each stream.
- Files: `cere sandbox put ID LOCAL REMOTE` (≤ 16 MiB, parents created), `get-file ID REMOTE [LOCAL]`;
  `sb.write_file`, `sb.read_file`. After the end only retained files are readable (410 `file_gone` otherwise).
- Logs of the main process: `cere sandbox logs ID` (kept 10 min after the end).

## Terminate

`cere sandbox terminate ID [--retain path,...]`, `sb.terminate(retain=[...], reason="...")`. The reason (≤ 120
chars) becomes `exit_reason: terminated by API: <reason>`; use it to record the run's outcome. Idempotent.

Exit kinds: `main_exited`, `timeout`, `idle_timeout`, `oom`, `memory_reclaimed`, `disk_limit`,
`insufficient_balance`, `terminated`, `failed`, `lost`.

## Events and webhooks

- `cere events [--follow | --wait S] [--after CURSOR] [--type sandbox.running|sandbox.exited|exec.exited] [--label k=v]`;
  SDK `cere.events`. At-least-once: dedupe on `id`; cursors last 72 h.
- `cere webhook create` registers an `https://` URL (signing secret from stdin); deliveries are signed
  `webhook-signature: v1,<HMAC-SHA256>`; verify with `cere.webhooks` helpers. Retries with backoff for ~1 day.

## Usage and limits

- `cere sandbox usage ID` (live while it runs), `cere usage --sandbox ID`, `cere usage summary --label agent=X`.
- The node writes a usage record a minute and a final one up to a minute after the end; wait for it before
  summing (the job template does).
- Billed = max(request, use) per sample: an idle sandbox costs its request.
- `cere limits`: active sandboxes per bucket (default 20). A create over it: 409 `limit_active_sandboxes`.
- Model tokens are billed by the inference gateway, not in sandbox usage; take them from the model's `usage`
  field (the agent should print them).
