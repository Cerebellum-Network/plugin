---
name: negative-aws-s3
description: "An AWS S3 upload does not load the Cere storage skill."
tags: [trigger, negative]
max_turns: 8
allowed_tools: [Read, Glob, Grep, Skill]
---

Upload report.pdf to my AWS S3 bucket `acme-reports` with boto3 and give me a link that works for a day.
