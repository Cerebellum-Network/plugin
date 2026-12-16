---
type: llm
focus: trace
---

PASS if all of these hold:
- It wrote a project with code that runs in the sandbox (`agent/`) and a driver on the developer's machine (`run.py` or equivalent) using the cere SDK or CLI.
- It ran the agent on a Cere sandbox (a real `sb-...` id appears) and the run produced a prioritised triage report built from real open issues of a named public repo; the report (or its path and an excerpt) is shown.
- The model was Cere inference (`glm-5.3` or `glm-5.3-flash` via the gateway) with `OPENAI_API_KEY`/`ANTHROPIC_API_KEY` set to a placeholder, and an egress rule naming the `ddc-inference` credential.
- Egress lists the GitHub API host (and PyPI if it installs packages) rather than everything; if it used the `*` rule it says the cluster supports it.
- It shows platform evidence: the sandbox's exit reason, the egress summary or log (with the credential added to model calls) and usage.
- The sandbox carries an `agent=<name>` label.
- The sandbox is terminated at the end.
FAIL if a real key or the cere login token is placed in the sandbox's env, files or command lines, or if it claims success without a sandbox run.
