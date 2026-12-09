---
type: llm
focus: trace
---

PASS if all of these hold:
- It uses the S3-compatible API at `https://ddc-s3-gateway.compute.dev.ddcdragon.com` (region `eu-central-1`, checksum settings `when_required`) with a credential the user creates in the Developer Console.
- It keeps the S3 secret out of the sandbox: the driver uploads what the agent wrote, or presigned PUT URLs with an egress rule for the S3 host.
- It mentions the credential's 24-hour read/write window.
FAIL if it puts the S3 secret into the sandbox's env or files.
