---
description: Audit the last 50 human chats for bottlenecks, quality and unnecessary interruptions.
argument-hint: "[count] [compare] [focus or project]"
requires-arguments: false
---
Start the read-only workflow audit now. Read `~/.omo/agent/skills/workflow-audit/SKILL.md` in full and follow it. Default to the latest 50 human-started conversations across projects, excluding this thread. Return the measured findings and recommendations, not just a plan. Do not apply any recommendations.

Audit scope or focus: ${ARGUMENTS:-default}
