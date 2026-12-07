---
name: Hevy
description: Strength training tracker. Exercises, sets, reps, weight
auth: api-key
requires: [node]
category: strength
env-vars: [HEVY_API_KEY]
mcp-key: hevy
---

# Hevy connector

Strength and gym tracking.

## Setup

The user creates an API key in Hevy: Settings, API, generate key.

```
HEVY_API_KEY=hvy_abc123...
```

## Verify

Call `get-workout-count`, then fetch the most recent workout.

## .mcp.json block

```json
"hevy": {
  "command": "sh",
  "args": ["-c", "set -a; . ./.env; set +a; exec npx -y hevy-mcp"]
}
```
