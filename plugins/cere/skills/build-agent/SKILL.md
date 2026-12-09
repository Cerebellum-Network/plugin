---
name: build-agent
description: Build an agent or app that runs on Cere, deploy it to a Cere sandbox, run it and prove it works. Use when someone asks to build, make, create, port or deploy an agent, bot, assistant, worker, job, pipeline, MCP server, A2A agent, API service, voice or audio agent "on Cere", "on DDC", "in a Cere sandbox" or "with Cere inference", or names a framework (OpenAI Agents SDK, LangGraph, Google ADK, Strands, Mastra, FastMCP, Pipecat) together with Cere.
---

# Build an agent on Cere

You build the agent, deploy it to a Cere sandbox, run it and show the proof. Finish the loop yourself: an agent
that was written but never ran on Cere is not done.

**Prefer retrieval.** Flags and fields change. Check `cere <command> --help`, the SDK's docstrings
(`python -c "import cere; help(cere.Sandbox.create)"`) and the docs index
https://docs.compute.dev.ddcdragon.com/llms.txt (fetch single pages as `<path>.md`). When this skill and the
CLI disagree, trust the CLI.

## 1. Preflight (once per session)

Run these and fix what fails before writing code:

```sh
cere version                     # 0.1.18 or newer; an older cere on PATH is a common trap
cere whoami                      # bucket and login expiry; never print the token
cere secret list                 # need ddc-inference (the model key the egress proxy adds)
cere limits                      # free sandbox slots
```

- No `cere`, or older than 0.1.18: `python3 -m venv .venv && .venv/bin/pip install cere==0.1.18`, then use
  `.venv/bin/cere` and `.venv/bin/python`.
- Not logged in, or the login expired: ask the user to run `cere login` (it opens a browser). Don't try to log in
  for them.
- No `ddc-inference`, or it was stored before the last login: `cere secret set ddc-inference --from-login`. It
  stores the login token in the egress proxy, bound to the inference host. It is safe to run; it prints no value.

## 2. Pick the shape

| The user wants | Shape | Template |
|---|---|---|
| a result: a report, a file, a fix, a batch | **job**: runs to completion, then the sandbox ends | `templates/job/run.py` |
| something other programs call: HTTP API, MCP server, A2A agent, webhook receiver | **service**: a server on a port, reached at the sandbox ingress | `templates/service/serve.py` |
| live audio or a live stream: voice agent, transcription, captions | **live**: a WebSocket server, same as a service | `templates/service/serve.py` |
| "Claude Code with this prompt and these tools", no custom code | **agent definition** (experimental `cere agent run`) | docs: `/experimental/agents.md` |

Ambiguous? Pick the simplest shape that satisfies the request, say which you picked and why in one line, and go
on. Details, timeouts and auth per shape: [references/shapes.md](references/shapes.md).

## 3. Pick the framework

Use a known framework when it removes code; use none when one model call does the job. We ship no framework.

| Need | Use |
|---|---|
| a tool-using agent in Python, run as a job | OpenAI Agents SDK |
| a stateful graph, branches, retries | LangGraph |
| an A2A agent | Google ADK `to_a2a()` or Strands `A2AServer` |
| an MCP server | FastMCP |
| TypeScript | Mastra |
| voice or audio over WebSocket | Pipecat, or a plain FastAPI WebSocket |

Each recipe, with versions verified on Cere and its gotchas: [references/frameworks.md](references/frameworks.md).
Complete agents that ran on Cere, to start from: `examples/job-langgraph/`, `examples/a2a-adk/`,
`examples/a2a-strands/`, `examples/service-mastra/` (Node, with its own driver), `examples/voice-pipecat/`.
The recipes say which framework calls home and how to silence it (a refused call is harmless but shows in the log).

## 4. Write the project

Lay it out as [references/project-layout.md](references/project-layout.md) says: `agent/` is what runs in the
sandbox, `run.py` (job) or `serve.py` (service) is the driver that runs on the developer's machine. Copy the driver
from `templates/` in this skill's base directory (`templates/job/run.py`, `templates/service/serve.py`) and edit
its settings block: `APP`, `IMAGE`, `ENTRY` or `SERVER`, `PORT`, `HEALTH_PATH`, `EGRESS`, resources and timeouts.
Both were run on Cere as they are; change their steps only when the agent needs it (an npm install, a second
port).

Rules that hold for every agent:

- **No real key ever enters a sandbox.** Not in `env`, files, command arguments, the image or a `--secrets-file`
  checked into the project. Code in the sandbox uses `api_key="placeholder"` and the egress rule names the
  credential (`credential="ddc-inference"`); the proxy sets `Authorization` on the way out. A third-party key
  (GitHub, Slack, a TTS vendor) becomes a secret too: [../sandboxes/references/egress-and-secrets.md](../sandboxes/references/egress-and-secrets.md).
  Never read the cere login token into code, env or files that reach a sandbox.
- **Egress is deny-all.** List every host the agent calls, with methods and a path prefix as narrow as it needs.
  PyPI needs `pypi.org GET /simple/` and `files.pythonhosted.org GET /packages/`; npm needs
  `registry.npmjs.org GET`. When the agent must reach hosts nobody can list (pasted URLs, web research), use the
  any-host rule `{"host": "*", "methods": ["GET"]}` (live on devnet; no credential on it, keep the model rule
  beside it): [../sandboxes/references/egress-and-secrets.md](../sandboxes/references/egress-and-secrets.md#any-public-host).
- **The model is a reasoning model.** `glm-5.3` and `glm-5.3-flash` think before they answer: give
  `max_tokens` 1024 or more, or `content` comes back empty. Details: the `inference` skill.
- **Pin dependency versions** that you saw install; `pip install` without pins drifts.
- **Every sandbox has a timeout** and the driver terminates it in a `finally`. A service gets an explicit
  `--minutes` and a `down` command.

## 5. Deploy, run, prove

1. Run the driver: `python run.py "<input>"` or `python serve.py up`. Read its trace; fix and re-run until it
   succeeds. Typical failures and fixes: [../sandboxes/references/troubleshooting.md](../sandboxes/references/troubleshooting.md).
2. For a service, call it the way its client will: MCP `initialize` + `tools/call`, A2A card + `message/send`,
   HTTP request, WebSocket session. Through the ingress URL with the connect token; if the ingress does not relay
   (see shapes.md), call it from inside the sandbox and say so.
3. Prove it with the platform's own records, not the agent's word: the `verify` skill. At minimum: sandbox id
   and exit reason, the egress summary (requests per host, the credential added, anything refused) and billed
   usage. The job template prints all of these and saves `runs/<sandbox id>/proof.json`.
4. Clean up: `cere sandbox list --status running` shows nothing of yours unless the user asked for a service to
   keep running (then say how long it runs and how to stop it).

## 6. Report

Tell the user, briefly: what you built (files), the shape and framework and why, the command to run it again,
the result (the report, the answer, the URL), the proof (sandbox id, exit reason, egress and usage numbers), and
anything that did not work on the platform, with the exact error. Never paste a token or a connect token.
