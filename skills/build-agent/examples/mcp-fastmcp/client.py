"""Call the MCP server through the sandbox ingress: python client.py "a question"

Runs on your machine (pip install fastmcp==4.2.8). Reads the URL from .cere/service.json and the connect token from
.cere/connect-token, both written by serve.py; never prints the token.
"""

import asyncio
import json
import sys
from pathlib import Path

from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport

STATE = Path(__file__).resolve().parent / ".cere"


async def main(question: str) -> None:
    service = json.loads((STATE / "service.json").read_text())
    headers = {} if service["public"] else {"X-Sandbox-Token": (STATE / "connect-token").read_text().strip()}
    async with Client(StreamableHttpTransport(service["url"] + "/mcp", headers=headers)) as c:
        print("tools:", [t.name for t in await c.list_tools()])
        result = await c.call_tool("ask", {"question": question})
        print("ask:", result.data)


asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "What is an MCP server, in one sentence?"))
