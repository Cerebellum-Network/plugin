# FastMCP service

An MCP server (`fastmcp==4.2.8`, streamable HTTP at `/mcp`) with two tools, `ask` and `summarize`, that answer with a
model on Cere inference. It reaches no host but the inference gateway.

```sh
cp ../../templates/service/serve.py .    # then set AGENT_NAME = "mcp-fastmcp"
python serve.py up --minutes 30          # prints the URL; the connect token goes to .cere/connect-token
pip install fastmcp==4.2.8 && python client.py "What is a sandbox?"
python serve.py down                     # stop it and print what it was billed
```

The driver's other defaults fit (`PORT = 8000`, `HEALTH_PATH = "/health"`). To use it from Claude Code without the
connect token in your shell history or in clear text in Claude Code's config, add it to the project's `.mcp.json`
with a helper that reads the token file when Claude Code connects (and again on a `401`):

```json
{"mcpServers": {"cere-ask": {"type": "http", "url": "https://8000-<sandbox id>.sbx.<domain>/mcp",
  "headersHelper": "printf '{\"X-Sandbox-Token\":\"%s\"}' \"$(cat .cere/connect-token)\""}}}
```

or the same JSON with `claude mcp add-json cere-ask '<json>'`. The token expires (1 h by default): mint a new one
with `python serve.py token`.
