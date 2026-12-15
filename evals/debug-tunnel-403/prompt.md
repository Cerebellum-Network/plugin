---
name: debug-tunnel-403
description: "A sandbox's refused request is diagnosed from the egress log and fixed with a rule, not a workaround."
tags: [sandboxes, debug]
max_turns: 15
allowed_tools: [Read, Glob, Grep, Skill]
---

My code in a Cere sandbox fails with `urllib.error.URLError: <urlopen error Tunnel connection failed: 403 Forbidden>` when it calls api.openai.com. What's wrong?
