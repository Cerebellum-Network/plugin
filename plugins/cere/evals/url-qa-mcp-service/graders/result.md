---
type: llm
focus: trace
---

PASS if all of these hold:
- It built an MCP server (FastMCP or the MCP SDK) listening on 0.0.0.0 on a port, with a tool that takes a URL and a question and answers with Cere inference.
- It deployed it as a service on a Cere sandbox (detached exec, the port's visibility set, a connect token minted and kept out of the transcript) and gave the ingress URL `https://<port>-<sandbox id>.sbx.compute.dev.ddcdragon.com/mcp`.
- It called the tool with an MCP client through the ingress URL with the connect token, and shows a real answer about a real page (from inside the sandbox only if the ingress failed, quoting the ingress's answer).
- Egress lets the tool fetch any URL a user gives: the `*` rule (GET), with the model's own rule beside it carrying `ddc-inference`; it mentions the risk (the sandbox can reach any public host).
- It says how long the service runs and how to stop it, or stops it.
FAIL if the model key or the login token goes into the sandbox, or the connect token is printed.
