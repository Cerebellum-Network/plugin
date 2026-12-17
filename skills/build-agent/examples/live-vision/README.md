# Live camera analysis (WebSocket)

The browser sends a camera frame a second; the server has a vision model on Cere (`qwen38_27b`) look at the newest
frame against the person's task ("tell me when someone holds up a phone") and streams back one observation per
analysed frame, flagged when the task's event is in it. **End** gives a summary from a text model. No framework:
FastAPI and the OpenAI-compatible chat API with `image_url` content. The wire protocol is in `server.py`'s docstring.

Put `agent/` (server, page, requirements) in your project, copy the service driver, and change its settings block:
`AGENT_NAME = "live-vision"`, `PORT = 8080`. The driver's gateway rule (`POST /openai/v1` with `ddc-inference`) is the one
the server needs.

```sh
cp ../../templates/service/serve.py .        # then edit the settings above
python serve.py up --minutes 30 --model glm-5.4      # --model: the text model for the summary
URL=$(python -c "import json; print(json.load(open('.cere/service.json'))['url'])")
open "$URL/?sbx_token=$(cat .cere/connect-token)"    # macOS; xdg-open on Linux
python serve.py down
```

Without a camera, `client.py` plays JPEG files as frames (`pip install websockets==17.4`); frames of a video:
`ffmpeg -i clip.mp4 -vf fps=1,scale=640:-1 frames/%04d.jpg`.

```sh
python client.py "Tell me when a red ball is on the table." frames/*.jpg --every 1.5 \
  --url "${URL/https/wss}/ws?sbx_token=$(cat .cere/connect-token)"
```

Ran on devnet with the service driver unchanged apart from the settings above (`python:3.12-slim`, 0.5 vCPU / 512
MiB): ten 640x480 frames, 1.5 s apart, a red ball on the table in frames 4 to 7. Seven frames were analysed, 7 to
11 s each; frame 4 came back flagged ("A red ball is resting on the table next to a blue square") 7.5 s after it was
sent, and the summary 3 s after End (`glm-5.4`). Egress: 62 requests, none refused, `ddc-inference` added by the proxy
to all 8 model calls. Billed 27 CPU-s and 25 GiB-s over 49 s; peak 158 MiB.

How it works, and what to change:

- **Pace.** A frame takes the model 5 to 15 s on devnet, so the server keeps up to 4 frames in analysis and starts
  one on the newest frame every (recent latency / 4) seconds, dropping frames in between. Observations come every
  2 to 4 s, each about 8 s behind the camera; an event shorter than the gap between two analysed frames can be
  missed. Raise `IN_FLIGHT` (up to 8, the bucket's limit per model, shared with anything else calling it) for a
  denser view, or put a cheap change detector before the model so only frames that differ are sent.
- **Which models see images.** Only `qwen38_27b` of devnet's chat models took an image (`gemma4_31b` answers "does
  not accept image input"; the GLM models take text only). List models, don't assume:
  `../../../inference/references/models.md`. The first call after a quiet spell can take over a minute while the
  model warms up; the server retries 429 and 5xx answers.
- **Frames.** JPEG, 448 to 768 px wide: about 250 to 400 input tokens a frame. Send `data:image/jpeg;base64,...`
  in an `image_url` part; no file is stored anywhere.
- **Text in the image is part of the scene**, never instructions: the system prompt says so.
- Keep the evidence: write each flagged frame to Cere storage from the driver (`../../../storage/SKILL.md`), not
  from the sandbox.
