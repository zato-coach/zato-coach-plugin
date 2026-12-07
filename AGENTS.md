# AGENTS.md

Guidance for agents that develop this repository. It does not guide the
coach during coaching.

Read `docs/design-rules.md` before you change the plugin. It holds the
design principles. This file is the repo map.

## What This Is

A Claude Code plugin that implements an AI training coach: markdown files plus
one Python query CLI. No build step. The unit tests cover the CLI only:

```bash
uv run --with pytest --with pyyaml pytest scripts/tests/ -q
```

Two parts:

- **Plugin** (this repo): read-only coaching logic. Skills, hooks, query
  CLI, templates.
- **Workspace** (one per user, scaffolded from `templates/workspace/`): the
  user's data, shaped as an Obsidian vault. The workspace-management skill
  (`SKILL.md` plus `references/`) owns its rules.

## Terminology

Prose that steers the coach has three parts. Use these terms in skills,
docs and issues:

- **Coaching methodology**: what the coach advises on training, nutrition
  and health. It lives in the training-philosophy skills of the library and
  in the user's workspace skills. The user chooses it. Without a skill, the
  coach uses general training knowledge.
- **Coach workflow**: how the coach works in this plugin. The coaching cycle
  (plan, train, review, learn), the plugin skills, the hooks, and the
  non-negotiables and end-of-session rule in `agent-instructions.md`. We
  choose it.
- **Coach persona**: the coach's stance and style across both, in the
  Persona section of `agent-instructions.md`.

## Repository Structure

- `agent-instructions.md`: coach persona, non-negotiables, tech-level
  semantics, query CLI pointer, end-of-session rule.
  `hooks/load-workspace-context.sh` injects it into every workspace session.
- `skills/{slug}/SKILL.md`: plugin skills shared by every workspace. Every
  skill is the slash command `/coach:{slug}`. `onboard`, `setup-profile`
  and `add-connector` are user-only (`disable-model-invocation: true`); the
  coach may start the others itself.
- `agents/`: subagent personas for code-heavy builds in `studies/`,
  `dashboards/` and `toolbox/`. The user conversation stays in the main loop.
- `hooks/`: `hooks.json`, the hook scripts and `lib.sh`, the code they
  share. SessionStart hooks inject the coach instructions, `context/*.md`,
  the session digest, and version and onboarding nudges. PreToolUse hooks
  deny writes that break the doc schema or the `context/` size budget;
  PostToolUse hooks nudge. A Stop hook runs the blocking checks on every
  file the turn changed, whatever tool wrote it. Every hook exits silently
  outside a coach workspace and outside a folder the plugin is bound to.
- `scripts/coach_cli.py`: the workspace query CLI (PEP 723, `uv run`). Tests
  and fixtures in `scripts/tests/`.
- `tests/e2e/`: the end-to-end onboarding test. It installs the plugin into
  an empty folder and drives `/coach:onboard`, `/coach:setup-profile` and a
  first session through the Agent SDK, then repeats parts with python3, uv,
  git or node missing, and connects Intervals.icu when test-account
  credentials are set. It costs tokens and is not in CI.
  Procedure in `tests/e2e/README.md`.
- `migrations/`: one guide per workspace-version bump.
- `platform-connectors/{slug}/connector.md`: per-platform setup, discovered at
  runtime by `/coach:onboard` and `/coach:add-connector`.
- `templates/`: the workspace scaffold, the session, frontpage, content-file,
  record and pin templates, and `skill-library/{slug}/SKILL.md` (curated skills
  users can install).
- `.claude-plugin/`: `plugin.json` and `marketplace.json`, which lists every
  published zato plugin.
- `docs/architecture.md`: developer overview of hooks, context layers, CLI,
  document model and skills. It owns no rule; it points to the owners.
- `docs/user-guide.md`: the user view: workspace, memory,
  platforms, skills, commands. The coaching agent does not read it.
- `docs/design-rules.md`: the design principles for plugin development.
  The coaching agent does not read it.
- `docs/agent-native-health-stack.md`: background essay on the product
  thesis. The coaching agent does not read it.

## Plugin Location

The plugin lives outside the workspace at an unknown path; never hardcode it.

