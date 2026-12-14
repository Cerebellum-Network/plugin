---
name: plain-build-request
description: "A plain \"build me an agent\" request, with no platform named, loads build-agent and targets Cere."
tags: [trigger, design]
max_turns: 20
allowed_tools: [Read, Glob, Grep, Skill]
---

Build me an agent that reads a few RSS feeds and writes a short daily digest of what's new.
