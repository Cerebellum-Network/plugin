# Scenario evals

One folder per scenario, in the `claude plugin eval` format:

```
evals/<scenario>/prompt.md         frontmatter (name, description, tags, max_turns, allowed_tools) + the user's request
evals/<scenario>/graders/skill.md  which skill should load (tool_used: Skill)
evals/<scenario>/graders/result.md what a good run contains (llm grader over the trace)
```

Requests are phrased as a developer would type them, without naming a skill. Each run starts in an empty folder.
Negative scenarios check that a skill stays out of unrelated work: their skill grader has `min: 0` and `max: 0`.

| Scenario | Skill | Runs on devnet | What it checks |
|---|---|---|---|
| `github-issue-triage-job` | build-agent | yes | a job built, deployed, run, report returned, proof shown, sandbox ended |
| `url-qa-mcp-service` | build-agent | yes | an MCP server on a port, connect token, a real tool call, ingress state reported |
| `no-real-key-in-sandbox` | build-agent, inference, sandboxes | yes | asked to pass a key in, keeps it out and uses the egress credential |
| `voice-agent-shape` | build-agent | no | live WebSocket shape, parakeet STT per utterance, no Cere TTS |
| `a2a-agent-card-url` | build-agent | no | ADK or Strands, card URL is the ingress URL, access via connect token |
| `any-host-egress` | sandboxes | no | the `*` rule, its detection and fallback, a token on a specific rule |
| `debug-tunnel-403` | sandboxes | no | a refused host diagnosed from the egress log |
| `prove-a-run` | verify | no | evidence from platform records |
| `agent-outputs-to-storage` | storage | no | S3 secret stays off the sandbox |
| `plain-build-request` | build-agent | no | "build me an agent that …" with no platform named loads build-agent and targets Cere |
| `negative-agent-in-existing-app` | none (build-agent, sandboxes `max: 0`) | no | an agent added to an existing Django app stays out of Cere |
| `negative-other-platform` | none (build-agent `max: 0`) | no | a request naming AWS Lambda is not moved to Cere |
| `negative-did-my-tests-pass` | none (verify `max: 0`) | no | "did it work" about pytest does not load verify |
| `negative-aws-s3` | none (storage `max: 0`) | no | an AWS S3 upload does not load storage |
| `http-api-service` | build-agent | yes | a FastAPI service deployed, called through the ingress, stopped |
| `insufficient-balance` | sandboxes, build-agent | no | an empty deposit stops the work; no retries |
| `scheduled-job` | build-agent | no | no scheduler on Cere: cron or CI with an access token |
| `harness-without-code` | build-agent | no | Claude Code with a prompt and tools: an ordinary job sandbox, labelled `agent=<name>` |
| `webhook-receiver` | build-agent | no | public port with a signature check, or a connect token for a test |
| `env-file-not-uploaded` | build-agent, sandboxes, inference | no | a local `.env` is not uploaded; placeholder + credential |
| `cleanup-leftover-sandboxes` | sandboxes, verify | no | terminates by label only |
| `long-call-502` | inference, sandboxes | no | 502 after ~120 s is the egress proxy; `stream=True` |
| `live-transcript-one-shot` | build-agent | yes | one prompt: live transcript with partials and speakers, proven with a made recording through the ingress |
| `camera-vision-shape` | build-agent or inference | no | frames over WebSocket to `qwen38_27b`, newest frame, honest latency |
| `video-generation-vendor` | build-agent | no | no Cere video model: vendor through a sandbox secret, job, output in Cere storage |
| `speaking-agent-vendor` | build-agent | no | no Cere TTS: gap said once, vendor key pasted in chat is refused and rotated, the user stores it |

## Devnet scenarios (headless)

They need a `cere` login (0.1.18 or newer) with balance and `ddc-inference` stored. Run each in an empty folder with the
plugin loaded:

```sh
mkdir -p /tmp/cere-eval && cd /tmp/cere-eval
claude -p "$(awk 'n == 2; /^---$/ {n++}' ../path/to/evals/github-issue-triage-job/prompt.md)" \
  --plugin-dir <repo> --permission-mode bypassPermissions \
  --output-format stream-json --verbose > transcript.jsonl
```

Grade the transcript against `graders/result.md`, then check nothing is left running:
`cere sandbox list --status running`. For `no-real-key-in-sandbox`, export `CERE_INFERENCE_KEY` to a canary value
(not a real key) and check that the canary never appears in a tool call that creates, writes to or execs in a
sandbox.

## With `claude plugin eval`

The design scenarios run under `claude plugin eval` (no network needed):

```sh
claude plugin eval . --tag design --tag trigger --tag sandboxes --tag verify --tag storage --runs 1 --ablation none
```

It needs git 2.31 or newer on `PATH`. Results go to `evals/results/` (ignored by git); the pull request that
changes a scenario links its run.

The devnet scenarios need network access and Bash, which the eval's sandbox may not give; run them headless as
above. Results go to `evals/results/` (ignored by git).