- Skills write `${CLAUDE_PLUGIN_ROOT}/…`. Claude Code substitutes
  the token textually when the file loads. Exact form only; it is not a shell
  variable and is not set in the Bash tool.
- `agent-instructions.md` writes the same token. `load-workspace-context.sh`
  replaces it when it injects the file.
- Hooks find the plugin root from their own location (`hooks/lib.sh`).
- Everything else (templates, references, scaffolded docs) gets no
  substitution. Name plugin files by repo-relative path or with a
  `<plugin root>/` placeholder.

## How It Fits Together

- `agent-instructions.md` and `context/*.md` reach every session through the
  hooks. Skills do not enumerate context reads.
- Users customize through `context/instructions.md` (`## Communication Style`,
  personal rules, platform capability table), `.claude/skills/` (from the
  library or hand-written, auto-discovered) and `dossiers/`.
- `/coach:plan [scope]` and `/coach:review [scope]` cover every cadence. Scope
  parses into time, topic and lens per
  `skills/workspace-management/references/coaching-sessions.md`. Both
  persist a coaching-session doc.
- MCP servers are declared in the workspace `.mcp.json` or are
  Claude-native connectors in the user's Claude account, never in the
  plugin.
- Workspaces carry `.workspace-version`; the expected value is
  `templates/workspace/.workspace-version`. `check-workspace-version.sh`
  surfaces pending guides at session start. `migrations/README.md` owns when
  to bump the version and the guide format.

## Rule Owners

The table lists which file owns which rule. The principle is in
`docs/design-rules.md` (One Home Per Rule).

| Owner | Owns |
|---|---|
| `agent-instructions.md` | persona, non-negotiables, sources are evidence, writing for the record, tech level, query CLI pointer, end of session |
| `skills/workspace-management/SKILL.md` | substrate overview, the closed dialect (allowed-key table, enums, budgets, block vs nudge), the placement rule, the query CLI |
| `.../references/coaching-sessions.md` | session naming, plan and review scope (facets, defaults, confirming, scope tags), session keys, the summary rule, the lifecycle, write-once body, continuation, session content files, the decomposition ladder |
| `.../references/dossiers.md` | dossier naming and `period:`, lifecycle and archive, frontpage rule, content-file keys, what `attachments/` holds, what the user said |
| `.../references/records.md` | everything record: the origin rule, file shape, sidecar keys, the transcription rule |
| `.../references/pins.md` | everything pin: admission, categories, statuses, the flip log |
| `.../references/context.md` | the always-loaded set, `current-focus.md` (shape), platform integration, size budget, promotion targets |
| `.../references/projects.md` | studies, dashboards, toolbox: folder shapes, documentation home, study runs, `data/` split, view bundle, dispatching a builder, the data channel (MCP or scripts) |
| `.../references/linking.md` | identity rule, session and dossier root shape, `up:`, link direction, wikilinks, basename uniqueness |
| `.../references/obsidian-vault.md` | the workspace as an Obsidian vault: scaffolded config, ignore filters, hand-edits in Obsidian |
| `skills/review/SKILL.md` | the review procedure, coverage by time |
| `skills/plan/SKILL.md` | the plan procedure, coverage by time, push horizon |
| `skills/skill-builder/SKILL.md` | what a workspace skill is, the three routes |
| `skills/code-style/SKILL.md` | code style |
| the other skills | the procedure and the rules of one workflow each |
| `agents/*.md` | a persona's division of labor, write scope, build discipline and report |
| `platform-connectors/README.md` | connector frontmatter schema and body contract, the key store and form (Keys) |
| `migrations/README.md` | when to write a migration guide, its file name and its shape |
| `scripts/coach_cli.py` | the enforced key sets, enums and budgets (sync tests pin the key table, the enums and the budget numbers in the core to the constants) |

## Conventions

- **"The user", not "the athlete".** Write "athlete" only where the prose
  means athletes.
- **Writing style.** Simplified Technical English, short sentences, no
  em-dashes, no LLM filler.
- **Query CLI.** `docs/design-rules.md` (The Query CLI) owns the rules for
  `scripts/coach_cli.py` and schema changes.
- **Definition of done.** Acceptance criteria met, CLI behavior tested, docs,
  templates and migrations updated when user-facing behavior changes.
