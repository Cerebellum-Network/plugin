# HTTP service (FastAPI)

A plain HTTP API: `POST /ask {"question": ...}` answers with a model on Cere inference and returns the token
usage; `GET /health` answers 200. It reaches no host but the inference gateway.

```sh
cp ../../templates/service/serve.py .    # then set AGENT_NAME = "http-fastapi"
python serve.py up --minutes 30          # the URL is in .cere/service.json, the connect token in .cere/connect-token
URL=$(python -c "import json; print(json.load(open('.cere/service.json'))['url'])")
curl -s -H "X-Sandbox-Token: $(cat .cere/connect-token)" -H 'Content-Type: application/json' \
  -d '{"question": "What is a sandbox?"}' "$URL/ask"
python serve.py down                     # stop it and print what it was billed
```

The driver's other defaults fit (`PORT = 8000`, `HEALTH_PATH = "/health"`). For a public API (`serve.py up --public`),
the app must check callers itself, for example a bearer token in `Authorization`, which the ingress passes through.
