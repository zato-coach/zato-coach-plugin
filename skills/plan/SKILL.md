---
name: plan
description: Plan training at any scope (time, topic, lens) with the user and push the agreed plan to the connected platforms. Use for `/coach:plan [scope]` and for any planning request in conversation; the coach infers facets that are not specified.
---

# /coach:plan $ARGUMENTS

Plan forward at the given scope, agree on the plan with the user, then
commit it to the connected platforms.

$ARGUMENTS: the scope in natural language (`week`, `the next 6 weeks of
strength, hypertrophy focus`).

## Steps

1. **Establish scope**: time, topic and lens; infer missing facets from
   state (default: topic `all`, lens `open`) and confirm a non-trivial
   reading. Details:
   `${CLAUDE_PLUGIN_ROOT}/skills/workspace-management/references/coaching-sessions.md`.

2. **Read the corpus for the scope**: dossiers and records relevant to the
   planned focus areas (`by-tag`, `by-type`, `records`) and recent review sessions
   (`by-type review`, `recent-sessions`), plus the plan dossier linked from
   `current-focus.md` when the scope touches the current block. Open a
   pin's file when its title is relevant to the scope.

3. **Check readiness and fitness capacity** when the time facet calls for
   it: wellness, load, calendar, and current performance metrics via MCP.
   If a performance metric is not
   available in the platforms, `context/`, or the dossiers (e.g. a
   performance test report), ask the user for an estimate before
   designing; never fabricate a baseline.

4. **Design** at the specificity of the time facet (Coverage by Time
   below), restricted by topic, biased by lens.

5. **Write the planning session doc** (`type: planning`, `status: draft`):
   the design, the rationale, the suggested push horizon (Push Horizon
   below), and the changes to the plan dossier, if any, or a new plan
   dossier (and archive the outgoing one), if applicable.

6. **Present** the plan (`status: active`) and discuss it with the user;
   update the doc until they agree.

7. **Conclude**: run `/coach:conclude`.

## Coverage by Time

Every plan at a given time range must specify its core elements. Pick the
detail level appropriate to what is known (user readiness, data signals,
block framework) and what the platforms can carry.

### Single session (unit)
- Workout content: sets, reps, intensity targets, durations, drills
- Where it fits in the week (key session, supporting, recovery)
- Adjustments from prior session execution or fatigue signals

### Week (microcycle)
- Every session of the week with workout content
- Rest day placement and intensity distribution (key vs supporting)
- Adaptation to current readiness signals (wellness, fatigue, recent execution)
- Coordination across disciplines when topic = `all`

### Block (mesocycle)
- Block objectives: what the user should be able to do at the end
- Weekly framework that repeats with progression
- Key sessions per week: what they target, when they occur
- Progression rule: how loads / volumes / intensities ramp
- Deload structure
- Assessment criteria: how we will know the block worked
- Optional: explicit weekly implementations from the start (some users prefer concrete blocks; others prefer week-by-week design)

### Season (macrocycle)
- Block sequence with rough date ranges
- A / B / C races or event placement
- Peak intent for each block (what it builds toward)
- Major transitions (off-season, base, build, sharpen, taper)
- Not session-level

Discipline-specific specifics (zones, RPE scales, rep schemes, etc.)
belong inside the elements, not in this list.

## Push Horizon

The push may cover a prefix of the plan to keep platform edits manageable.
For a plan of up to a month, suggest the whole plan. For a block, suggest
the first ~4 weeks and offer the whole block. For a season, suggest the
first block and offer the season skeleton (events, peaks) as well.
