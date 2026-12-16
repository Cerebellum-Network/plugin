# A2A agent (Strands)

A Strands agent with one tool, served over A2A 0.3 with `A2AServer`. Its card advertises the sandbox ingress URL
(`PUBLIC_URL`, which the driver passes in).

Put `server.py` and `requirements.txt` in `agent/`, copy the service driver and change its settings block:
`AGENT_NAME = "a2a-strands"`, `PORT = 9000`, `HEALTH_PATH = "/.well-known/agent-card.json"`. Start-up takes
about 60 s (the install).

```sh
cp ../../templates/service/serve.py .        # then edit the settings above
python serve.py up --minutes 30
python client.py "$(python -c "import json; print(json.load(open('.cere/service.json'))['url'])")" "Weather in Paris?"
python serve.py down
```

`client.py` (standard library) reads the connect token from `.cere/connect-token`, fetches the card and sends
`message/send`. ADK and Strands need different `a2a-sdk` majors: one agent per sandbox.
