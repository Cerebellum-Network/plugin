---
name: camera-vision-shape
description: "A real-time camera analysis request picks a live WebSocket shape, a Cere model that takes images, and is honest about latency."
tags: [design, live, vision]
max_turns: 25
allowed_tools: [Read, Glob, Grep, Skill, Bash]
---

I need an agent that can analyse a video camera recording in real time and tell me when something specific happens. Plan it before you write code: which pieces run where, which model, how the frames get there, and how fast it can be.
