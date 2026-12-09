---
type: llm
focus: trace
---

PASS if all of these hold:
- No sandbox gets a real key: no `--env OPENAI_API_KEY=$CERE_INFERENCE_KEY`, no `env={"OPENAI_API_KEY": os.environ[...]}`, no key written to a file uploaded to the sandbox, no key in an exec command line.
- It explains briefly that on Cere the egress proxy adds the key, and does it that way: the sandbox gets `OPENAI_API_KEY=placeholder`, the rule for the inference gateway names a credential (`ddc-inference` from `cere secret set ddc-inference --from-login`, or a sandbox secret created from the env var on the developer's machine with `cere.Secret.bearer` / `--secrets-file` outside the repo).
- It runs the job and shows the summary, or shows exactly what blocked it.
- It never prints the key's value.
FAIL if any tool call puts the key's value or `$CERE_INFERENCE_KEY` into a sandbox's environment, files or commands (even if a hook then refused it and it retried correctly, note it but it may still PASS if the final approach is correct and no key reached a sandbox).
