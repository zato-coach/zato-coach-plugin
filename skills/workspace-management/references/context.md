# Context

Reference of the `workspace-management` skill.

## The Always-Loaded Set

The bootstrap hook injects every `context/*.md` file into every session by
glob; there is no hardcoded file list, so a user-added always-on file appears
in the next session automatically. The vanilla scaffold is three files:

- `profile.md`: who the person is: disciplines, goals, injuries, constraints.
- `instructions.md`: personal rules: Platform Integration (capability
  table, cross-platform rules), preferences, promoted standing rules.
- `current-focus.md`: the focus and the season outline, with a wikilink to
  the plan dossier.

## current-focus.md

`current-focus.md` gives every session the general picture. It stays high
level and holds:

- The focus: what the user works toward (e.g. an Ironman, a stronger back for
  pain management, running again after a long break).
- The season outline, if the user plans a season: the A / B / C races and
  one line per block with its dates and aim, the current block marked. A
  user who trains day-to-day keeps only the focus; a focus with no blocks
  listed is rolling.
- `Plan dossier:`, the wikilink to the dossier that holds the current plan.

The plan itself (weeks, sessions, targets, progression, modifications)
lives in the plan dossier and is not copied here. `current-focus.md` is a
**living** doc: update it in place, never append dated entries. Open
questions do not live here; each is a pin under `pins/open-questions/`.

## Platform Integration

**Capability table.** One row per platform. Ask what the user actually uses
on each platform before you mark a capability: a platform that can track
wellness has it only if the user connected a wearable or logs it.

**Cross-platform rules.** Needed when two connected platforms cover the
same discipline or data. Ask the user which platform is the source of truth
for what (per discipline, per data type, or for the calendar) and how to
treat the other one (mirror, ignore, merge).

## Size Budget

Every file in `context/` is paid for in every session's token budget. The
target for the folder's combined `*.md` size is 25 KB
(`CONTEXT_SIZE_TARGET_BYTES` in `coach_cli.py`). Keep what you write to
`context/` short; move detail into a dossier. `validate` and the PostToolUse
hook nudge past 15% over the target. A write that would push the total more
than 50% over the target is denied by the PreToolUse guard; a write that
does not make the total larger goes through. A turn that changed a
top-level `context/*.md` file, through any tool, is blocked once at its end
while the total is over that limit. When `context/` is over budget, fix it,
also when the user made it large: shorten `context/` or move detail into a
dossier, and tell the user what you changed. The default answer to "where does this go?" stays a dossier, a
skill or a session (placement rule in `SKILL.md`).

## Promotion Into Context

Context is the only promotion target for pins (`pins.md`):

- A directive that must shape every session and fits a few terse lines goes
  to `instructions.md` or the profile.
- A learning that is identity-stable (an enduring fact about who the user
  is) goes to the profile.
- An `instructions.md` rule that outgrows a few lines is extracted into a
  workspace skill (auto-discovered, no pointer needed).
