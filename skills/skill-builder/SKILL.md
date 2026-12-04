---
name: skill-builder
description: Manage workspace skills. Build a new one from scratch, edit an existing one, or install and customize one from the plugin's skill library. Use when the user asks about skills or wants to create, adjust, browse, or install one.
---

# Skill Builder

Manage the workspace's skills (`.claude/skills/{slug}/SKILL.md`).

## Routes

Three routes. Infer the route from the user's request (e.g., "build a
nutrition skill", "the swim format skill keeps getting the send-off wrong",
"browse the library", "install the polarized endurance skill"); ask when
ambiguous. If they gave no specifics: list the workspace's installed skills (scan `.claude/skills/`),
mention the plugin's skill library as a browsable source, and ask what
they'd like to do.

- **Build** — create a new workspace skill from scratch through a discovery
  conversation.
- **Edit** — adjust an existing workspace skill (tighten, broaden, fix a
  wrong assumption).
- **Install** — browse the plugin's skill library
  (`${CLAUDE_PLUGIN_ROOT}/templates/skill-library/`), copy a chosen skill into
  the workspace, optionally adapt it. Also suggest framework plugins from the
  marketplace.

## What a Workspace Skill Is

A skill encodes how the coach acts: a workout format, a platform
convention, a methodology or framework the coach enforces. It holds
indefinitely: adjustable or deletable anytime, never knowingly
time-bounded. Whether material belongs in a skill at all is the placement
rule in `workspace-management`; route by that, and hand off when it points
elsewhere.

A skill's value is **consistency, not information**. The coach already
knows general training knowledge and widely used frameworks; a skill locks
in one specific framework so every session, plan, and review stays
coherent. Opinionated beats encyclopedic: two different skills for the same
domain should give different advice.

Skills are optional. When you offer one, make clear that starting without
one is a good default.

## Route: Build

Walk through a short discovery conversation:

1. **What domain?** Confirm the topic and scope (e.g., "nutrition" is broad —
   race fueling, daily diet, body composition, supplements?).
2. **What framework or philosophy?** Ask if they follow a specific approach,
   method, or practitioner (e.g., Renaissance Periodization for nutrition,
   Wim Hof for cold exposure, a specific physio's protocol). If they don't
   have one, suggest well-regarded options and help them pick.
3. **What are the key principles?** Based on their chosen framework, distill
   the core rules the coach should follow: the defaults, the
   decision heuristics, the common mistakes to avoid.
4. **How does it interact with training?** Understand how this domain connects
   to their existing training (e.g., nutrition timing around sessions,
   mobility work as warm-up vs. standalone).
5. **What does "good" look like?** Ask about their goals and success criteria
   within this domain.

For narrow procedural material (a workout format spec, a platform
convention), most of these questions collapse — don't force the full
discovery on a two-paragraph format rule; capture the procedure and move on.

Once you have enough context, draft the skill file: frontmatter with
`name`/`description`, structured markdown with principles and practical
guidance. Write it to `.claude/skills/{slug}/SKILL.md` — domain skills take a
`domain-{name}` slug; platform-procedure skills take a
`platform-{platform}-{concern}` slug (e.g., `platform-intervals-icu-swim`).

The `description` is in context every session and decides when the body
loads. Name the framework in a few words, then say when the coach should
read the skill ("Read it before you plan or review ..."). Do not summarize
the content. In the body, write
rules as defaults the user can overrule. Keep a precise value (a dose, a
percentage, a zone) only where the framework or the user's own choice
sets it; otherwise write the goal and let the coach pick the value.

Keep the tone coach-like — these are coaching instructions, not encyclopedia
entries. The skill should give future sessions enough context to coach this
domain without re-asking the same questions.

Present the draft, iterate until the user is satisfied.

## Route: Edit

1. **Surface the skill.** Scan `.claude/skills/` and read the target
   `SKILL.md`.
2. **Understand the change.** What's wrong — too tight (blocks valid
   variation), too broad (doesn't constrain enough to be useful), or a wrong
   assumption (the framework changed, the platform changed, the user's
   situation changed)?
3. **Edit the body**, and keep the frontmatter `description` in sync. It
   decides when the coach reads the skill, so a skill whose scope changed
   needs its description to say so.
4. **Show the result** and iterate until the user is satisfied.

## Route: Install

1. **Surface the library.** Scan
   `${CLAUDE_PLUGIN_ROOT}/templates/skill-library/` and read each skill's
   frontmatter. If the user named a skill, match it; otherwise present a
   curated selection filtered by their profile (disciplines, platforms,
   conditions): conversational suggestions, not a dump of every entry.
   Also read `${CLAUDE_PLUGIN_ROOT}/.claude-plugin/marketplace.json` and
   suggest the plugins that fit the profile with
   `/plugin install {name}@zato-marketplace`. The user runs the install,
   picks project scope like the coach, and then runs `/reload-plugins`. If
   you cannot read the file, tell the user to look in `/plugin`. Skip
   anything already installed (skills: match by framework and attribution
   line, not only by slug; plugins: `enabledPlugins` in
   `.claude/settings.json`).
2. **Copy the whole skill directory** `{slug}/` into the workspace's
   `.claude/skills/{slug}/` — a library skill may carry supporting files
   beyond `SKILL.md`.
3. **Offer customization in the same flow**: the copy is theirs to edit, and
   adapting it now (their zones, their platform quirks, their variant of the
   framework) beats installing a generic version and hitting friction later.
   If they decline, done — they can come back with the edit route anytime.
