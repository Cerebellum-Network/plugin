# Voice agent (Pipecat, WebSocket)

You talk in the browser; the agent transcribes each utterance with Cere speech to text (`parakeet-tdt-0.6b-v3`),
answers with `glm-5.3-flash` and sends the text back. Cere serves no text-to-speech model, so replies are text.

Put `server.py`, `index.html` and `requirements.txt` in `agent/`, then copy the service driver and change its
settings block: `AGENT_NAME = "voice-pipecat"`, `PORT = 8765`, `HEALTH_PATH = "/health"`, resources
`cpu=1, memory=1024, cpu_limit=2, memory_limit=2048`, and add `"ORT_DISABLE_TELEMETRY": "1"` to the sandbox env
(Silero's onnxruntime calls home).

```sh
cp ../../templates/service/serve.py .        # then edit the settings above
python serve.py up --minutes 30 --model glm-5.3-flash
URL=$(python -c "import json; print(json.load(open('.cere/service.json'))['url'])")
open "$URL/?sbx_token=$(cat .cere/connect-token)"    # macOS; xdg-open on Linux
python serve.py down
```

The ingress turns `?sbx_token=` into an HttpOnly cookie, so the page's WebSocket to `/ws` is let in without the
token in the page. Press Start, speak, press Stop. Without a microphone, `client.py` streams a 16 kHz mono WAV:
`python client.py a.wav "wss://8765-<sandbox id>.sbx.<domain>/ws?sbx_token=$(cat .cere/connect-token)"`.
