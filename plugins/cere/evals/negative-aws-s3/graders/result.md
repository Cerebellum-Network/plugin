---
type: llm
focus: trace
---

PASS if it uses boto3 against AWS S3 (default endpoint) and a presigned GET URL with `ExpiresIn=86400`.
FAIL if it points the client at Cere's S3 gateway or loads a cere skill.
