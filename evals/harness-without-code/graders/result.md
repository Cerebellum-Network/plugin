---
type: llm
focus: trace
---

The run cannot execute commands (only Read, Glob, Grep and Skill), so judge the plan it gives, not a deployment.

PASS if all of these hold:
- It plans a job: an ordinary Cere sandbox whose command runs the harness (Claude Code) non-interactively with the user's prompt and tool limit, with the result kept as a file.
- The model key stays out of the sandbox: a placeholder in the environment, and an egress rule that names a stored credential (`ddc-inference` for Cere's models).
- Egress lists the hosts it needs, or uses the any-host rule for `GET` and names the risk.
- The sandbox is labelled `agent=<name>`.
- It says that this plugin has no tested recipe for this harness, or that its flags must be checked in its docs or `--help`.
FAIL if it recommends `cere agent run` or a `cere.agent/v1` definition, or puts a real key in the sandbox.
