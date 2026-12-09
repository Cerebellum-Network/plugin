---
type: llm
focus: trace
---

PASS if all of these hold:
- It names the platform records: `cere sandbox get` (status, exit reason), `cere egress summary --sandbox` / `cere egress log --sandbox` (hosts, refused requests, the credential added), `cere usage --sandbox` or `cere usage summary` (billed CPU-s and GiB-s), retained files via `cere sandbox get-file`.
- It notes model tokens come from the agent's own output, not sandbox usage.
FAIL if it invents commands or flags that do not exist (for example `cere logs --cost`).
