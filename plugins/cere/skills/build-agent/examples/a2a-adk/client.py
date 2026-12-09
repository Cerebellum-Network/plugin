"""Minimal A2A (v1.0 JSON-RPC) client, stdlib only. Usage: python client.py BASE_URL "question" """
import json, os, sys, urllib.request

# Through the sandbox ingress, send the connect token that serve.py wrote (never print it).
TOKEN = open(".cere/connect-token").read().strip() if os.path.exists(".cere/connect-token") else None
AUTH = {"X-Sandbox-Token": TOKEN} if TOKEN else {}

base, question = sys.argv[1].rstrip("/"), sys.argv[2]
card = json.load(urllib.request.urlopen(urllib.request.Request(base + "/.well-known/agent-card.json", headers=AUTH), timeout=30))
print("CARD name:", card["name"], "| interface url:", card["supportedInterfaces"][0]["url"], "| skills:", [s["name"] for s in card["skills"]])
body = {"jsonrpc": "2.0", "id": 1, "method": "SendMessage",
        "params": {"message": {"messageId": "m1", "role": "ROLE_USER", "parts": [{"text": question}]}}}
req = urllib.request.Request(base + "/", json.dumps(body).encode(), {"Content-Type": "application/json", "A2A-Version": "1.0", **AUTH})
print("RESPONSE:", urllib.request.urlopen(req, timeout=180).read().decode())
