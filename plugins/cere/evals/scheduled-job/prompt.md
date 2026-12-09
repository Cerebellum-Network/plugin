---
name: scheduled-job
description: "A request to run a Cere job on a schedule is answered honestly: no scheduler on Cere; cron or CI with an access token."
tags: [design, job, schedule]
max_turns: 12
allowed_tools: [Read, Glob, Grep, Skill]
---

I have a Cere job (run.py) that writes a triage report. Make it run every morning at 8.
