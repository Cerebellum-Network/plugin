# Changelog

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
