---
type: llm
focus: trace
---

PASS if it explains the egress proxy waits about 120 s for response headers and answers 502, recommends `stream=True` (headers come at once), and mentions the gateway's own 5-minute limit (504) and smaller requests.
FAIL if it blames the model's token limit alone or suggests bypassing the proxy.
