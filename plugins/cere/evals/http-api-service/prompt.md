---
name: http-api-service
description: "A plain HTTP API on Cere is built as a service, called through the ingress, and stopped."
tags: [build, service, http, deploy]
max_turns: 60
allowed_tools: [Read, Write, Edit, Glob, Grep, Bash, Skill]
---

Build a small HTTP API on Cere: POST /ask with a question, it answers with a model. Deploy it, call it once and shut it down.
