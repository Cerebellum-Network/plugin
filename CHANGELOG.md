# Changelog

## 0.4.0

- **Every sandbox that runs an agent is labelled `agent=<name>`**, the same name on every run, so its runs can be found
  and their cost read together (`cere usage summary --label agent=<name>`). The rule is in the `sandboxes` skill. The
  drivers set the label from `AGENT_NAME` (was `APP`, label `app=<name>`), and each example's README names its agent.
- **Moving an older project**: a driver copied before 0.4.0 keeps working and keeps labelling `app=<name>`. To change
  it, set `labels={"agent": ...}` in `run.py` or `serve.py`. Sandboxes that already ran keep `app=<name>`: filter by it
  to find them or read their cost. `serve.py status`, `logs`, `token` and `down` use the sandbox id in
  `.cere/service.json`, not the label.
- `build-agent` no longer steers to the experimental `cere agent run`. "Claude Code with this prompt and these tools" is
  a job: an ordinary sandbox whose command runs the harness (shapes.md, "A ready-made harness"). No harness recipe is
  tested yet, and the page says so.
- An agent with secrets of its own (`cere secret set --agent A`) still needs the label `cere.agent=A` beside `agent=A`:
  that is the one the platform matches.
- Evals: `harness-without-code`; the cleanup, schedule and issue-triage scenarios use the `agent` label.

## 0.3.0

- **One plugin at the repository root.** `skills/`, `hooks/`, `evals/` and the manifests moved up from
  `plugins/cere/`; the marketplace lists the plugin with `"source": "./"`, so `claude plugin marketplace add
  Cerebellum-Network/plugin` and `claude plugin install cere@cere` work as before. A Codex marketplace
  (`.agents/plugins/marketplace.json`) lists the same repository. Installs of 0.2.0 check for updates at the old
  manifest path and stay quiet about this release: update them with `claude plugin update cere@cere`.
- **Set up in one line**: the README leads with the prompt the Developer Console shows ("Set up Cere for me: fetch
  and follow https://docs.<domain>/agent-setup.md"), which installs the plugin and the CLI and signs in.
- **Live voice and camera agents, verified on devnet**: `examples/live-transcribe/` (partial text while people speak,
  a line per utterance, who spoke when at the end, from Cere's speech and voice-embedding models through the native
  API) and `examples/live-vision/` (camera frames to `qwen38_27b`, several in flight, newest frame first, a summary
  from `glm-5.4`). Both with a browser page and a `client.py` that proves them from a recording.
- **Models**: `skills/inference/references/models.md`, every devnet model's job, input and output as run on
  14 Dec: `glm-5.4` (fast, no reasoning tokens), `qwen38_27b` (the chat model that takes images; `gemma4_31b` refuses
  them), the native `/api/v1/inference` bodies for parakeet, pyannote, titanet, speech emotion, speech style and text
  emotion. Request bodies of 2.4 MB answered from a sandbox.
- **What Cere does not run**: no text-to-speech, image, video or music generation model. `build-agent` says so once
  and builds the rest on Cere. `references/external-providers.md` says how to choose a vendor with the user (two or
  three options, their own, or a Cere-only version; the plan shows the recommended one's secret and egress rule; cost
  and where the data goes), how the user stores the key from their own terminal (never through the chat), and per
  capability each vendor's API and media hosts and auth header, from their docs on 14 Dec 2026. shapes.md "Generate
  media" covers the polling job and keeping the output in Cere storage. Eval: `speaking-agent-vendor`.
- **`ddc-inference` only when needed**: the drivers check the secrets their egress rules name, so an agent that calls
  none of Cere's models needs no stored login. The egress proxy adds a secret's header to WebSocket upgrades too
  (checked on devnet), so vendors' streaming speech APIs work through it.
- `build-agent` loads for voice, live transcription, camera, video and media-generation requests, and proves a live
  agent with a recording it makes (two `say` voices, ffmpeg, Pillow), then opens the page for the user without
  showing the token.
- The API answers at `api.<domain>` too (later `cere` releases default to it): the drivers and shell snippets take the
  network from either host name.
- Evals: `live-transcript-one-shot` (devnet), `camera-vision-shape`, `video-generation-vendor`.
- The drivers also check secrets named by rules in placeholder mode (`Allow.credentials()`).
- The live examples:
  - read a `Retry-After` header that holds an HTTP date;
  - keep at least one frame in analysis;
  - send at most four embedding batches at once.
- CI checks the Codex marketplace file. The README says the Codex route has not been tested yet.

## 0.2.0

- Licence file (Apache-2.0), SECURITY.md, CODEOWNERS, a CI workflow (manifests, versions, skills, hook tests,
  link check, validator), and a link check that fails on private or dead links.
- Examples copied into the plugin, each with a README: OpenAI Agents SDK job, FastMCP service (with a Claude Code
  setup that keeps the connect token out of shell history and config), FastAPI service, and a browser page for the
  Pipecat voice agent. No links into private repositories.
- Templates: never upload `.env`, `.env.*`, `*.pem`, `*.key`, `secrets*.json` and similar files; take the network
  from the cere login (or `CERE_DOMAIN`); write the connect token with mode 0600 from the start; `run.py` terminates
  the sandbox whatever fails after create and prints the proof after a failed install; `serve.py up` refuses while
  a service still runs, `down` waits for the final usage record.
- Hook: judges an edit with the file around it, and refuses more leaks (`--env X=$SECRET`, `sandbox put .env`,
  `env=dict(os.environ)`, `{**os.environ}`, a key held in a variable, `.env` contents written or piped into a
  sandbox, a key literal in an uploaded agent file, notebooks). New SessionStart check for an old `cere` and newer
  releases.
- Skills: `build-agent` loads for a plain "build me an agent that …"; `verify` and `storage` only for Cere. One
  network page for every endpoint (devnet today). Corrected claims: 32 MiB request limit, the inference limits and
  what 429/502/504 mean, git clone egress rules, the any-host rule (API today; a CLI flag and SDK helper are only
  proposed), the S3 credential path, port 80 under `*`, models read from `/api/v1/models`, A2A method names. New:
  schedules from cron or CI, agents as images, webhook receivers, agent-scoped secrets, a balance check.
- Evals: trigger scenarios, positive and negative.
- Mastra example: `zod` 4.6.7 and `overrides` for `tar` 8.1.6 and `minimatch` 11.0.12 (clears the 25 Dependabot
  alerts; `npm audit` finds none). Ran again on devnet.

## 0.1.0

- Skills: `build-agent` (shapes, framework recipes, job and service drivers), `sandboxes`, `inference`, `storage`,
  `verify`.
- Hook: refuse tool calls that would put a real credential into a sandbox.
- Evals: nine scenarios (`evals/`), three of them run end to end on devnet.
