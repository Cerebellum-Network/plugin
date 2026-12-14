# Models on Cere: what each takes and returns

The list changes: read it first (`GET https://inference-gateway.<domain>/api/v1/models`, public) and use only models
listed `available`. Token limits per model: `GET /anthropic/v1/models` with a key (`max_input_tokens`,
`max_tokens`). Everything below ran on devnet on 14 Dec 2026, from a sandbox (placeholder key, `ddc-inference` added
by the egress proxy) and from a developer's machine (login token).

## Pick a model for the job

| The agent needs to | Model | API |
|---|---|---|
| reason, plan, call tools | `glm-5.3` | chat (OpenAI or Anthropic) |
| answer fast, summarise, classify text | `glm-5.4` (answers without reasoning tokens), `glm-5.3-flash` | chat |
| look at an image or a camera frame | `qwen38_27b` (the one chat model that took an image) | chat, `image_url` part |
| speech to text (25 languages) | `parakeet-tdt-0.6b-v3` (`-v2`: English) | native, or OpenAI `audio/transcriptions` |
| who speaks when, in a piece of audio | `pyannote-segmentation-3.0` | native |
| a voice fingerprint (same speaker or not) | `titanet-large` | native |
| emotion in a voice | `ser-odyssey-wavlm` | native |
| read, spontaneous or trained (acted) speech | `wavlm-authenticity` | native |
| emotion in a text | `emotion-english-distilroberta-base` | native |
| text embeddings | `qwen3-embedding-4b` | OpenAI `embeddings` |

As of 14 Dec 2026 Cere serves **no text-to-speech, image, video or music generation** model (the live list above
is the source of truth). An agent that must speak, draw or make video calls a vendor's API through an egress rule
whose credential is a secret (the key never enters the sandbox or the chat): which vendors, their hosts and auth
headers, and how to choose with the user are in `build-agent`'s references/external-providers.md.

Other models in the list: `gemma4_31b` (chat; refuses images: "this model does not accept image input"),
`subq-savant-1.4` (chat, always reasons at length: give it `max_tokens` 8192 or more; it did not read an image),
`subq-snap-1.3` (a provider's decision API on the native route; its request schema is not published on Cere, so
don't build on it).

## Chat with an image

```python
r = client.chat.completions.create(model="qwen38_27b", max_tokens=1024, messages=[{"role": "user", "content": [
    {"type": "text", "text": "List the shapes with their colours, and the word written in the image."},
    {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + b64}}]}])
# "Red circle, blue square, word: BANANA"  (448x448 JPEG: 269 prompt tokens, about 6 s)
```

It reasons briefly first (`reasoning_content`), then answers. 5 to 15 s per frame on devnet; the first call after a
quiet spell can take over a minute (retry 5xx). Example: `../../build-agent/examples/live-vision/`.

## The native API

`POST https://inference-gateway.<domain>/api/v1/inference`, `Authorization: Bearer <key>` (a placeholder in a
sandbox), body `{"model": {"alias": "<name>"}, "input": {...}}`. A model can be pinned instead as
`{"bucket": 1338, "name": "<name>", "version": "<version>"}` (the `id` in the model list). The answer is
`{"output": {...}, "usage": {...}}`. Audio goes inline as a data URI of a 16 kHz mono PCM16 WAV:
`data:audio/wav;base64,...`. The egress rule for it: `cere.Allow(GATEWAY, ["POST"], path_prefix="/api/v1/inference",
credential="ddc-inference")` (`--allow "${GW}:POST:/api/v1/inference:ddc-inference"`).

| Model | `input` | `output` |
|---|---|---|
| `parakeet-tdt-0.6b-v3` | `{"audio": <data uri>, "return_timestamps": false}` (true: word times, slower) | `{"text", "duration_seconds"}`; with timestamps also `chunks: [{"words": [{"word", "start"}]}]` |
| `pyannote-segmentation-3.0` | `{"audio_url": <data uri>, "chunk_duration_ms": <audio length + 1000>}` (it reads 10 s unless told) | `{"frames": [{"time_ms", "speakers": [0..2]}], "frame_step_ms": 16.875}`: up to 3 speakers, numbered per call |
| `titanet-large` | `{"audio": <data uri>, "segments_json": "[{\"start_ms\": 0, \"end_ms\": 3000}, ...]"}` (a JSON string) | `{"embeddings_flat", "n_embeddings"}`: one 192-number vector per segment; L2-normalise, then cosine 0.6 or more is one speaker (similar voices score 0.45 to 0.55) |
| `ser-odyssey-wavlm` | `{"audio": <data uri>}` | `{"arousal", "dominance", "valence"}`, each 0 to 1 |
| `wavlm-authenticity` | `{"audio_url": <data uri>}` | `{"predicted": "reading" \| "spontaneous" \| "trained", "reading", "spontaneous", "trained"}` |
| `emotion-english-distilroberta-base` | `{"text": "..."}` | `{"label", "confidence", "scores": {"anger", "disgust", "fear", "joy", "neutral", "sadness", "surprise"}}` |

Sizes: 15 s of speech is a 640 KB body, 57 s is 2.4 MB; both answered from a sandbox (about 3 and 5 s). Keep a
live utterance at 15 s or less anyway: latency grows with it.

```python
import base64, io, json, os, urllib.request as u, wave
def wav_uri(pcm: bytes) -> str:  # 16 kHz mono PCM16
    b = io.BytesIO(); w = wave.open(b, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
    w.writeframes(pcm); w.close()
    return "data:audio/wav;base64," + base64.b64encode(b.getvalue()).decode()
gw = os.environ["OPENAI_BASE_URL"].split("/openai/")[0]        # https://inference-gateway.<domain>
body = {"model": {"alias": "parakeet-tdt-0.6b-v3"}, "input": {"audio": wav_uri(pcm), "return_timestamps": False}}
r = u.Request(gw + "/api/v1/inference", data=json.dumps(body).encode(),
              headers={"Authorization": "Bearer placeholder", "Content-Type": "application/json"})
print(json.load(u.urlopen(r, timeout=120))["output"]["text"])
```

A live transcript (partials, lines, who spoke when) built on these: `../../build-agent/examples/live-transcribe/`.
