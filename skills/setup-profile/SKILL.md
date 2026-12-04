---
name: setup-profile
description: Guided profile setup that teaches the coach who you are, section by section. Resumable across sessions.
disable-model-invocation: true
---

# /coach:setup-profile

Walks the user through filling in their coaching context, one section at a
time. This is Step 2 of onboarding — the user already has a working workspace
with platform connectors from `/coach:onboard`.

Progress lives in the open `type: onboarding` session; the digest lists
it. Continue with the first unticked section and tick each box when its
section is done. With no open session, ask which sections to cover.

## Before Starting

Remind the user: **"If you need to leave at any point, just close the session.
Next time, run `/coach:setup-profile` again; I'll know where you stopped."**

## Sections

Work through each section conversationally. Don't present a form — have a
dialogue. Ask questions, react to answers, ask follow-ups. Be a coach getting
to know a new user, not a form processor.

### Section 1: Identity

**Goal**: Fill in the Identity section of `context/profile.md`.

Ask conversationally:
- Name (or how they'd like to be addressed)
- Age (or age range — don't push if they'd rather not say)
- Training background — how long have they been training? What's their
  experience level? Complete beginner, returning after a break, experienced?

Write to `context/profile.md` → Identity section.

### Section 2: Sports & Disciplines

**Goal**: Fill in Disciplines & Platforms.

Ask:
- What sports/activities do they train? (running, cycling, swimming, strength,
  climbing, yoga, martial arts, etc.)
- For each: which platform tracks it? (connects to MCP setup from onboard)
- How serious are they about each? (competitive, structured hobby, casual)

Write to `context/profile.md` → Disciplines & Platforms section.

### Section 3: Goals

**Goal**: Fill in the Goals section of `context/profile.md`.

Ask:
- What are they working toward? Events, milestones, body composition targets,
  general fitness?
- Any timeline or target dates?
- What's the priority if goals conflict? (e.g., marathon training vs. muscle gain)

Distinguish primary goals (driving the training plan) from secondary goals
(nice-to-haves). Write to `context/profile.md` → Goals section.

### Section 4: Injuries & Constraints

**Goal**: Fill in Injuries & Movement Constraints section.

Ask:
- Any current injuries, chronic conditions, or movement limitations?
- Any past injuries that still affect training?
- Any medical restrictions? (doctor said no X, physio protocol for Y)

For each injury/condition:
- What is it?
- How does it affect training? What's off-limits, what's modified?
- Is there a medical report or physio protocol they could hand over?

Tell the user that documents (medical reports, physio protocols, other
reference material) go into `inbox/` or are pasted into the chat, now or
later. Run `/coach:add` to file them.

Write to `context/profile.md` → Injuries section.

### Section 5: Training Preferences

**Goal**: Fill in Constraints & Scheduling, Communication Style and
Personal Preferences.

Ask:
- How many days per week can they train? Which days?
- Any time-of-day constraints? (only mornings, lunch breaks, evenings)
- How long are typical sessions?
- Any equipment constraints? (home gym, commercial gym, outdoor only)
- How they want to be coached — how much detail in responses (short and
  direct, or explained), how much pushback, tone, how deep into the science
  and terminology. Optional: the coach's defaults apply for anything they
  leave open. One or two lines is enough; they can grow it over time.

Write to `context/profile.md` → Constraints & Scheduling section.
Write the coaching-style lines to `context/instructions.md` →
Communication Style (below `tech-level`); other preferences → Personal
Preferences.

### Section 6: Current Focus

**Goal**: Fill in `context/current-focus.md`: the high-level focus and the
season outline (if applicable). Shape:
`${CLAUDE_PLUGIN_ROOT}/skills/workspace-management/references/context.md`.

If a connector is working, pull their training data of the last month
only to see whether they follow a plan: recurring structure, planned
workouts in the platform, a program. Note it for the closing message.

**First, establish how they structure their training.** Ask
(conversationally, don't interrogate):
- Do they follow **structured training blocks** (a defined phase with start/end
  dates and an objective, e.g. a base block, a build, a race peak)?
- Or do they train more **day-to-day / week-to-week**: general fitness,
  longevity, pain management, rehab, or just no fixed plan right now?

- **If block-structured**: offer two options and suggest the first:
  - Plan the season and its blocks later with `/coach:plan season`, after
    setup. Leave the blocks empty for now.
  - The user already has the blocks fixed: list them now, one line each
    with dates and aim, and mark the current block.
- **If not block-structured**: leave the blocks empty (a rolling focus).

Then ask:
- What's their focus? (e.g. an event, building base, returning from
  injury, pain management, general health/longevity, no particular plan,
  or anything else)
- Do they train for races or specific events? If yes, which ones and when
  (A / B / C)?

Write to `context/current-focus.md`; replace template content with real
state.

### Completion

After all sections are done:

1. **Conclude the onboarding session.** Set `status:` to `concluded` and
   rewrite `summary:` to name what setup covered.

2. **Closing message**: Welcome them in, fully set up. Briefly summarize what
   the coach now knows about them. Mention that skills are optional: a
   skill makes the coach follow one framework, and the plugin's skill
   library is a source of ideas for their own. Point to
   `/coach:skill-builder` and run it only if the user wants. Then ask, based
   on the training structure captured in Section 6:

   - If they train in **structured blocks** (or are ready to): do they want to
     **plan the season and its blocks** (`/coach:plan season`)? The natural
     starting point for structured coaching.
   - If they already have an **ongoing plan** (seen in the Section 6 data pull
     or named by them, e.g. a plan in Intervals.icu or a program they're
     following): the coach can review it. A program from another coach is
     filed with `/coach:add` when they hand it over. Then the coach writes
     the plan dossier and links it from `current-focus.md`.
   - If they train **day-to-day / week-to-week** or are returning from a break:
     "Want me to review your recent training first?" (`/coach:review`) — no block
     required.
