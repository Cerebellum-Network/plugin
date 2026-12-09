# cere

The Cere plugin for Claude Code. Tell Claude "build me an agent that …" and it builds the agent, deploys it to a
Cere sandbox, runs it and shows you the platform's proof: the sandbox, every request it made through the egress
proxy, and what it was billed. The agent runs fully on Cere: sandboxes for compute, Cere inference for models,
Cere storage for files.

## What Claude can do with it

| Skill | Claude uses it to |
|---|---|
| `build-agent` | pick the agent's shape (a job, a service with an HTTP/MCP/A2A API, a live WebSocket agent), pick a framework (OpenAI Agents SDK, LangGraph, Google ADK, Strands, Mastra, FastMCP, Pipecat, or none), write it, deploy it and prove it works |
| `sandboxes` | create sandboxes, move files, exec (streamed or detached), egress rules and secrets, ports and connect tokens, events, webhooks, usage, and debug errors |
| `inference` | call `glm-5.3`, `glm-5.3-flash` and `parakeet-tdt-0.6b-v3` through the OpenAI- and Anthropic-compatible gateway, with the key added by the egress proxy |
| `storage` | use Cere storage through its S3-compatible API without putting S3 secrets in a sandbox |
| `verify` | prove a run from the platform's records: exit reason, egress log, credential use, billed usage; leave nothing running |

A `PreToolUse` hook refuses any tool call that would put a real key into a sandbox (an API key literal, the login
token, a secret-named `--env`). On Cere the sandbox holds a placeholder and the egress proxy adds the credential.

The drivers Claude starts from are in `skills/build-agent/templates/`: `job/run.py` (run to completion, keep the
outputs, print the proof) and `service/serve.py` (`up`, `status`, `logs`, `token`, `down`).

## Before you start

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install cere==0.1.18          # the cere CLI and Python SDK
cere login                        # opens the Developer Console; approve with your wallet
cere secret set ddc-inference --from-login   # the model key, held by the egress proxy; again after each login
```

The bucket you log in with pays for the sandboxes and the model calls. Claude checks all of this itself
(`cere version`, `cere whoami`, `cere secret list`) and tells you what is missing.

## Install

See the [repository README](../../README.md#install).

## Then ask

- "Build me an agent that reads a public GitHub repo's open issues and writes a prioritised triage report, running on Cere."
- "Build an MCP server on Cere that answers questions about a URL."
- "Make a voice assistant on Cere that I talk to in the browser."
- "Expose my LangGraph agent as an A2A agent on Cere."
- "Did my run in sb-… work, and what did it cost?"

## Limits today (devnet)

- Services are reached at the sandbox ingress, `https://<port>-<id>.sbx.compute.dev.ddcdragon.com` (HTTP, SSE,
  WebSocket), private by default behind a connect token.
- The any-host egress rule (`*`) is live on devnet. With cere 0.1.18 it is `--allow '*:GET'` or a rule; the
  `--allow-any-host` flag and `cere.Allow.any_host()` come with the next release.
- cere 0.1.18 has no CLI or SDK wrapper for ports and connect tokens; the service driver calls the API.
- Cere serves no text-to-speech model.

Docs: https://docs.compute.dev.ddcdragon.com (machine-readable index: `/llms.txt`).
