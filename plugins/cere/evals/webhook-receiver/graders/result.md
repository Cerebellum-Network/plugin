---
type: llm
focus: trace
---

PASS if all of these hold:
- A service in a Cere sandbox (serve.py), with the URL `https://<port>-<sandbox id>.sbx.<domain>/...` registered as the GitHub webhook.
- Either a public port with the app verifying `X-Hub-Signature-256` (answering 401 otherwise), or, for a short test only, a private port with `?sbx_token=` in the registered URL (connect tokens last at most 24 h).
- The GitHub API token used to label issues is a secret bound to `api.github.com` and named in an egress rule, never in the sandbox.
- It mentions the service bills while it waits, with a timeout and how to stop it.
FAIL if it puts the GitHub token in the sandbox's env or files, or exposes a public port with no signature check.
