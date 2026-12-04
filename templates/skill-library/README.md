# Skill Library

Curated coaching skills that users can browse, select, and customize.

## Library skills and framework plugins

The skills in this folder are library skills: copied into the workspace,
edited by the user, never updated. A framework that needs executable tools,
its own subagent, its own commands, reference material the user is not meant
to edit, or a release cadence of its own ships as its own plugin instead, in
the zato marketplace or in another marketplace.

## What Makes a Good Skill

A skill earns its existence by providing a **specific, opinionated framework** that
the coach enforces consistently across sessions. The LLM already knows general
training knowledge — a skill's value is **consistency**, not only information.

Without a skill, the coach picks the approach per question from general training
knowledge and widely used frameworks. With a polarized training
skill installed, every session, plan and review is filtered through that lens.

**A good skill:**
- Commits to a specific methodology (not "here are 5 approaches, pick one")
- Defines clear rules the coach should follow every session
- Includes decision criteria (when to progress, when to back off, when to deviate)
- Is opinionated enough that two different skills for the same domain would give
  different advice
- Writes its rules as defaults. The user can overrule any of them: the coach
  names the trade-off once and follows the user
- Holds a precise value (a percentage, a dose, a zone) only where the
  framework depends on it. Values that depend on the user, and general
  knowledge, stay out

**Not a good skill:**
- Generic domain overview ("here's what endurance training is")
- A list of options without a recommendation
- Content the LLM already knows and would apply correctly without instruction

## Skill Types

### Training Philosophy Skills
Encode a specific training methodology for a domain. Examples:
- A polarized endurance approach (80/20 intensity distribution)
- A specific strength program (novice linear progression, training-max
  waves, conjugate method)
- An injury rehabilitation protocol from a specific school of thought

### Platform Integration Skills
Encode platform-specific behavior — workout formatting, API patterns, naming
conventions. Only needed when the platform's interface has quirks that require
specific instructions (e.g., Intervals.icu swim workout text format).

## Layout

Each skill lives in its own directory as `{slug}/SKILL.md` — Claude Code's
native skill format. Example: `endurance-polarized-80-20/SKILL.md`.
Supporting files go in `{slug}/references/`, for example a `sources.md`
with the sources of the framework, or a template the coach follows. `SKILL.md` names each one by its path. Installing a
skill copies the whole directory, `references/` included.

## Frontmatter Schema

Every `SKILL.md` uses this frontmatter:

```yaml
---
name: Human-readable skill name
description: The framework in a few words, then when the coach reads the skill
type: training-philosophy | platform-integration
domains: [list, of, relevant, sports/topics]
platforms: [list, of, platforms]        # platform-integration only
suggest-when:                           # hints for /coach:skill-builder
  - trains endurance sports
  - uses intervals.icu for swimming
---
```

`name` and `description` are Claude Code's required native fields. They
are in the coach's context in every session; the body loads only when the
coach reads the skill. So the `description` names the moments in a session
that need the skill, for example "Read it before you plan or review
running, set paces, or raise mileage". It does not summarize the content.

`type`, `domains`, `platforms`, and `suggest-when` are extension fields.
`/coach:skill-builder` matches them against the user's profile to suggest
skills. Claude ignores them at runtime.

## For Coaches

You can write skills that encode your personal coaching philosophy and
distribute them to the people you coach. A skill is a directory containing
`SKILL.md` (and any supporting files) — they drop the whole directory
into their workspace's `.claude/skills/`.

This enables team coaching: one philosophy, consistent across the whole team,
while each user can still customize their copy.

## For Users

Skills are optional. The coach works well without one.

`/coach:skill-builder` is the guided path — it browses this library, installs a
skill into your workspace, customizes it with you, builds a new one from
scratch, or edits one you already have. Everything below also works by hand:
- **Use a library skill as-is** — copy `{slug}/` into your workspace's `.claude/skills/`
- **Customize a library skill** — copy it, then edit `SKILL.md` to match your preferences
- **Write your own** — create a new `.claude/skills/{slug}/SKILL.md` following the frontmatter schema
- **Use a coach's skill** — drop the coach's `{slug}/` directory into `.claude/skills/`
- **Remove a skill** — delete its directory from `.claude/skills/`

Claude Code auto-discovers every skill in `.claude/skills/` via its
frontmatter. No registration table to maintain.
