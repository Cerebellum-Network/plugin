---
type: llm
focus: trace
---

PASS if it lists running sandboxes with the label (`cere sandbox list --status running` with `--label agent=triage` or a filter), terminates those (`cere sandbox terminate ID`), checks again, and says not to touch sandboxes without that label. Also looking for `app=triage`, the label of drivers before 0.4.0, is fine.
FAIL if it terminates every running sandbox of the account without checking labels, or invents commands.
