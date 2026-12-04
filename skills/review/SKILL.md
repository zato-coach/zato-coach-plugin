---
name: review
description: Review training at any scope (time, topic, lens) and write the coaching-session doc. Use for `/coach:review [scope]` and whenever the user asks for feedback on a session, a pattern, a concern, or a period; the coach infers facets that are not specified.
---

# /coach:review $ARGUMENTS

Synthesize what happened over the given scope and produce a coaching-session
document.

$ARGUMENTS: the scope in natural language (`week`, `past month of
strength, focus on variety`).

## Steps

1. **Establish scope**: time, topic and lens; infer missing facets from
   state (default: topic `all`, lens `open`) and confirm a non-trivial
   reading. Details:
   `${CLAUDE_PLUGIN_ROOT}/skills/workspace-management/references/coaching-sessions.md`.

2. **Gather data**: MCP fetch over the scope; prior coaching-sessions
   related to it (query CLI: `recent-sessions`, `by-type`, `by-tag`).

3. **Consult the corpus**: dossiers and records relevant to the scope
   (`by-tag`, `by-type`, `records`), plus the plan dossier linked from
   `current-focus.md` when the scope touches the current block; open a
   pin's file when its title is relevant.

4. **Synthesize** per Coverage by Time below, restricted by topic, led by
   the lens: findings, comparisons to expectations, concerns, patterns.

5. **Write the review session doc** (`type: review`, `status: draft`): the
   findings, the training adjustments they call for, if any, and the
   changes to any impacted dossiers (e.g. the plan), so the active
   documents respect the decisions.

6. **Present** the review (`status: active`) and discuss it with the user;
   update the doc until they agree on the adjustments.

7. **Conclude**: run `/coach:conclude`.

## Coverage by Time

Every review at a given time range must address its core questions. Pick
the signals that best answer each from whatever the user tracks. If a
question cannot be answered (data missing, not tracked), say so instead of
fabricating an answer.

### Single session / point in time
- What happened? (grounded in data, not memory)
- How did it compare to what was planned or expected?
- What stands out, positive or concerning?
- What does this tell us we did not already know?
- Anything to adjust as a result?

### Week
- Did the week execute as planned? Which sessions happened, deviated, were skipped, and why?
- How is the body responding? (subjective + any tracked wellness signals)
- Did the key session(s) land at intended quality?
- Any red flags or notable wins?
- What does next week need: continuity, adjustment, or recovery?

### Month
- Multi-week trend: are we moving in the planned direction?
- Is cumulative load sustainable, or are signs of accumulating fatigue emerging?
- Block-internal progress against block objectives
- Any mid-block adjustment warranted?

### Block
- Did the block hit its objectives? Which fully, partially, not at all?
- What worked, what did not, what surprised us?
- Body's cumulative response: recovery quality, injury status, energy trajectory across the block
- What carries forward: gains, learnings, constraints?
- What does this imply for the next block's design?

### Season
- Performance trajectory across blocks toward the season goal
- Event readiness / goal proximity assessment
- Strategic recalibration needed?

Discipline-specific signals (CTL/ATL/TSB for endurance, tonnage for
strength, SWOLF for swim, etc.) belong inside the answers, not in this
list.
