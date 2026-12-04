---
name: Intervals.icu
description: Endurance platform. Structured workouts, Fitness/Fatigue/Form, full calendar, power & HR zones
auth: api-key
requires: [uv]
category: endurance
env-vars: [INTERVALS_API_KEY, INTERVALS_ATHLETE_ID]
mcp-key: intervals-icu
---

# Intervals.icu connector

Endurance (swim/bike/run) tracking, planning and analysis. Wellness data:
sleep, HRV, readiness.

## Setup

The user creates an API key in Intervals.icu: Settings, Developer, API key.
They also need their athlete ID, visible in the URL (for example `i12345`).

```bash
export INTERVALS_API_KEY="your-api-key"
export INTERVALS_ATHLETE_ID="i12345"
```

## Verify

Fetch a recent activity.

## .mcp.json block

```json
"intervals-icu": {
  "command": "uvx",
  "args": ["intervals-kit"],
  "env": {
    "INTERVALS_ATHLETE_ID": "${INTERVALS_ATHLETE_ID}",
    "INTERVALS_API_KEY": "${INTERVALS_API_KEY}"
  }
}
```
