# cere

The Cere plugin for Claude Code. Tell Claude "build me an agent that …" and it builds the agent, deploys it to a
Cere sandbox, runs it and shows you the platform's proof: the sandbox, every request it made through the egress
proxy, and what it was billed. The agent runs fully on Cere: sandboxes for compute, Cere inference for models,
Cere storage for files.

```
/plugin install cere --marketplace Cerebellum-Network/plugin
```

Prerequisites, other ways to install, first steps and troubleshooting: the [repository README](../../README.md).

## What Claude can do with it

| Skill | Claude uses it to |
|---|---|
| `build-agent` | pick the agent's shape (a job, a service with an HTTP/MCP/A2A API, a webhook receiver, a live WebSocket agent), pick a framework (OpenAI Agents SDK, LangGraph, Google ADK, Strands, Mastra, FastMCP, Pipecat, or none), write it, deploy it and prove it works |
| `sandboxes` | create sandboxes, move files, exec (streamed or detached), egress rules and secrets, ports and connect tokens, events, webhooks, usage, and debug errors |
| `inference` | find the available models and call them through the OpenAI- and Anthropic-compatible gateway, with the key added by the egress proxy |
| `storage` | use Cere storage through its S3-compatible API without putting S3 secrets in a sandbox |
| `verify` | prove a run from the platform's records: exit reason, egress log, credential use, billed usage; leave nothing running |

Two hooks:

- **PreToolUse** (`hooks/guard_sandbox_secrets.py`) catches common ways a key could reach a sandbox and refuses
  the tool call: a key literal in a command or in a file that is uploaded to a sandbox, the login token in sandbox
  code, a secret-named or secret-valued `--env`/`env=`, the whole local environment passed in, a `.env` or key file
  uploaded or piped into a sandbox. It is a guard rail, not a guarantee; the skills keep keys out by design (on Cere
  the sandbox holds a placeholder and the egress proxy adds the credential). Its cases: `hooks/test_guard.py`.
- **SessionStart** (`hooks/check_versions.py`) says in one line when the `cere` on `PATH` is older than the skills
  need, or a newer `cere` or plugin is out (checked at most once a day; `CERE_NO_UPDATE_CHECK=1` turns it off).

The drivers Claude starts from are in `skills/build-agent/templates/`: `job/run.py` (run to completion, keep the
outputs, print the proof) and `service/serve.py` (`up`, `status`, `logs`, `token`, `down`). Both upload `agent/`
without `.env`, key or credential files, and take the network from the `cere` login (or `CERE_DOMAIN`). Complete
examples, each with a README: `skills/build-agent/examples/` (OpenAI Agents SDK job, LangGraph job, FastAPI and
FastMCP services, ADK and Strands A2A agents, a Mastra agent, a Pipecat voice agent with a browser page).

Endpoints and versions in one place: [skills/sandboxes/references/network.md](skills/sandboxes/references/network.md).
Today they are devnet's.

## Then ask

- "Build me an agent that reads a public GitHub repo's open issues and writes a prioritised triage report."
- "Build an MCP server on Cere that answers questions about a URL."
- "Make a voice assistant on Cere that I talk to in the browser."
- "Expose my LangGraph agent as an A2A agent on Cere."
- "Run this Cere job every morning." (Cere has no scheduler; Claude sets it up in your cron or CI.)
- "Did my run in sb-… work, and what did it cost?"

## Limits today (devnet)

- Services are reached at the sandbox ingress, `https://<port>-<id>.sbx.<domain>` (HTTP, SSE, WebSocket), private
  by default behind a connect token (at most 24 h).
- The any-host egress rule (`*`) works on devnet through the API: `--allow '*:GET'` or `{"host": "*", ...}` with
  cere 0.1.18. A dedicated CLI flag and SDK helper are proposed but in no release.
- cere 0.1.18 has no CLI or SDK wrapper for ports and connect tokens; the service driver calls the API.
- Cere serves no text-to-speech model, and has no scheduler.

Docs: `https://docs.<domain>` (machine-readable index: `/llms.txt`).
