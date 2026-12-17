# Live transcript with who spoke when (WebSocket)

Speak, or play a recording, in the browser. Text appears while it is spoken (a partial about every second, then a
line per sentence), and at **End** the server labels every line with its speaker (S1, S2, ...). No framework: FastAPI,
WebRTC's voice activity detector, and two models on Cere through the inference gateway's native API:
`parakeet-tdt-0.6b-v3` (speech to text) and `titanet-large` (voice embeddings). The wire protocol is in `server.py`'s
docstring.

Put `agent/` (server, page, requirements) in your project, copy the service driver, and change its settings block:
`AGENT_NAME = "live-transcribe"`, `PORT = 8080`, and the gateway rule's path to the native API:

```python
cere.Allow(GATEWAY, ["POST"], path_prefix="/api/v1/inference", credential=CREDENTIAL),
```

```sh
cp ../../templates/service/serve.py .        # then edit the settings above
python serve.py up --minutes 30
URL=$(python -c "import json; print(json.load(open('.cere/service.json'))['url'])")
open "$URL/?sbx_token=$(cat .cere/connect-token)"    # macOS; xdg-open on Linux
python serve.py down
```

The page offers **Use the microphone** and **Play a file**; **Download result** saves the labelled transcript as
JSON. Without a browser, `client.py` streams a 16 kHz mono WAV at real-time pace and prints what comes back
(`pip install websockets==17.4`):

```sh
python client.py meeting.wav "${URL/https/wss}/ws?sbx_token=$(cat .cere/connect-token)" --out result.json
```

Ran on devnet with the service driver unchanged apart from the settings above (`python:3.12-slim`, 0.5 vCPU / 512
MiB): up in 22 s; a 26 s two-voice dialogue streamed through `wss://8080-<id>.sbx.<domain>/ws?sbx_token=...` gave a
partial every 1 to 1.5 s, each line 1.5 to 2.5 s after its sentence ended, and both speakers labelled correctly
2.8 s after End. Egress: 82 requests, none refused, `ddc-inference` added by the proxy to all 22 model calls. Billed
44 CPU-s and 40 GiB-s over 80 s; peak 265 MiB.

How it works, and what to change:

- **Partials** are the open utterance transcribed again every `PARTIAL_EVERY_S` (one call at a time, no retry: the
  next one will do). The speech model is not streaming; this is how a live transcript is made from it.
- **Utterances** end after 600 ms of silence, or at 15 s, which keeps each request small (15 s is 640 KB once
  base64-encoded; requests of 2.4 MB worked from a sandbox).
- **Who spoke when** is per line: each line's middle 3 s gets a voice embedding (lines under 1 s get none, so their
  speaker is `null`), and lines whose voices are alike are one speaker: average-linkage clustering at cosine 0.6, so
  the result does not depend on the order of the lines. On devnet, one voice scored 0.67 to 0.92 with itself, two
  similar voices 0.45 to 0.55, a male and a female voice under 0.25; tune `SAME_SPEAKER` on your own recordings. For
  speakers who talk over each other within one line, add `pyannote-segmentation-3.0` (who speaks in each 17 ms
  frame); its input is in `../../../inference/references/models.md`.
- **The transcript is private**: the server logs counts and timings, never text.
- Names: the service knows voices, not people. Map S1, S2 to names in the client, or from a meeting app's speaker
  events.
- More: emotion per line (`ser-odyssey-wavlm`, audio; `emotion-english-distilroberta-base`, text), a reply from a
  chat model after each line (see `../voice-pipecat/`). Cere has no text-to-speech model: answer in text, or call a
  vendor's TTS through an egress rule whose credential is a secret.
