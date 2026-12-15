# Cere plugin for Claude Code

Ask Claude Code to "build me an agent that …" and, with this plugin, it writes the agent, runs it on Cere (a
sandbox for the code, Cere's models for the AI, Cere storage for files), and shows you proof from the platform
that it ran: which sandbox, every request it made to the internet, and what it was billed. Jobs, APIs, MCP and A2A
servers, live voice and camera agents; plain Python or a known framework (OpenAI Agents SDK, LangGraph, Google ADK,
Strands, Mastra, FastMCP, Pipecat).

Today Cere's developer platform runs on its developer network, **devnet**. Everything here, links included, is
devnet's; other networks will have other addresses.

## Set it up in one line

Paste this into Claude Code (or Codex, Cursor, another coding agent):

```text
Set up Cere for me: fetch and follow https://docs.compute.dev.ddcdragon.com/agent-setup.md
```

The agent installs this plugin and the `cere` command, signs you in (you approve in the Developer Console with your
wallet) and runs one sandbox to check your account. The Developer Console shows the same line on its **Home**
page, with **Copy prompt**. The steps it follows, by hand, are below.

## Before you start

You need:

- **A Cere account with funds.** Sign in to the Developer Console, https://developer.compute.dev.ddcdragon.com,
  with a wallet. Sandboxes and model calls are paid from your account's deposit (console › Billing). On devnet, when
  the console creates your first bucket, a new wallet gets test CERE and an empty deposit is topped up.
- **The `cere` command, 0.1.18 or newer**, on macOS (Apple silicon or Intel) or Linux (x86-64 or ARM). On
  Windows, use WSL and do everything inside it. It needs Python 3.9 or newer:

  ```sh
  python3 -m venv .venv && . .venv/bin/activate
  pip install -U cere && cere version
  cere login                                    # opens the Developer Console to approve the sign-in
  ```

  When an agent calls Cere's models, Claude stores your login as the `ddc-inference` secret (`cere secret set
  ddc-inference --from-login`): the egress proxy adds it to the sandbox's model calls, and the sandbox never holds
  it. It lasts until the login expires.

- **Claude Code 2.1.275 or newer** (tested with 2.1.346), and `python3` on your `PATH` (the plugin's safety check
  runs on it).

## Install

From a terminal:

```sh
claude plugin marketplace add Cerebellum-Network/plugin
claude plugin install cere@cere
```

or inside Claude Code: `/plugin install cere --marketplace Cerebellum-Network/plugin`. Then `/reload-plugins` (or start
a new session). Check it loaded: `/plugin` lists `cere`.

**Codex** reads the same repository as a plugin marketplace (`.agents/plugins/marketplace.json`, skills only):
`codex plugin marketplace add https://github.com/Cerebellum-Network/plugin.git`, then `codex plugin add cere@cere`.
Not yet tested with Codex: CI checks the marketplace file, but no one has run these two commands. If they fail,
`codex plugin --help` has the current ones.
**Other agents** that read Agent Skills: copy the folders under `skills/` into the agent's skills folder.

**Without GitHub access.** Get the repository as a zip (a release download, or from a colleague) and unpack it.
Then add the folder as a marketplace (`marketplace add` takes a folder, not a `.zip`):

```
/plugin marketplace add /path/to/plugin
/plugin install cere@cere
```

To try it for one session without installing, load the folder, or a zip of it: `claude --plugin-dir /path/to/plugin`
(or `--plugin-dir cere-plugin.zip`; make the zip with
`zip -r cere-plugin.zip . -x '.git/*' -x 'evals/results/*' -x '*__pycache__*'`).

## First prompt

Start in an empty folder and try:

> Build me an agent that reads a public GitHub repo's open issues and writes a prioritised triage report.

You get a small project (`agent/` with the code, `run.py` that deploys it), one run on a Cere sandbox, the report,
and the proof: the sandbox id and how it ended, every request it made (and any that were refused), the model calls,
and what the run was billed. Nothing is left running. More to try:

- "I need a voice agent that streams a transcript in real time and tells me who said what."
- "I need an agent that watches my camera and tells me when someone picks up the phone."
- "Build an MCP server on Cere that answers questions about a URL, and add it to Claude Code."
- "I need an agent that generates realistic video from a prompt." (Cere has no video model: Claude uses your
  vendor's API with its key kept out of the sandbox, and keeps the result in Cere storage.)
- "Did my run in sandbox sb-… work, and what did it cost?"

## What is inside

| Skill | Claude uses it to |
|---|---|
| `build-agent` | pick the agent's shape (a job, a service with an HTTP/MCP/A2A API, a webhook receiver, a live WebSocket agent for audio or video), pick a framework or none, write it, deploy it and prove it works |
| `sandboxes` | create sandboxes, move files, exec (streamed or detached), egress rules and secrets, ports and connect tokens, events, webhooks, usage, and debug errors |
| `inference` | find the available models (chat, vision, speech, speakers, emotion, embeddings) and call them through the OpenAI-, Anthropic-compatible and native APIs, with the key added by the egress proxy |
| `storage` | use Cere storage through its S3-compatible API without putting S3 secrets in a sandbox |
| `verify` | prove a run from the platform's records: exit reason, egress log, credential use, billed usage; leave nothing running |

Examples Claude starts from, each run on devnet and with a README: an OpenAI Agents SDK job, a LangGraph job,
FastAPI and FastMCP services, ADK and Strands A2A agents, a Mastra agent, a Pipecat voice assistant, a **live
transcript with who spoke when**, and a **live camera analyser** (`skills/build-agent/examples/`). The drivers are in
`skills/build-agent/templates/`: `job/run.py` (run to completion, keep the outputs, print the proof) and
`service/serve.py` (`up`, `status`, `logs`, `token`, `down`).

Two hooks:

- **PreToolUse** (`hooks/guard_sandbox_secrets.py`) catches common ways a key could reach a sandbox and refuses
  the tool call: a key literal in a command or in a file that is uploaded to a sandbox, the login token in sandbox
  code, a secret-named or secret-valued `--env`/`env=`, the whole local environment passed in, a `.env` or key file
  uploaded or piped into a sandbox. It is a guard rail, not a guarantee; the skills keep keys out by design.
- **SessionStart** (`hooks/check_versions.py`) says in one line when the `cere` on `PATH` is older than the skills
  need, or a newer `cere` or plugin is out (checked at most once a day; `CERE_NO_UPDATE_CHECK=1` turns it off).

## Cost

Sandboxes are billed by the second for the CPU and memory they reserve (and any burst above it); model calls by
input and output tokens. Each run reports its billed CPU-seconds and GiB-seconds; a small job like the one above is
tens of CPU-seconds. There is no price API yet: the console shows model rates (Inference › Models) and what you
spent (Billing). A service you keep running bills until you stop it; Claude says how long it runs and how to stop
it.

## Update and remove

Auto-update is off for marketplaces other than Anthropic's. Turn it on in `/plugin` › Marketplaces › cere, or update
by hand: `claude plugin update cere@cere` (then `/reload-plugins`). At the start of a session the plugin says
when a newer plugin or `cere` is out (`CERE_NO_UPDATE_CHECK=1` turns that off). Remove it with
`/plugin uninstall cere@cere`.

## Troubleshooting

| You see | Do |
|---|---|
| Claude doesn't use the plugin | mention Cere in the request ("… on Cere"); check `/plugin` › Errors; run `/reload-plugins` |
| "the cere CLI … is older than 0.1.18" | an old `cere` is earlier on your `PATH`: use the one in a fresh `.venv` |
| `401` / "login expired" | `cere login`, then (if your agents call Cere's models) `cere secret set ddc-inference --from-login` |
| `403 insufficient_balance` | add funds in the console › Billing |
| "cere plugin: this would put a real credential into a Cere sandbox" | the safety check stopped a key from reaching a sandbox; Claude then stores it as a secret the platform adds on the way out |
| hook errors on every tool call | `python3` is missing from your `PATH` |

## Limits today

- Devnet only. Up to 20 sandboxes running at once per account.
- No scheduler on Cere: a job that should run every day runs from your cron or CI with an access token.
- Services are reached over HTTPS or WebSocket at a sandbox address, private by default (a short-lived token).
- No text-to-speech, image or video generation model on Cere; speech to text is per utterance (a live transcript
  is built from it), and the vision model takes seconds per frame.
- The safety check catches common ways a key could reach a sandbox, not every way; the skills keep keys out by
  design.

Docs: https://docs.compute.dev.ddcdragon.com. Security issues: [SECURITY.md](SECURITY.md). How to change the
plugin: [AGENTS.md](AGENTS.md); review checklist: [REVIEW.md](REVIEW.md); scenarios: [evals/README.md](evals/README.md).
