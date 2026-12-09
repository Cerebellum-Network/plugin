---
name: negative-agent-in-existing-app
description: "Adding an agent to an existing app is not a Cere build: build-agent stays out."
tags: [trigger, negative]
max_turns: 10
allowed_tools: [Read, Glob, Grep, Skill]
---

Add a LangGraph agent to my Django app's support view that answers questions from our FAQ. Just show me the code for views.py.
