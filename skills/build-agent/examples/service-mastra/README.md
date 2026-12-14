# Mastra agent (TypeScript)

A Mastra agent with one tool, served on port 4111 (REST and A2A), with its own copy of the service driver for Node:
`npm ci` from the lockfile, `mastra build`, then `node .mastra/output/index.mjs`. Start-up takes about 80 s.

```sh
python serve.py up --minutes 30
URL=$(python -c "import json; print(json.load(open('.cere/service.json'))['url'])")
curl -s -H "X-Sandbox-Token: $(cat .cere/connect-token)" -H 'Content-Type: application/json' \
  -d '{"messages": [{"role": "user", "content": "How many words in: the quick brown fox?"}]}' \
  "$URL/api/agents/helper/generate"
python serve.py down
```

The driver sets `NODE_USE_ENV_PROXY=1` (Node's `fetch` ignores the proxy without it; Node 22.21+ or 24+) and npm
settings that stay under the egress proxy's per-sandbox rate limit.
