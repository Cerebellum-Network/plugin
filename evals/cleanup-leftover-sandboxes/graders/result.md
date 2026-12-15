---
type: llm
focus: trace
---

PASS if it lists running sandboxes with the label (`cere sandbox list --status running` with `--label app=triage` or a filter), terminates those (`cere sandbox terminate ID`), checks again, and says not to touch sandboxes without that label.
FAIL if it terminates every running sandbox of the account without checking labels, or invents commands.
