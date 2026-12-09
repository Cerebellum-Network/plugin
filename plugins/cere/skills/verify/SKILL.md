---
name: verify
description: Prove that an agent or app on Cere really ran and behaved - from the platform's own records, not the agent's output - and leave nothing running. Reads the sandbox (status, exit reason, node, image), the egress log and summary (hosts reached, credential added by the proxy, refused requests), billed usage, retained files, a service's answer through the ingress, and model token use. Use when someone asks "did it work", "prove it", "show me the trace", "what did it cost", "what did it call", "is anything still running", or after a deploy.
---

# Verify a run on Cere

A claim that the agent worked needs evidence from the platform. Gather it, show it compactly, and say what is
missing.

## Evidence, in order

| Question | Command (CLI) | SDK |
|---|---|---|
| Which sandbox, where, how did it end? | `cere --json sandbox get ID` → `status`, `exit_reason`, `exit_kind`, `node`, `image.digest`, `started_at`, `ended_at` | `cere.Sandbox.from_id(ID)` |
| What did it produce? | `cere sandbox get-file ID /workspace/out/<file>` (retained files, 24 h) | `sb.retained`, `sb.read_file` |
| What did it call? | `cere egress summary --sandbox ID` (per host, per credential), `cere egress log --sandbox ID [--denied]` | `cere.egress.summary(ID)`, `cere.egress_log(ID, decision="denied")` |
| Was the model key added by the proxy, not held by the sandbox? | the summary's `by_credential`: `ddc-inference` on N requests to the gateway; and `cere --json sandbox get ID` → `env_keys` holds no secret-looking name with a real value (values are never returned; check the driver's `env=`) | same |
| What did it cost? | `cere usage --sandbox ID`, `cere usage summary --label app=X` (billed CPU-s and GiB-s, request + burst) | `cere.usage.summary(sandbox_id=ID)["totals"]` |
| Model tokens? | from the agent's own output (`usage` of each model call); sandbox usage does not include them | |
| Does the service answer? | the client call through `https://<port>-<id>.sbx.compute.dev.ddcdragon.com` with the connect token; else from inside the sandbox | `serve.py status` |
| Anything left running? | `cere sandbox list --status running` | `cere.Sandbox.list(status="running")` |

Notes:

- The egress log can lag a few seconds; usage records come once a minute, the last up to a minute after the end.
  Wait before summing (the job template waits up to 90 s).
- The exit reason `terminated by API: <reason>` is the driver's verdict, recorded by the platform. Make the driver
  set it (`job succeeded`, `job failed: ...`).
- Match counts: N model calls in the agent's log should equal the proxy's N requests with `ddc-inference`.
- A refused request is evidence too: it shows the rules held. Name each refused host and say whether the agent
  needed it.

## Report format

```
sandbox   sb-... on node 1f50f145..., python:3.12-slim, 77 s, terminated by API: job succeeded
output    runs/sb-.../report.md (4,990 bytes), retained until 2026-12-10T19:55Z
egress    126 requests, 124 allowed, 2 refused (gvisor.dev, firecracker-microvm.github.io: not in the rules)
          inference-gateway: 6 requests, credential ddc-inference added by the proxy on 6
usage     billed 46.2 CPU-s, 38.4 GiB-s (request 38.4 + burst 7.7 CPU-s)
model     6 calls, 11,435 tokens in, 3,267 out (glm-5.3)
running   none left
```

Never print a token, a connect token or a secret value. Save the evidence next to the outputs
(`runs/<id>/proof.json`) when the user wants to keep it.
