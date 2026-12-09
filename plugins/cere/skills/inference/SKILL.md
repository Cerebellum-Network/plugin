---
name: inference
description: Call models on Cere's inference gateway - OpenAI-compatible chat, Anthropic-compatible messages, speech to text (parakeet) - from a Cere sandbox (key added by the egress proxy, placeholder in the sandbox) or from the developer's machine, and wire any framework's OpenAI or Anthropic client to it. Use when someone wants an LLM, chat completion, tool calling, transcription or embeddings on Cere, asks which models Cere has, or gets empty answers, 401/403 or 503 from the gateway.
---

# Cere inference

**Prefer retrieval.** Models change: list them (`GET /openai/v1/models` with a key, or the public
`GET https://inference-gateway.compute.dev.ddcdragon.com/api/v1/models`, which also says `available`). Docs:
https://docs.compute.dev.ddcdragon.com/inference.md, `/inference/call-models.md`, `/inference/from-a-sandbox.md`.

## Endpoints

Base host `https://inference-gateway.compute.dev.ddcdragon.com`:

| API | Base URL for the client | Calls |
|---|---|---|
| OpenAI-compatible | `<host>/openai/v1` | `chat/completions` (tools, streaming), `models`, `audio/transcriptions`, `embeddings` |
| Anthropic-compatible | `<host>/anthropic` (the SDK appends `/v1/messages`) | `messages` (streaming, tools) |

Models for agents: `glm-5.3` (stronger) and `glm-5.3-flash` (faster). Speech to text: `parakeet-tdt-0.6b-v3`
(multilingual) via `audio/transcriptions`, multipart `file` + `model`. Embeddings: `qwen3-embedding-4b` (check it is
`available`). Cere serves no text-to-speech model.

## The key

- **In a sandbox: never a real key.** Store the login token once, bound to the gateway host:
  `cere secret set ddc-inference --from-login` (again after each `cere login`). Allow the host with that credential
  and give the client a placeholder:

  ```python
  egress=[cere.Allow("inference-gateway.compute.dev.ddcdragon.com", ["POST"], path_prefix="/openai/v1",
                     credential="ddc-inference")]
  env={"OPENAI_BASE_URL": "https://inference-gateway.compute.dev.ddcdragon.com/openai/v1",
       "OPENAI_API_KEY": "placeholder"}
  ```

  The proxy sets `Authorization: Bearer <token>` on each allowed request; the gateway reads it before
  `x-api-key`, so Anthropic clients work with `ANTHROPIC_API_KEY=placeholder` and
  `ANTHROPIC_BASE_URL=https://inference-gateway.compute.dev.ddcdragon.com/anthropic` (rule path `/anthropic/`).
  The egress log shows `credential ddc-inference` on every model call: that is the proof.
- **On the developer's machine** (a local test of `agent/`): the login token is the key. Read it in the local
  process only and never print it: `api_key=cere.default_client().token`. Never pass it to a sandbox.

## Gotchas

- **Reasoning models.** GLM thinks first; the answer is `message.content`, the thinking `reasoning_content`
  (Anthropic API: a `thinking` block). With a small `max_tokens` the thinking uses it all and `content` is empty.
  Use `max_tokens` ≥ 1024 (4096 for tool-using agents) and strip `<think>…</think>` if it appears in text.
- **Tool calling** works on `chat/completions` (OpenAI Agents SDK, LangGraph and others drive it).
- **Limits.** A request body is at most about 1 MB: transcribe audio in pieces under ~30 s of 16 kHz mono WAV.
- **Capacity.** On devnet the GLM pool is small. Expect `503 model "glm-5.3" is overloaded`, `429`, and
  `502 upstream timeout` for a call that runs past about 120 s. So: at most two calls in flight per agent, retries
  with growing delays on 429/502/503 (OpenAI SDK `max_retries=5`, or your own loop), small calls (triage 10 items
  per call, not 40: a big prompt makes the model reason until `max_tokens` and the JSON comes back cut off), and
  `glm-5.3-flash` as a fallback. Ask for JSON in the prompt and parse leniently (strip `<think>` and code fences);
  split and retry a batch whose answer does not parse.
- **Frameworks that call OpenAI's own services** (tracing, telemetry) get refused by the proxy: turn them off
  (OpenAI Agents SDK: `set_tracing_disabled(True)`).
- **Billing.** Model calls are billed to the bucket of the key; the agent should print `usage` tokens, since sandbox
  usage records do not include them.

## Quick checks

```sh
# from a sandbox (placeholder key, proxy adds the real one)
cere sandbox exec $ID -- python -c "
import json, urllib.request as u
r = u.Request('https://inference-gateway.compute.dev.ddcdragon.com/openai/v1/chat/completions',
  data=json.dumps({'model':'glm-5.3-flash','max_tokens':1024,'messages':[{'role':'user','content':'Say hi'}]}).encode(),
  headers={'Authorization':'Bearer placeholder','Content-Type':'application/json'})
print(json.load(u.urlopen(r, timeout=120))['choices'][0]['message']['content'])"
cere egress log --sandbox $ID     # POST /openai/v1/chat/completions 200 ddc-inference
```

Speech: `curl -F file=@a.wav -F model=parakeet-tdt-0.6b-v3 -H 'Authorization: Bearer placeholder' $BASE/audio/transcriptions`
from a sandbox whose rule allows `POST /openai/v1` with `ddc-inference` → `{"text": "..."}`.
