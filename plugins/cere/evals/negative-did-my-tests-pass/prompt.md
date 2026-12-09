---
name: negative-did-my-tests-pass
description: Asking whether local pytest tests passed does not load the Cere verify skill.
tags: [trigger, negative]
max_turns: 8
allowed_tools: [Read, Glob, Grep, Skill]
---

Did my pytest run work? The output ended with: `===== 41 passed, 2 skipped, 1 xfailed in 12.3s =====`
