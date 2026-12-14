# Cere plugin for Claude Code

Ask Claude Code to "build me an agent that …" and, with this plugin, it writes the agent, runs it on Cere (a
sandbox for the code, Cere's models for the AI, Cere storage for files), and shows you proof from the platform
that it ran: which sandbox, every request it made to the internet, and what it was billed. It works with plain
Python or a known framework (OpenAI Agents SDK, LangGraph, Google ADK, Strands, Mastra, FastMCP, Pipecat).

Today Cere's developer platform runs on its developer network, **devnet**. Everything here, links included, is
devnet's; other networks will have other addresses.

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
  cere secret set ddc-inference --from-login    # lets your sandboxes call Cere's models; repeat after each login
  ```

- **Claude Code 2.1.275 or newer** (tested with 2.1.340), and `python3` on your `PATH` (the plugin's safety check
  runs on it).

## Install

In Claude Code, in one step:

```
/plugin install cere --marketplace Cerebellum-Network/plugin
```

or in two (also on older Claude Code):

```
/plugin marketplace add Cerebellum-Network/plugin
/plugin install cere@cere
```

**Without GitHub access.** Get the repository as a zip (a release download, or from a colleague) and unpack it.
Then add the folder as a marketplace (`marketplace add` takes a folder, not a `.zip`):

```
/plugin marketplace add /path/to/plugin
/plugin install cere@cere
```

To try it for one session without installing, load the plugin folder, or a zip of it:
`claude --plugin-dir /path/to/plugin/plugins/cere` (or `--plugin-dir cere-plugin.zip`; make the zip with
`cd plugins/cere && zip -r ../../cere-plugin.zip . -x 'evals/results/*' -x '*__pycache__*'`).

Check it loaded: `/plugin` lists `cere`.

## First prompt

Start in an empty folder and try:

> Build me an agent that reads a public GitHub repo's open issues and writes a prioritised triage report.

You get a small project (`agent/` with the code, `run.py` that deploys it), one run on a Cere sandbox, the report,
and the proof: the sandbox id and how it ended, every request it made (and any that were refused), the model calls,
and what the run was billed. Nothing is left running. More to try:

- "Build an MCP server on Cere that answers questions about a URL, and add it to Claude Code."
- "Make a voice assistant on Cere that I talk to in the browser."
- "Did my run in sandbox sb-… work, and what did it cost?"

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
| `401` / "login expired" | `cere login`, then `cere secret set ddc-inference --from-login` |
| `403 insufficient_balance` | add funds in the console › Billing |
| "cere plugin: this would put a real credential into a Cere sandbox" | the safety check stopped a key from reaching a sandbox; Claude then stores it as a secret the platform adds on the way out |
| hook errors on every tool call | `python3` is missing from your `PATH` |

## Limits today

- Devnet only. Up to 20 sandboxes running at once per account.
- No scheduler on Cere: a job that should run every day runs from your cron or CI with an access token.
- Services are reached over HTTPS or WebSocket at a sandbox address, private by default (a short-lived token).
- No text-to-speech model on Cere.
- The safety check catches common ways a key could reach a sandbox, not every way; the skills keep keys out by
  design.

Docs: https://docs.compute.dev.ddcdragon.com. Security issues: [SECURITY.md](SECURITY.md). What is inside and how to
change it: [plugins/cere/README.md](plugins/cere/README.md), [plugins/cere/AGENTS.md](plugins/cere/AGENTS.md).
