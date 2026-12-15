# Network: endpoints and versions

Today Cere's developer platform (sandboxes, inference, storage) runs on Cere's developer network, **devnet**. Every
URL in this plugin is devnet's. Another network has its own domain: the hosts below keep their first label and change
the rest. This page is the only place the plugin spells out the domain; skills write `<domain>`.

| Setting | Devnet value |
|---|---|
| `<domain>` (`CERE_DOMAIN`) | `compute.dev.ddcdragon.com` |

| Endpoint | URL | Use |
|---|---|---|
| Sandbox API | `https://agent-gateway.<domain>/v1`, also at `https://api.<domain>/v1` | what `cere` and the SDK call; `cere whoami` shows it as `api` (0.1.18 defaults to `agent-gateway.`; later releases to `api.`) |
| Inference, OpenAI-compatible | `https://inference-gateway.<domain>/openai/v1` | `OPENAI_BASE_URL` |
| Inference, Anthropic-compatible | `https://inference-gateway.<domain>/anthropic` | `ANTHROPIC_BASE_URL` |
| Inference, native | `https://inference-gateway.<domain>/api/v1/inference` | speech, speaker and audio models, image decisions: `{"model": {"alias": ...}, "input": {...}}` ([../../inference/references/models.md](../../inference/references/models.md)) |
| Models (public, no key) | `https://inference-gateway.<domain>/api/v1/models` | which models exist and are `available` |
| Inference limits (with a key) | `https://inference-gateway.<domain>/api/v1/limits` | your calls in flight per model and each model's ceiling |
| Sandbox ingress | `https://<port>-<sandbox id>.sbx.<domain>/<path>` (and `wss://`) | a server in a sandbox |
| S3-compatible storage | `https://ddc-s3-gateway.<domain>`, region `eu-central-1` | storage |
| Developer Console | `https://developer.<domain>` | account, deposit, access tokens, S3 credentials, billing |
| Docs | `https://docs.<domain>` (index for agents: `/llms.txt`; every page as `<path>.md`) | retrieval |

The docs page `/reference/clusters.md` lists the same endpoints and how to point the CLI at another cluster.

## How the code finds the network

- The `cere` CLI and SDK use the saved login's API URL (`CERE_API_URL` overrides it). `cere whoami` prints it.
- The templates derive `<domain>` from that API URL (`api.<domain>` or `agent-gateway.<domain>`), or read `CERE_DOMAIN` when set,
  and build `inference-gateway.<domain>` and `sbx.<domain>` from it. Agent code never names a host: it reads
  `OPENAI_BASE_URL` (and `PUBLIC_URL` for a service) from the environment the driver sets.
- In a shell, take it from the login once and write `inference-gateway.${CERE_DOMAIN}` (with braces: in zsh `$VAR:x` is a modifier):
  `CERE_DOMAIN=$(cere whoami | awk '/^api/ {sub("https://(api|agent-gateway)\\.", "", $2); print $2}')`. Use plain
  `cere whoami`: `cere --json whoami` includes the login token.

## Versions

| Tool | Version the skills are written for |
|---|---|
| `cere` CLI and Python SDK | 0.1.18 (`pip install cere`; `cere version`). Newer releases may add commands; check `--help`. |
| Python | 3.9 or newer on the developer's machine; the sandbox images choose their own |
| Claude Code | tested with 2.1.340 |

Features merged in the platform's source but not in a release are named as "newer than 0.1.18" and always come
with what to use today.
