---
name: long-call-502
description: "A 502 after about two minutes from a sandbox is traced to the egress proxy's header timeout."
tags: [inference, debug]
max_turns: 10
allowed_tools: [Read, Glob, Grep, Skill]
---

My agent in a Cere sandbox asks glm-5.3 for long reports and gets `502 upstream timeout` after about two minutes. Shorter answers work. What's going on?
