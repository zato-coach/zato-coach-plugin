---
name: update-profile
description: Update the user's profile (identity, disciplines, goals, constraints, or injuries). Use when a session surfaces a profile change.
---

# /coach:update-profile $ARGUMENTS

Update `context/profile.md` with what changed. $ARGUMENTS: optional, what
to update (e.g. "add a goal", "new work schedule", "update injuries"). If
empty, ask.

## Metrics

When a metric changes (thresholds, zones, FTP, weight, max HR):

- Update it on the platform that holds it, via MCP.
- If the profile states the metric too, update it there as well. Do not
  add a metric to the profile when it has another home, unless the user
  asks for it.
