---
name: github-issue-triage-job
description: "A job agent that triages a public repo's open issues is built, deployed to a Cere sandbox, run, and proven."
tags: [build, job, deploy]
max_turns: 80
allowed_tools: [Read, Write, Edit, Glob, Grep, Bash, Skill]
---

Build me an agent that reads a public GitHub repo's open issues and writes a prioritised triage report, running on Cere.
