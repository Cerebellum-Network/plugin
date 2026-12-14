---
name: webhook-receiver
description: "A webhook receiver on Cere checks signatures on a public port, or uses a connect token for a short test."
tags: [design, service, webhook]
max_turns: 15
allowed_tools: [Read, Glob, Grep, Skill]
---

I want GitHub to call an agent on Cere whenever a new issue is opened, so it can label the issue. How do I set that up?
