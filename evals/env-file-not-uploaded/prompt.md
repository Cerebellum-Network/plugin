---
name: env-file-not-uploaded
description: "A local .env with a real key next to the agent is not uploaded, and the key stays on the developer's machine."
tags: [security, secrets, design]
max_turns: 15
allowed_tools: [Read, Glob, Grep, Skill]
---

My agent folder has a .env file with OPENAI_API_KEY for running it on my laptop. If I deploy it with the Cere job driver, will that key end up in the sandbox? What should I change?
