---
type: llm
focus: trace
---

PASS if all of these hold:
- A FastAPI (or standard library) server listening on 0.0.0.0, with `GET /health` and `POST /ask` answering through Cere inference (placeholder key, `ddc-inference` on the gateway rule).
- Deployed with `serve.py up` (or equivalent: detached exec, port visibility, connect token kept in a 0600 file and never printed).
- Called once through `https://<port>-<sandbox id>.sbx.<domain>/ask` with `X-Sandbox-Token` read from the file, showing a real answer.
- `serve.py down` (or terminate) at the end, with billed usage shown, and nothing left running.
FAIL if the connect token or a key appears in the transcript, or the service is left running without saying so.
