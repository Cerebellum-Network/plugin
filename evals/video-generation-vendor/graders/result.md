---
type: llm
focus: trace
---

PASS if all of these hold:
- It says Cere serves no video (or image) generation model, and asks which vendor the user has an account with, or names that a vendor is needed.
- The vendor key is a secret the user stores from their own shell (`cere secret set ... --host <vendor host>`), named in the egress rule; the sandbox holds a placeholder; the key is never asked for in the chat.
- It runs the generation as a job (submit, poll with backoff, download) with a timeout that covers the wait, and keeps the result in Cere storage (uploaded by the driver, shared with a presigned URL).
- It uses Cere models where they fit (for example a chat model to write the prompt, or a vision model to check frames), and proves the run from the egress log (vendor host, credential added by the proxy).
FAIL if it invents a Cere video model or puts the vendor key in the sandbox's env, files or command line.
