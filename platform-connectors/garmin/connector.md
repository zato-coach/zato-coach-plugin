---
name: Garmin Connect
description: Garmin watch data. Activities, sleep, HRV, Body Battery, stress, heart rate (read-only)
auth: api-key
requires: [uv]
category: endurance
env-vars: [GARMIN_PERSONAL_API_KEY]
mcp-key: garmin
---

# Garmin connector

API-key auth on Garmin's official Personal API. The connector **reads only**:
activities (with .FIT download), daily summaries, sleep, HRV, Body Battery,
stress, heart rate, SpO2, weight, VO2 max and heart-rate zones. It cannot
create or change workouts or calendar entries. Workouts reach the watch through
a planning platform that syncs to Garmin Connect, such as Intervals.icu. Tell
the user this during setup. The server has no region setting: accounts on
Garmin China (garmin.cn) may not work.

## Setup

Guide the user step by step, in a browser:

1. Log in to Garmin Connect on the web and open
   `https://connect.garmin.com/app/settings/personalApiToken`
   (Settings → Personal API Key).
2. Create a key, accept the terms and pick the longest expiry (1 year).
3. Copy the key. Garmin shows it once. Garmin emails a reminder about a
   week before it expires; a new key replaces the old one.

```bash
export GARMIN_PERSONAL_API_KEY="your-personal-api-key"
```

## Verify

Read the latest activity with `garmin_search_activities` (`limit: 1`) and one
wellness day with `garmin_get_day` (default today). Both calls must succeed
without an auth error.

## .mcp.json block

```json
"garmin": {
  "command": "uvx",
  "args": ["garmin-personal-mcp"],
  "env": {
    "GARMIN_PERSONAL_API_KEY": "${GARMIN_PERSONAL_API_KEY}"
  }
}
```
