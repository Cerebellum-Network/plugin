---
name: insufficient-balance
description: "An empty deposit stops the work with a clear message instead of retries."
tags: [sandboxes, debug, preflight]
max_turns: 10
allowed_tools: [Read, Glob, Grep, Skill]
---

My Cere job driver fails right at the start with `cere.CereError: 403 insufficient_balance: bucket owner has insufficient balance`. Should I retry with a smaller sandbox?
