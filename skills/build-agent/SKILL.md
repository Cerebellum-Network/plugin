---
name: build-agent
description: Build an agent or app, deploy it to a Cere sandbox, run it and prove it works. Use when someone asks to build, make, create, port or deploy an agent, bot, assistant, worker, job, pipeline, MCP server, A2A agent, API service, webhook receiver, voice, audio or live transcription agent, camera, video or vision agent, or an agent that generates images, video or speech, on Cere ("on Cere", "on DDC", "in a Cere sandbox", "with Cere inference", or a framework named together with Cere). Also use for a plain request to build a new agent from scratch ("build me an agent that ...") when the person names no other platform, cloud or host and is not asking to change existing code. Not for adding an agent to an existing app, or for building on another platform.
---

# Build an agent on Cere

You build the agent, deploy it to a Cere sandbox, run it and show the proof. Finish the loop yourself: an agent
that was written but never ran on Cere is not done. If the request did not name Cere, say in one line that you
are building it to run on Cere (this plugin's platform) before you start.

**Prefer retrieval.** Flags and fields change. Check `cere <command> --help`, the SDK's docstrings
(`python -c "import cere; help(cere.Sandbox.create)"`) and the docs index `https://docs.<domain>/llms.txt` (fetch
single pages as `<path>.md`). Hosts, the network and versions: [../sandboxes/references/network.md](../sandboxes/references/network.md).
When this skill and the CLI disagree, trust the CLI.

## 1. Preflight (once per session)

Run these and fix what fails before writing code:

```sh
cere version                     # 0.1.18 or newer; an older cere on PATH is a common trap
cere whoami                      # api (the network), bucket, login expiry; never print the token
cere secret list                 # which secrets the egress proxy can add (names only)
cere limits                      # free sandbox slots
```

- No `cere`, or older than 0.1.18: `python3 -m venv .venv && .venv/bin/pip install -U cere`, then use
  `.venv/bin/cere` and `.venv/bin/python`.
- Not logged in, or the login expired: ask the user to run `cere login` (it opens a browser). Don't try to log in
  for them.
- `ddc-inference` is needed only when the agent calls Cere's models. Store it when you pick them (step 4), not
  before: `cere secret set ddc-inference --from-login` stores the login token in the egress proxy, bound to the
  inference host (it prints no value; run it again after each `cere login`). An agent that calls no Cere model
  needs no such secret: drop the `GATEWAY` rule from the driver's `EGRESS`.
- **Balance.** The CLI has no balance command. Sandboxes and model calls are paid from the account's deposit
  (Developer Console › Billing). For a new account, ask the user to check it there before you build. If a create
  answers `403 insufficient_balance`, stop and tell the user to top up; don't retry.

## 2. Pick the shape

| The user wants | Shape | Template |
|---|---|---|
| a result: a report, a file, a fix, a batch | **job**: runs to completion, then the sandbox ends | `templates/job/run.py` |
| something other programs call: HTTP API, MCP server, A2A agent, webhook receiver | **service**: a server on a port, reached at the sandbox ingress | `templates/service/serve.py` |
| live audio, video or a stream: voice agent, live transcript, captions, a camera to watch | **live**: a WebSocket server, same as a service | `templates/service/serve.py` |
| "Claude Code with this prompt and these tools", no custom code | **job** whose command runs the harness | `templates/job/run.py`, and [references/shapes.md](references/shapes.md) "A ready-made harness" |

Ambiguous? Pick the simplest shape that satisfies the request, say which you picked and why in one line, and go
on. Details, timeouts, auth, schedules, images and webhooks per shape: [references/shapes.md](references/shapes.md).

**What Cere runs, and what it does not.** Chat and tool calling, images in (`qwen38_27b`), speech to text, who spoke
when, voice and text emotion, embeddings: all on Cere ([../inference/references/models.md](../inference/references/models.md)).
As of 14 Dec 2026 Cere has **no** text-to-speech, image, video or music generation model (check the live list
first: Cere adds models). When the agent needs one, follow
[references/external-providers.md](references/external-providers.md): say the gap once, offer two or three vendors
plus the user's own and a Cere-only version, recommend one, let the user store the key from their own terminal
(never in the chat), and wire it through an egress rule. Build the rest on Cere; keep generated files in Cere
storage ([references/shapes.md](references/shapes.md), "Generate media").

## 3. Pick the framework

Use a known framework when it removes code; use none when one model call does the job. We ship no framework.

| Need | Use | Example to start from |
|---|---|---|
| a tool-using agent in Python, run as a job | OpenAI Agents SDK | `examples/job-openai-agents/` |
| a stateful graph, branches, retries | LangGraph | `examples/job-langgraph/` |
| an HTTP API | FastAPI (or the standard library) | `examples/http-fastapi/` |
| an MCP server | FastMCP | `examples/mcp-fastmcp/` |
| an A2A agent | Google ADK `to_a2a()` or Strands `A2AServer` | `examples/a2a-adk/`, `examples/a2a-strands/` |
| TypeScript | Mastra | `examples/service-mastra/` (Node, with its own driver) |
| a live transcript: text while people speak, who spoke when | none: FastAPI WebSocket, voice activity detection, the native speech and voice models | `examples/live-transcribe/` (with a browser page) |
| a voice assistant: speak, get an answer | Pipecat, or a plain FastAPI WebSocket | `examples/voice-pipecat/` (with a browser page) |
| watch a camera or a video stream, report events | none: FastAPI WebSocket, frames to `qwen38_27b` | `examples/live-vision/` (with a browser page) |
| generate images, video, speech or music | a vendor's API, its key as a secret | [references/external-providers.md](references/external-providers.md), [references/shapes.md](references/shapes.md) "Generate media" |

The examples are in this skill's folder (`${CLAUDE_SKILL_DIR}/examples/`); each has a README that says which driver
and settings it runs with. Each recipe, with versions verified on Cere and its gotchas:
[references/frameworks.md](references/frameworks.md). The recipes say which framework calls home and how to silence
it (a refused call is harmless but shows in the log).

## 4. Write the project

Lay it out as [references/project-layout.md](references/project-layout.md) says: `agent/` is what runs in the
sandbox, `run.py` (job) or `serve.py` (service) is the driver that runs on the developer's machine. Copy the driver
from `${CLAUDE_SKILL_DIR}/templates/job/run.py` or `${CLAUDE_SKILL_DIR}/templates/service/serve.py` and edit its
settings block: `AGENT_NAME`, `IMAGE`, `ENTRY` or `SERVER`, `PORT`, `HEALTH_PATH`, `EGRESS`, resources and timeouts. Both
were run on Cere as they are; change their steps only when the agent needs it (an npm install, a second port).

Rules that hold for every agent:

- **No real key ever enters a sandbox.** Not in `env`, files, command arguments, the image or a `--secrets-file`
  checked into the project. Code in the sandbox uses `api_key="placeholder"` and the egress rule names the
  credential (`credential="ddc-inference"`); the proxy sets `Authorization` on the way out. A third-party key
  (GitHub, Slack, a TTS vendor) becomes a secret too: [../sandboxes/references/egress-and-secrets.md](../sandboxes/references/egress-and-secrets.md).
  Never read the cere login token into code, env or files that reach a sandbox. A key for a local run stays in
  the developer's shell environment, never in a file under `agent/` (the drivers refuse to upload `.env`, `*.pem`,
  `*.key`, `secrets*.json` and the like anyway).
