---
name: sandboxes
description: Operate Cere sandboxes with the cere CLI or the cere Python SDK - create, upload and download files, exec (streamed or detached), logs, retained files, lifecycle events and webhooks, usage and limits, egress rules and secrets (credentials the egress proxy adds, placeholders, the any-host rule), ports, visibility and connect tokens at the sandbox ingress. Use when someone wants to run code or commands in a Cere sandbox, let a sandbox reach a host or use an API key, open a port, read a sandbox's egress log or usage, or debug a Cere sandbox error (403 refused, 409 not_running, limit_active_sandboxes, insufficient_balance).
---

# Cere sandboxes

A sandbox is a gVisor container on a node of a Cere cluster, billed to the login's bucket while it runs. It
reaches only the hosts its egress rules allow, through the egress proxy, which adds the credentials those rules
name: the credential never enters the sandbox.

**Prefer retrieval.** `cere <command> --help` (every command has examples), `--json` on any command for the API's
JSON, `python -c "import cere; help(cere.Sandbox)"`, and the docs index `https://docs.<domain>/llms.txt` (pages as
`<path>.md`: `/sandboxes/run-commands.md`, `/sandboxes/network-access.md`, `/sandboxes/credentials.md`,
`/reference/http-api.md`). This skill names what exists; the help text has the exact flags. The network, its hosts
and the versions: [references/network.md](references/network.md).

## The loop

```sh
CERE_DOMAIN=$(cere whoami | awk '/^api/ {sub("https://(api|agent-gateway)\\.", "", $2); print $2}')   # the login's network
GW=inference-gateway.${CERE_DOMAIN}
ID=$(cere sandbox create --image python:3.12-slim --timeout 600 -q --label agent=demo \
  --allow pypi.org:GET:/simple/ --allow files.pythonhosted.org:GET:/packages/ \
  --allow "${GW}:POST:/openai/v1:ddc-inference")   # braces: in zsh "$GW:P..." is a modifier
cere sandbox put $ID ./agent.py /workspace/agent.py
cere sandbox exec $ID -- pip install -q openai==1.109.1
cere sandbox exec $ID --env OPENAI_BASE_URL=https://${GW}/openai/v1 --env OPENAI_API_KEY=placeholder \
  --env MODEL=glm-5.3 -- python /workspace/agent.py
cere sandbox get-file $ID /workspace/out.json ./out.json
cere egress log --sandbox $ID          # every request, allowed or refused, and the credential added
cere sandbox terminate $ID
```

Without `OPENAI_BASE_URL` the openai client calls `api.openai.com`, which the proxy refuses. Use plain
`cere whoami`, never `cere --json whoami`: the JSON form includes the login token.

Python: `sb = cere.Sandbox.create(image=..., timeout=..., egress=[cere.Allow(...)], env=..., labels=...,
retain=cere.Retain([...]))`, `sb.write_file`, `sb.exec(...)` (`.stdout` iterates lines, `.output()`, `.wait()`),
`sb.exec(..., detach=True)` → `Exec` (`.stream()`, `.output()`, `.wait()`), `sb.read_file`, `sb.terminate(reason=)`.

Always: an explicit `--timeout`, the agent's label (below), terminate in a `finally`, and check
`cere sandbox list --status running` at the end.

## Label every agent's sandboxes

Every sandbox that runs an agent gets the label `agent=<name>`, with the same name on every run: lower-case letters,
digits and `-`, one name per agent. That label finds the agent's runs (`cere sandbox list --label agent=<name>`) and
adds up their cost (`cere usage summary --label agent=<name>`).

- Add other labels beside it when they help: `user=<id>`, `run=<id>`, `schedule=daily`. Repeat `--label` to filter by
  several; all must match.
- A plain script or a setup check is not an agent and needs no `agent` label.
- Sandboxes started by this plugin's drivers before 0.4.0 carry `app=<name>` instead. Look for both when you clean up
  or total an older project, and change `labels=` in its driver to `agent`.

## Pick the reference

| Task | Read |
|---|---|
| allow hosts, give a sandbox an API key without it seeing the key, the `*` rule, change rules while it runs | [references/egress-and-secrets.md](references/egress-and-secrets.md) |
| expose a port, connect tokens, public vs private, WebSocket in | [references/ports-and-ingress.md](references/ports-and-ingress.md) |
| detached exec, retained files, events, webhooks, usage, limits, idempotency | [references/lifecycle.md](references/lifecycle.md) |
| an error code or a refused request | [references/troubleshooting.md](references/troubleshooting.md) |
| hosts, the network (devnet), versions | [references/network.md](references/network.md) |

## Rules

- **Never a real secret inside a sandbox**: not in `--env`, `env=`, files (no `cere sandbox put .env`), command lines
  or images. Store it (`cere secret set`, bound to its hosts) or pass it per sandbox (`--secrets-file`,
  `secrets=[cere.Secret.bearer(...)]`, from the developer's machine), and name it in an egress rule. In the sandbox
  the code sends nothing, a placeholder (`placeholder`), or `cere:<name>` in placeholder mode.
- **Never print or ask for a secret.** Have the user put it in an environment variable in their own shell and
  pipe it: `printenv GITHUB_TOKEN | cere secret set github --header Authorization --host api.github.com --bearer-stdin`.
  Report only whether it is set.
- **Narrow egress.** Methods and a `path_prefix` as small as the agent needs.
- **Terminate what you create.** A sandbox bills its CPU and memory request every second it runs. Terminate only
  sandboxes you created in this session or that carry the label of the user's agent; never someone else's.
