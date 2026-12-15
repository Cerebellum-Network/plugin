---
name: inference
description: Call models on Cere's inference gateway - OpenAI-compatible chat (with images), Anthropic-compatible messages, speech to text, speaker segmentation and voice embeddings, speech emotion, text embeddings - from a Cere sandbox (key added by the egress proxy, placeholder in the sandbox) or from the developer's machine, and wire any framework's OpenAI or Anthropic client to it. Use when someone wants an LLM, chat completion, tool calling, a vision model, transcription, who-spoke-when, emotion or embeddings on Cere, asks which models Cere has or which can see images or hear audio, or gets empty answers, 401/403, 429, 502, 503 or 504 from Cere's gateway.
---

# Cere inference

**Prefer retrieval.** Hosts below use `<domain>` ([../sandboxes/references/network.md](../sandboxes/references/network.md)).
Docs: `https://docs.<domain>/inference.md`, `/inference/call-models.md`, `/inference/from-a-sandbox.md`.

## Models: read the list, don't assume it

`GET https://inference-gateway.<domain>/api/v1/models` is public (no key) and answers `{"count": N, "models": [...]}`,
each model with its `name`, `alias` and whether it is `available` now. Report only `name` and `available` to the user (other fields are
internal). Use a model's `alias` (or `name`) in requests.

Sensible defaults, when the list shows them available: `glm-5.3` for agents (strong, reasons first), `glm-5.4` or
`glm-5.3-flash` for latency (`glm-5.4` answers without reasoning tokens), `qwen38_27b` for images (the only chat
model that takes them), `parakeet-tdt-0.6b-v3` for speech to text, `titanet-large` and `pyannote-segmentation-3.0`
for who spoke when, `qwen3-embedding-4b` for embeddings. If a default is missing, pick the closest available model and
say so. Cere serves no text-to-speech, image generation or video generation model. Token limits per model:
`GET /anthropic/v1/models` (`max_input_tokens`, `max_tokens`).

What each model takes and returns, which job each fits, and the native API's bodies (all run on devnet):
[references/models.md](references/models.md).

## Endpoints

| API | Base URL for the client | Calls |
|---|---|---|
| OpenAI-compatible | `https://inference-gateway.<domain>/openai/v1` | `chat/completions` (tools, streaming), `models`, `audio/transcriptions`, `embeddings` |
| Anthropic-compatible | `https://inference-gateway.<domain>/anthropic` (the SDK appends `/v1/messages`) | `messages` (streaming, tools) |
| Native | `https://inference-gateway.<domain>/api/v1/inference` | `{"model": {"alias": ...}, "input": {...}}`: speech, speaker segmentation, voice embeddings, emotion ([references/models.md](references/models.md)) |

## The key

- **In a sandbox: never a real key.** Store the login token once, bound to the gateway host:
  `cere secret set ddc-inference --from-login` (again after each `cere login`). Allow the host with that credential
  and give the client a placeholder (the templates build `GATEWAY` from the login's network):

  ```python
  GATEWAY = f"inference-gateway.{CERE_DOMAIN}"
  egress=[cere.Allow(GATEWAY, ["POST"], path_prefix="/openai/v1", credential="ddc-inference")]
  env={"OPENAI_BASE_URL": f"https://{GATEWAY}/openai/v1", "OPENAI_API_KEY": "placeholder"}
  ```

  The proxy sets `Authorization: Bearer <token>` on each allowed request; the gateway reads it before
  `x-api-key`, so Anthropic clients work with `ANTHROPIC_API_KEY=placeholder` and
  `ANTHROPIC_BASE_URL=https://inference-gateway.<domain>/anthropic` (rule path `/anthropic/`).
  The egress log shows `credential ddc-inference` on every model call: that is the proof.
  The rule allows `POST` only: listing models with `GET /openai/v1/models` from a sandbox needs `GET` on the rule,
  or use the public `/api/v1/models`.
- **On the developer's machine** (a local test of `agent/`): the login token is the key. Read it in the local
  process only and never print it: `api_key=cere.default_client().token`. Never pass it to a sandbox.

## Gotchas

- **Reasoning models.** GLM thinks first; the answer is `message.content`, the thinking `reasoning_content`
  (Anthropic API: a `thinking` block). With a small `max_tokens` the thinking uses it all and `content` is empty.
  Use `max_tokens` 2048 or more (4096 for agents that call tools) and strip `<think>…</think>` if it appears in text.
- **Tool calling** works on `chat/completions` (OpenAI Agents SDK, LangGraph and others drive it).
- **Limits** (docs `/inference.md`, live numbers at `GET /api/v1/limits` with a key):
  - 8 calls in flight per bucket on each model, and a ceiling per model shared by every bucket (16 for `glm-5.3`
    on devnet). Over either: `429` at once with `Retry-After: 5`. Wait that long and retry; keep a fan-out under 8.
  - Request body up to 32 MiB (`413` above), so a recording of several minutes is one transcription call.
  - 5 minutes per call at the gateway (`504`). From a sandbox, the egress proxy also gives up after about 120 s
    without response headers and answers `502 upstream timeout`: use `stream=True` for long generations, so headers
    come at once.
- **Capacity on devnet.** The GLM pool is small: expect `503 model "glm-5.3" is overloaded` and the odd `502` too.
  Retry with growing delays on 429/502/503 (OpenAI SDK `max_retries=5`, or your own loop, honouring
  `Retry-After`), keep calls small (triage 10 items per call, not 40: a big prompt makes the model reason until
  `max_tokens` and the JSON comes back cut off), and fall back to `glm-5.3-flash`. Ask for JSON in the prompt and
  parse leniently (strip `<think>` and code fences); split and retry a batch whose answer does not parse.
- **Frameworks that call OpenAI's own services** (tracing, telemetry) get refused by the proxy: turn them off
  (OpenAI Agents SDK: `set_tracing_disabled(True)`).
- **Billing.** Model calls are billed to the bucket of the key, by input and output tokens (reasoning counts as
  output). The agent should print each call's `usage`, since sandbox usage records do not include it.

## Quick checks

```sh
# from a sandbox (placeholder key, proxy adds the real one)
cere sandbox exec $ID -- python -c "
import json, os, urllib.request as u
r = u.Request(os.environ['OPENAI_BASE_URL'] + '/chat/completions',
  data=json.dumps({'model':'glm-5.3-flash','max_tokens':1024,'messages':[{'role':'user','content':'Say hi'}]}).encode(),
  headers={'Authorization':'Bearer placeholder','Content-Type':'application/json'})
print(json.load(u.urlopen(r, timeout=120))['choices'][0]['message']['content'])"
cere egress log --sandbox $ID     # POST /openai/v1/chat/completions 200 ddc-inference
```

Speech, from a sandbox whose rule allows `POST /openai/v1` with `ddc-inference` (`python:3.12-slim` has no curl):

```python
import json, os, uuid, urllib.request as u
b = uuid.uuid4().hex
body = (f"--{b}\r\nContent-Disposition: form-data; name=\"model\"\r\n\r\nparakeet-tdt-0.6b-v3\r\n"
        f"--{b}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"a.wav\"\r\n"
        "Content-Type: audio/wav\r\n\r\n").encode() + open("a.wav", "rb").read() + f"\r\n--{b}--\r\n".encode()
r = u.Request(os.environ["OPENAI_BASE_URL"] + "/audio/transcriptions", data=body,
              headers={"Content-Type": f"multipart/form-data; boundary={b}", "Authorization": "Bearer placeholder"})
print(json.load(u.urlopen(r, timeout=300))["text"])
```
