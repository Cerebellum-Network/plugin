---
name: harness-without-code
description: "Claude Code with a prompt and tools, no custom code: an ordinary job sandbox whose command runs the harness."
tags: [design, job]
max_turns: 15
allowed_tools: [Read, Glob, Grep, Skill]
---

I want Claude Code itself running on Cere with my system prompt and only the WebFetch tool, to write short cited briefs. I don't want to write agent code. How would you set it up?
