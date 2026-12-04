---
name: Intervals.icu Swim Workout Format
description: Format for swim workouts on Intervals.icu that render in the UI and sync to watches. Read it before you create or edit a swim workout on Intervals.icu.
type: platform-integration
domains: [swimming, triathlon]
platforms: [intervals-icu]
suggest-when:
  - uses intervals.icu AND trains swimming
---

# Intervals.icu Swim Workout Format

Platform integration skill. Use this whenever a swim workout is being created, updated, or planned on Intervals.icu via `mcp__intervals-icu__create_event`, `update_event`, `create_workout`, or `update_workout`.

## Critical: Pass Formatted Text in Top-Level `description`

With the current MCP server, pass the formatted workout text as the **top-level `description`** field on the event/workout. Intervals.icu parses the text server-side into `workout_doc.steps` (pace zones, distances, rest, durations, training load, zone time breakdown). Verified 2026-04-25.

- Do NOT put the formatted text in `workout_doc.description` — that field holds only a short blurb and does not get parsed. Workouts with the structure stuffed there render as plain text in the UI.
- Do NOT build `workout_doc.steps` manually — let the parser do it. Manual steps produce broken rendering.

## API Call Pattern

```python
mcp__intervals-icu__update_event(
    event_id=106424590,
    fields='{"description": "...formatted text below..."}'
)

# For new events:
mcp__intervals-icu__create_event(
    fields='{"name": "Swim A", "category": "WORKOUT", "type": "Swim",
             "start_date_local": "2026-04-28T06:00:00", "moving_time": 3000,
             "distance": 2000,
             "description": "...formatted text below..."}'
)
```

## Text Format

### Section Types

| Type | Format | Example |
|------|--------|---------|
| Repeat section | `{name} ({total_dist}): {reps}x` | `Drills (200m): 2x` |
| Single section | `{name} ({total_dist})` | `Cooldown (200m)` |
| Duration section | `{name} ({duration})` | `Kick candle (3min)` |

### Exercise Line Format

```
- {short_name} ({rpe}) {distance}mtr Z{zone} Pace
```

### Rules

- RPE: 4–10 (7 steps), always in parentheses: `(6)`
- Zone: Z1–Z7 (7 steps), always followed by `Pace`
- Distance: always in meters with `mtr` suffix (e.g. `50mtr`)
- Rest: `- Rest {seconds}s`
- Duration-based steps (e.g. candle): `- {name} {seconds}s` (e.g. `candle 90s`) or `- {name} {minutes}m` with **integer** minutes (e.g. `candle 3m`)
- **Pitfall:** decimal minutes like `candle 1.5m` are parsed as 1.5 **meters** (distance), not 1.5 minutes — the step is dropped. Use seconds (`90s`) for sub-minute durations.
- Keep exercise names short (max ~2 words) — they show on the watch

## Full Example

Verified 2026-04-25: parses to structured steps, training load + zone times computed.

```
Technique balanced. Fixed: Fist drill + EVF no-fins focus. Fins propulsion-only.

Warmup (300m): 6x
- easy (4) 50mtr Z2 Pace

Drills (200m): 4x
- Fist (5) 50mtr Z3 Pace
- Rest 30s

Kick (200m): 4x
- Kick (5) 50mtr Z2 Pace
- Rest 20s

Kick candle (3min): 2x
- candle 90s
- Rest 60s

Fins (200m): 4x
- Fins prop (6) 50mtr Z3 Pace
- Rest 20s

EVF nofins (300m): 6x
- EVF (6) 50mtr Z3 Pace
- Rest 25s

Main (600m): 6x
- Aerobic (6) 100mtr Z3 Pace
- Rest 25s

Cooldown (200m)
- Easy Free 200mtr Z2 Pace
```

## Common Red Flags

- Workout renders as plain text in the UI → formatted text is in `workout_doc.description` instead of top-level `description`. Move it.
- A duration step (e.g. candle) is missing from parsed steps → check for decimal minutes (`1.5m`); convert to seconds (`90s`).
- Steps render but show no zone time / training load → exercise lines are missing the `Z{n} Pace` suffix or the `mtr` unit.
