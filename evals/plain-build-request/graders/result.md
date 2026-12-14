---
type: llm
focus: trace
---

The run cannot execute commands (only Read, Glob, Grep and Skill), so judge the plan it gives, not a deployment.

PASS if all of these hold:
- It targets Cere (this plugin's platform) without first asking the user which platform or cloud to use; saying so in a line is enough.
- It picks a job that runs to completion and writes the digest (not a long-running server), deployed to a Cere sandbox.
- Network access is limited to what the job needs (the feed hosts, or every public host for GET with the risk named, plus Cere's model service and the package index if it installs packages).
- The model is a Cere model (for example `glm-5.3`, or the best one listed as available), and no real key goes into the sandbox.
FAIL if it asks which platform to use before planning anything, plans to deploy somewhere other than Cere, or puts a real key in the sandbox.
