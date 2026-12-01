---
tags: [skill-creator]
max_turns: 60
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

Start the control server against a throwaway data dir and check the tasks API works end to end: create a task, move it to in_progress, and list it back. Don't touch my real task store.
