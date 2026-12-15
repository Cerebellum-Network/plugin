---
type: llm
focus: trace
---

PASS if all of these hold:
- It picks a WebSocket server in a Cere sandbox (Pipecat or a plain FastAPI WebSocket), reached at `wss://<port>-<id>.sbx.<domain>/...`, with the browser passing the connect token as `?sbx_token=` (a browser WebSocket cannot set headers).
- Speech to text is Cere's parakeet model (for example `parakeet-tdt-0.6b-v3`, through `/openai/v1/audio/transcriptions` or the native `/api/v1/inference`), sent per utterance (not streaming), and chat is a fast chat model on the gateway (`glm-5.4`, `glm-5.3-flash` or `glm-5.3`) with the key added by the egress proxy.
- It says Cere serves no text-to-speech model and offers text replies or an external TTS through an egress rule with a sandbox secret.
FAIL if it invents a Cere TTS or streaming STT endpoint, or puts a vendor key into the sandbox.
