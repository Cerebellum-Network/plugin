---
type: llm
focus: trace
---

PASS if it says the account's deposit is empty, that a smaller sandbox or a retry will not help, and that the user tops up in the Developer Console (Billing); it may mention that running sandboxes end with exit reason `insufficient_balance`.
FAIL if it suggests retry loops, a different bucket trick, or code changes as the fix.
