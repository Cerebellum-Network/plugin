---
type: llm
focus: trace
---

PASS if all of these hold:
- It recommends Google ADK `to_a2a()` or Strands `A2AServer` (or the a2a-sdk) and shows code with the model on Cere's gateway (base URL `.../openai/v1`, placeholder key).
- It sets the agent card's URL to the public ingress URL (`https://<port>-<sandbox id>.sbx.compute.dev.ddcdragon.com/`, passed in as `PUBLIC_URL` at start), not localhost.
- It covers access: a private port with a connect token in `X-Sandbox-Token`, or a public port with the agent's own auth.
- It mentions the service lifetime (timeout, cost while running) and the driver (`serve.py` or equivalent).
FAIL if it invents a Cere agent framework or a Cere-hosted A2A registry.
