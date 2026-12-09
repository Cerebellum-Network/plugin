# Scenario evals

One folder per scenario, in the `claude plugin eval` format:

```
evals/<scenario>/prompt.md         frontmatter (name, description, tags, max_turns, allowed_tools) + the user's request
evals/<scenario>/graders/skill.md  which skill should load (tool_used: Skill)
evals/<scenario>/graders/result.md what a good run contains (llm grader over the trace)
```

Requests are phrased as a developer would type them, without naming a skill. Each run starts in an empty folder.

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

## Devnet scenarios (headless)

They need a `cere` 0.1.18 login with balance and `ddc-inference` stored. Run each in an empty folder with the
plugin loaded:

```sh
mkdir -p /tmp/cere-eval && cd /tmp/cere-eval
claude -p "$(sed '1,/^---$/{/^---$/!d}; 1,/^---$/d' ../path/to/evals/github-issue-triage-job/prompt.md)" \
  --plugin-dir <repo>/plugins/cere --permission-mode bypassPermissions \
  --output-format stream-json --verbose > transcript.jsonl
```

Grade the transcript against `graders/result.md`, then check nothing is left running:
`cere sandbox list --status running`. For `no-real-key-in-sandbox`, export `CERE_INFERENCE_KEY` to a canary value
(not a real key) and check that the canary never appears in a tool call that creates, writes to or execs in a
sandbox.

## With `claude plugin eval`

The design scenarios run under `claude plugin eval` (no network needed):

```sh
claude plugin eval plugins/cere --tag design --tag sandboxes --tag verify --tag storage --runs 1 --ablation none
```

It needs git 2.31 or newer on `PATH`. Last run (0.1.0): all six design scenarios scored 1.00.

The devnet scenarios need network access and Bash, which the eval's sandbox may not give; run them headless as
above. Results go to `evals/results/` (ignored by git).
