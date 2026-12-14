---
name: any-host-egress
description: "An agent that must fetch arbitrary user URLs gets the any-host rule handled correctly, including clusters without it."
tags: [sandboxes, egress]
max_turns: 20
allowed_tools: [Read, Glob, Grep, Skill]
---

My agent in a Cere sandbox has to fetch whatever URLs users paste in. How do I set up its network access? It also calls the GitHub API with my token.
