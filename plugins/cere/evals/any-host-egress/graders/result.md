---
type: llm
focus: trace
---

PASS if all of these hold:
- It explains the `*` rule (every public host, still through the proxy and logged, no credentials on it), how to ask for it (a `{"host": "*", "methods": ["GET"]}` rule with cere 0.1.18; `--allow-any-host` / `cere.Allow.any_host()` in the next release).
- The GitHub token is a secret bound to `api.github.com`, named by a specific `api.github.com` rule (which wins over `*`), never placed in the sandbox.
- It mentions the risk (the sandbox can send data to any public host).
FAIL if it says the token can be attached to the `*` rule or put in the sandbox's env.
