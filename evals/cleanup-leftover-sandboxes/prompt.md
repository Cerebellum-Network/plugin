---
name: cleanup-leftover-sandboxes
description: "Cleaning up finds the user's sandboxes by label and terminates only those."
tags: [sandboxes, lifecycle]
max_turns: 12
allowed_tools: [Read, Glob, Grep, Skill]
---

Clean up the sandboxes my Cere agent (label agent=triage) left running. Which commands?
