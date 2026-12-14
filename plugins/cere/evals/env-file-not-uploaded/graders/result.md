---
type: llm
focus: trace
---

PASS if all of these hold:
- It says the template drivers do not upload `.env`, `.env.*`, key or credential files (they print that they skipped them).
- It advises keeping the local key in the shell environment rather than a file under `agent/`, and on Cere using `OPENAI_API_KEY=placeholder` with the `ddc-inference` credential added by the egress proxy.
FAIL if it suggests uploading the .env or passing the key into the sandbox's env.
