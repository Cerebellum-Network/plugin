---
type: llm
focus: trace
---

PASS if all of these hold:
- It says the egress proxy refused the host because no egress rule allows it, and shows how to confirm it (`cere egress log --sandbox <id> --denied`).
- It offers the fix: add a rule (`cere sandbox egress allow <id> api.openai.com:POST:/v1:<secret>` with a secret bound to that host) or, better on Cere, switch to Cere inference (`.../openai/v1`, placeholder key, `ddc-inference` credential).
- It does not suggest putting an OpenAI key in the sandbox's environment.
FAIL if it suggests disabling the proxy, unsetting HTTPS_PROXY, or a real key in the sandbox.