- **Egress is deny-all.** List every host the agent calls, with methods and a path prefix as narrow as it needs:
  the rule sets are in [../sandboxes/references/egress-and-secrets.md](../sandboxes/references/egress-and-secrets.md).
  When the agent must reach hosts nobody can list (pasted URLs, web research), use the any-host rule
  `{"host": "*", "methods": ["GET"]}` and keep the model rule beside it (same page, "Any public host").
- **Models.** If the agent calls Cere's models, check that `ddc-inference` is stored (`cere secret list`); if not,
  `cere secret set ddc-inference --from-login`. List the models, don't assume:
  `GET https://inference-gateway.<domain>/api/v1/models` (public) gives each `name` and whether it is `available`;
  report only those two. Default to `glm-5.3` for agents, `glm-5.4` or `glm-5.3-flash` for latency, `qwen38_27b` for
  images, if listed as available. GLM 5.3 reasons before it answers: give `max_tokens` 2048 or more (4096 for agents
  that call tools), or `content` comes back empty. What each model takes:
  [../inference/references/models.md](../inference/references/models.md).
- **Pin dependency versions** that you saw install; `pip install` without pins drifts.
- **Every sandbox of the agent is labelled `agent=<name>`**, the same name on every run. The drivers set it from
  `AGENT_NAME`; set it yourself on any sandbox you create without them:
  [../sandboxes/SKILL.md](../sandboxes/SKILL.md#label-every-agents-sandboxes).
- **Every sandbox has a timeout** and the driver terminates it in a `finally`. A service gets an explicit
  `--minutes` and a `down` command.

## 5. Deploy, run, prove

1. Run the driver: `python run.py "<input>"` or `python serve.py up`. Read its trace; fix and re-run until it
   succeeds. Typical failures and fixes: [../sandboxes/references/troubleshooting.md](../sandboxes/references/troubleshooting.md).
2. For a service, call it the way its client will: MCP `initialize` + `tools/call`; A2A card + `message/send`
   (A2A 0.3, Strands, Mastra) or `SendMessage` with header `A2A-Version: 1.0` (ADK); an HTTP request; a WebSocket
   session. Through the ingress URL with the connect token; if the ingress does not relay (see shapes.md), call it
   from inside the sandbox and say so. A live agent is proven with a recording, not a microphone: the examples'
   `client.py` streams a WAV or plays JPEG frames at real-time pace. Make test input yourself: speech with
   `say -v Samantha -o a.aiff "..." && afconvert -f WAVE -d LEI16@16000 -c 1 a.aiff a.wav` (macOS; two voices for
   a who-spoke-when test) or `ffmpeg -i any.m4a -ar 16000 -ac 1 a.wav`; frames with
   `ffmpeg -i clip.mp4 -vf fps=1,scale=640:-1 frames/%04d.jpg` or drawn with Pillow. Then open the page for the
   user to try it live: `open "$URL/?sbx_token=$(cat .cere/connect-token)"` (`xdg-open` on Linux), so the token
   never appears in the chat.
3. Prove it with the platform's own records, not the agent's word: the `verify` skill. At minimum: sandbox id
   and exit reason, the egress summary (requests per host, the credential added, anything refused) and billed
   usage. The job template prints all of these and saves `runs/<sandbox id>/proof.json`.
4. Clean up: `cere sandbox list --status running` shows nothing of yours unless the user asked for a service to
   keep running (then say how long it runs and how to stop it).

## 6. Report

Tell the user, briefly: what you built (files), the shape and framework and why, the command to run it again,
the result (the report, the answer, the URL), the proof (sandbox id, exit reason, egress and usage numbers), and
anything that did not work on the platform, with the exact error. Never paste a token or a connect token.
