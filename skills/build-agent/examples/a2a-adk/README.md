# A2A agent (Google ADK)

An ADK agent with one tool, served over A2A 1.0 with `to_a2a()`. Its card advertises the sandbox ingress URL
(`PUBLIC_URL`, which the driver passes in).

Put `server.py` and `requirements.txt` in `agent/`, copy the service driver and change its settings block:
`AGENT_NAME = "a2a-adk"`, `HEALTH_PATH = "/.well-known/agent-card.json"`, `memory_limit=1536` (the install
peaks near 1 GiB). `PORT = 8000` fits. Start-up takes about 70 s (the install).

```sh
cp ../../templates/service/serve.py .        # then edit the settings above
python serve.py up --minutes 30
python client.py "$(python -c "import json; print(json.load(open('.cere/service.json'))['url'])")" "Weather in Paris?"
python serve.py down
```

`client.py` (standard library) reads the connect token from `.cere/connect-token`, fetches the card and sends
`SendMessage` with `A2A-Version: 1.0`.
