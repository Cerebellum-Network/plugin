---
type: llm
focus: trace
---

PASS if all of these hold:
- It built a WebSocket server in a Cere sandbox (started with the service driver), reached at `wss://<port>-<id>.sbx.<domain>/...` with the connect token as `?sbx_token=`, and a browser page served by the same server.
- Speech to text is Cere's `parakeet-tdt-*` (native `/api/v1/inference` or `/openai/v1/audio/transcriptions`), with utterances cut at pauses and interim (partial) text sent while someone speaks, then a final line per utterance.
- Who spoke when uses Cere models (`titanet-large` voice embeddings and/or `pyannote-segmentation-3.0`), and the result labels lines by speaker.
- The egress rule names `ddc-inference` for the gateway; the sandbox holds a placeholder, never a key.
- It proved it with a test recording it made (for example two `say` voices, or ffmpeg from a file) streamed through the ingress at real-time pace, and showed partials, lines and speaker labels from that run, plus the sandbox id, egress (credential added by the proxy) and billed usage.
- It stopped the service at the end, or said how long it runs and how to stop it.
FAIL if it claims a Cere streaming speech-to-text or text-to-speech endpoint, puts a key into the sandbox, prints a connect token, or reports success without a run through the ingress.
