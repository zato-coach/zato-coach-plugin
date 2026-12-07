# Plugin architecture

This document is for people who develop the plugin. It explains how the
plugin loads a workspace into a session, how it guards what the coach
writes, and how the workspace documents fit together. For the user view, read
the [user guide](user-guide.md).

The rules that the coaching agent follows have their own homes: the
`workspace-management` skill and its references, the other skills, and
`agent-instructions.md`. `AGENTS.md` lists which file owns which rule. The
enforced key sets, enums and budgets are constants in
`scripts/coach_cli.py`. This document gives the overview and points to those
files. When this document and the code disagree, the code is correct.
How to write the prose in those files: [design-rules.md](design-rules.md).

## Plugin and workspace

The system has two parts:

- **The plugin** (this repository) is the coaching logic: skills, subagent
  personas, hooks, the query CLI, templates and migrations. It is the same
  for every user and is read-only at runtime.
- **The workspace** (one folder per user) holds the user's data: context,
  coaching sessions, dossiers, records, pins, studies, dashboards, tools and
  workspace skills, plus `inbox/` for what the user drops in. The coach
  reads and writes it. `/coach:onboard` scaffolds it from
  `templates/workspace/`.

```
plugin root
├── agent-instructions.md        coach persona and non-negotiables
├── skills/{slug}/SKILL.md       plugin skills, each /coach:{slug}
│   └── workspace-management/    the workspace rules, plus references/
├── agents/                      subagent personas: study-engine,
│                                dashboard-builder, tool-builder
├── hooks/
│   ├── hooks.json               SessionStart, PreToolUse, PostToolUse,
│   │                            UserPromptSubmit, Stop
│   ├── lib.sh                   shared hook code, sourced by every hook
│   │                            (not a hook)
│   └── *.sh                     the hooks; six are thin wrappers
│                                around the query CLI
├── scripts/
│   ├── coach_cli.py             workspace query CLI (PEP 723, uv run)
│   └── tests/                   pytest suite and fixtures
├── migrations/                  one guide per workspace-version bump
│                                (format: migrations/README.md)
├── platform-connectors/{slug}/  connector.md per platform
├── templates/
│   ├── workspace/               the workspace scaffold
│   ├── session-template.md      session primary doc
│   ├── frontpage-template.md    dossier, study, dashboard, tool primary doc
│   ├── content-template.md      docs/ content file
│   ├── record-template.md       record sidecar
│   ├── pin-template.md          pin
│   ├── skill-library/{slug}/    curated skills users can install
│   └── .coach-dev-mode          per-hook opt-out for plugin development
├── assets/                      logo and diagrams
└── .claude-plugin/              plugin.json, marketplace.json
```

The workspace layout and its name patterns are in the "Directory Layout"
section of `skills/workspace-management/SKILL.md`. The user guide section
[Your workspace](user-guide.md#your-workspace-knowledge-and-memory-in-one-place)
shows the workspace and its rules for users.
The scaffold in `templates/workspace/` also creates files outside the
document corpus: `.claude/settings.json` (binds the plugin to the folder
and allows the query CLI calls), `.obsidian/` (vault config), `.gitignore`
and `.workspace-version` (the schema version, an integer). The scaffold
also has `.mcp.json`, the MCP connector config. The connector keys live
in `.env`; each server that needs keys loads `.env` when it starts
(`platform-connectors/README.md`, Keys).

The plugin lives at a path that the workspace does not know. Skills write
`${CLAUDE_PLUGIN_ROOT}/...`, which Claude Code replaces when it loads the
file. `agent-instructions.md` uses the same token, and
`load-workspace-context.sh` replaces it when it injects the file. Hooks find
the plugin from their own location (`hooks/lib.sh`).

## Session lifecycle

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/diagrams/session-lifecycle-dark.svg">
  <img src="../assets/diagrams/session-lifecycle-light.svg" alt="Session lifecycle. At session start four SessionStart hooks run in order: check-prerequisites, check-workspace-version, load-workspace-context and load-session-digest. load-workspace-context injects agent-instructions.md and context/*.md, or only the onboarding nudge in a folder that binds the plugin but holds no workspace yet; load-session-digest injects the digest; the other two add nudges. During the session the coach looks up everything else on demand through the query CLI, file reads and MCP connectors. On every Write or Edit, two PreToolUse hooks can block the write and two PostToolUse hooks nudge after it. At the end of every turn, the Stop hook checks every file the turn changed, whatever tool wrote it, and can block the end of the turn.">
</picture>

`hooks/hooks.json` registers ten hooks. Each hook prints one JSON object on
stdout. A hook that adds text to the session uses
`hookSpecificOutput.additionalContext`. A hook whose text must reach the user
also sets `systemMessage` (`check-prerequisites.sh`, and
`enforce-changed-files.sh` when violations remain after its one block). A PreToolUse hook that blocks uses
`permissionDecision: "deny"` with a reason. The Stop hook that blocks uses
`decision: "block"` with a reason.

### Session start

The SessionStart hooks run in this order:

| Hook | Timeout | What it does |
|---|---|---|
| `check-prerequisites.sh` | 5 s | Warns once per session when `python3` is missing or does not run, or `uv` is missing. Shows the user a `systemMessage` that names the tool, what stops working and how to install it, and tells the coach what it does not have. Also fires in a folder that the plugin is bound to before onboarding. Works without `python3`. The other hooks stay silent about both tools. |
| `check-workspace-version.sh` | 5 s | Compares `.workspace-version` with `templates/workspace/.workspace-version`. Lists the pending `migrations/NNN_*.md` guides and flags gaps in the sequence. Warns when the file is missing, empty or not an integer, and when the workspace is ahead of the plugin. |
| `load-workspace-context.sh` | 5 s | Injects `agent-instructions.md`, then the full text of every `context/*.md` file. When the folder binds the plugin in `.claude/settings.json` but has no `context/profile.md`, injects only the instruction to tell the user to type `/coach:onboard`. |
| `load-session-digest.sh` | 30 s | Runs `coach_cli.py digest` and injects the result. Shows the CLI error in the session when the digest fails. |

The digest hook has a longer timeout because the first `uv run` on a machine
installs the CLI's PyYAML dependency.

### Write and Edit guards

Four hooks match the `Write|Edit` tools. The PreToolUse hooks run before the
file changes and can deny the write. Claude gets the reason and tries again.
The PostToolUse hooks run after the write and add a nudge to the session.
They cannot block.

| Hook | Event | Files | What it does |
|---|---|---|---|
| `enforce-context-size.sh` | PreToolUse | top-level `context/*.md` | Projects the `context/` total after the write. Denies the write above the block threshold of the [`context/` budget](#layer-1-the-persona-and-context), unless the write does not make the total larger. |
| `enforce-doc-schema.sh` | PreToolUse | doc files and pins | Projects the frontmatter after the write (`validate --pending`). Denies the blocking violations listed in [Validation](#validation). |
| `check-doc-on-write.sh` | PostToolUse | doc files and pins | Runs `validate --doc` on the written file and nudges with every violation. |
| `check-context-size.sh` | PostToolUse | top-level `context/*.md` | Measures the `context/` total on disk and nudges above the warn threshold of the [`context/` budget](#layer-1-the-persona-and-context). |

"Doc files" are primary docs (a record's sidecar included), `docs/` content
files and pin files under the category folders. Files in `attachments/`, a
record's files and code files are not checked. These hooks guard only the
Write and Edit tools of the coach. The
[end-of-turn check](#end-of-turn-check) covers writes through Bash and
scripts. The digest runs the full `validate` at every session start and
catches hand edits.

### End-of-turn check

Two hooks check every file a turn changed, whatever tool wrote it. They use
file times, not git.

| Hook | Event | What it does |
|---|---|---|
| `record-turn-start.sh` | UserPromptSubmit | Creates or touches the session's stamp file in `${CLAUDE_PLUGIN_DATA}/turn-start/`, outside the workspace. Its mtime is the turn start. Removes stamps older than 7 days. Silent. |
| `enforce-changed-files.sh` | Stop | Finds the `.md` files under `coaching-sessions/`, `dossiers/`, `records/`, `pins/` and `context/` that are newer than the stamp. Without one it exits before it starts the CLI. Otherwise runs `validate --changed-since` and blocks the stop with the violations, so the coach fixes them in the same turn. |

The check applies the end-of-turn rules of [Validation](#validation) to
every changed doc file and pin, so a violation that was in the file before
the turn also blocks. When the turn
changed a top-level `context/*.md` file, the
[`context/` budget](#layer-1-the-persona-and-context) hard limit blocks on
the total, also when the turn did not make it larger.

The coach gets one chance to fix. When the hook already blocked this turn
(a `.blocked` file next to the stamp), it shows the remaining violations to
the user (`systemMessage`) and lets the turn end. Stop does not run when
the user interrupts the turn.

### Rules for every hook

- The workspace is the folder the session started in
  (`CLAUDE_PROJECT_DIR`). Claude Code runs hooks in the Bash tool's current
  folder, so a `cd` into a subfolder does not turn the hooks off.
- A hook does nothing outside a coach workspace, which is a folder with
  `context/profile.md`. There are three exceptions, all for a folder that
  binds the plugin but holds no workspace yet: `load-workspace-context.sh`
  gives the onboarding nudge there, `check-prerequisites.sh` also runs
  there, and `record-turn-start.sh` stamps the turn there, so that the
  end-of-turn check covers the `/coach:onboard` turn. All three test the
  binding with the same grep in `hooks/lib.sh`.
- Every hook sources `hooks/lib.sh`, the code the hooks share.
- Every hook except `check-prerequisites.sh` needs `python3` to read its
  input and write its JSON. Without `python3` they exit silently.
  `check-prerequisites.sh` builds its JSON in bash and warns.
- The CLI-backed hooks need `uv`. Without it they stay silent: the digest
  does not load and the guards let every write through.
- Thresholds and schema live in `coach_cli.py`. The hooks hold none.
- `.coach-dev-mode` in the workspace root turns off single hooks while you
  work on the plugin. A skipped hook always says so: in the session, or to
  the user for the PreToolUse and Stop hooks (`systemMessage`). Copy the file from
  `templates/.coach-dev-mode`.
  [CONTRIBUTING.md](../CONTRIBUTING.md#silencing-hooks-while-you-work-coach-dev-mode)
  has the details.

## Context layers

The user guide section [How the coach remembers](user-guide.md#how-the-coach-remembers)
explains the three layers for users:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/diagrams/context-layers-dark.svg">
  <img src="../assets/diagrams/context-layers-light.svg" alt="Three layers, widening from top to bottom. Always loaded: the coach persona from the plugin, and context/ with profile, personal rules and current focus. Loaded at session start: the digest, read from frontmatter, with the last session summaries, active pin titles, active dossiers, dashboards and tools. Looked up when needed: full session docs, dossier files, pin bodies, studies and platform data. The coach finds documents through frontmatter, wikilinks and the query CLI.">
</picture>

### Layer 1: the persona and `context/`

`load-workspace-context.sh` first injects the plugin's `agent-instructions.md`:
the coach persona, short and generic. It then globs `context/*.md`, which
holds everything specific to the user. There is no file list, so a
new file in `context/` loads in the next session. The scaffold has
`profile.md`, `instructions.md` and `current-focus.md`. Subfolders of
`context/` do not load.

Every byte of `context/` loads in every session, so the folder has a size budget for the
combined size of its top-level `*.md` files:

| Constant | Value | Effect |
|---|---|---|
| `CONTEXT_SIZE_TARGET_BYTES` | 25 KB | target |
| `CONTEXT_SIZE_WARN_MULT` | 1.15 | above 28.75 KB: `validate`, the digest and the PostToolUse hook nudge |
| `CONTEXT_SIZE_BLOCK_MULT` | 1.5 | above 37.5 KB: the PreToolUse hook denies the write; the Stop hook blocks the end of a turn that changed `context/*.md` |

### Layer 2: the session digest

`coach_cli.py digest` builds the digest content from frontmatter. Two
housekeeping flags read more: the full `validate` also reads bodies, and
the inbox flag counts the entries of `inbox/`.
The hook adds a short header. The digest has these sections:

1. **Recent coaching sessions**: the last `DEFAULT_RECENT_N` sessions, each
   with path, date, type, status and summary.
2. **Pinboard**: every pin with `status: active`, grouped by category, with
   title and path. Pin bodies and `parked` pins are not in the digest.
3. **Active dossiers**: dossiers with `status: active` or `draft`, each with
   type, status, `last_updated`, summary and the list of its `docs/` files.
4. **Records**: the number of records, not a list.
5. **Dashboards and tools**: active dashboards and tools with their summary.
   Studies are not in the digest. A study reports its result through a
   dossier or a session.
6. **Housekeeping flags**: the number of items in `inbox/` when it holds
   any, the open onboarding session with a reminder to run
   `/coach:setup-profile`, the pinboard warning above
   `ACTIVE_PINS_WARN_COUNT` active pins, every violation from the full
   `validate`, and the digest size nudge.

The session list is bounded, but the pinboard and the dossier index grow
with the corpus. The digest measures its own size and nudges toward
`/coach:housekeeping`:

| Constant | Value | Effect |
|---|---|---|
| `DEFAULT_RECENT_N` | 10 | sessions in the first section (`--n` overrides it) |
| `ACTIVE_PINS_WARN_COUNT` | 30 | above this count of active pins: housekeeping warning |
| `DIGEST_SIZE_TARGET_BYTES` | 15 KB | target |
| `DIGEST_SIZE_WARN_MULT` | 1.25 | above 18.75 KB: "consider /coach:housekeeping" |
| `DIGEST_SIZE_BLOCK_MULT` | 1.75 | above 26.25 KB: "run /coach:housekeeping" |

The digest budget only nudges. No single write makes the digest too large,
so there is no write to block.

### Layer 3: on demand

Everything else stays on disk until the conversation needs it. The coach
uses the query CLI, reads files directly, or gets platform data through the
MCP connectors.

## The query CLI

`scripts/coach_cli.py` is a self-contained Python script with PEP 723 inline
metadata (PyYAML). `uv run` runs it without an install step. It is the only
code that parses workspace frontmatter. Hooks and skills call it; nothing
else parses YAML with grep or sed.

```bash
uv run scripts/coach_cli.py --workspace PATH <command>
```

`--help` and `<command> --help` are the authoritative command reference.

| Command | Returns or does |
|---|---|
| `recent-sessions [--n N]` | the last N sessions: path, date, type, status, summary |
| `pins [--category C] [--status S]` | pins with their bodies (active by default) |
| `create-pin CATEGORY SLUG --title T --up "[[doc]]" [--body B] [--on DATE] [--related L] [--tag T]` | writes one pin with the correct name and frontmatter; refuses invalid input and a taken stem |
| `active-dossiers` | dossiers with `status: active` or `draft` |
| `records` | every record, newest first: path, date, source, summary |
| `by-tag TAG` | docs, content files and pins with the tag |
| `by-type TYPE` | docs with the type, in all categories |
| `tags` | all tags with usage counts |
| `show PATH` | one doc: the frontmatter row, the frontmatter of each content file, the attachment names (for a record, the names of its files), and the pins that link the doc; for a pin file, its frontmatter and body |
| `validate [--doc PATH \| --pending \| --changed-since FILE]` | violations: exit 1 if any, 2 when `--pending` or `--changed-since` blocks ([Validation](#validation) has the four uses) |
| `archive PATH [--on DATE]` | archives a dossier: sets `status:` and `archived:`, then moves the folder to `dossiers/archive/{YEAR}/` |
| `digest [--n N]` | the session digest; used by `load-session-digest.sh` |
| `check-context-size [--pending]` | `context/` budget level: exit 0 within budget, 1 warn, 2 block; used by the context-size hooks |

The named constants at the top of the file hold every default: the recency
window, the size budgets, the summary and pin limits, the pin warning
count. Tests and fixtures are in `scripts/tests/`.
[CONTRIBUTING.md](../CONTRIBUTING.md#development-setup) has the test command.

## Document model

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/diagrams/document-model-dark.svg">
  <img src="../assets/diagrams/document-model-light.svg" alt="Document model. A dossier folder holds only the primary doc named after the folder, which carries the frontmatter row; an optional docs/ folder with content files, each with a summary and an up: link to the primary doc; and an optional attachments/ folder for charts and data pulls made with the doc, which is not indexed. A record is one sidecar file with the original next to it under the same name. A session primary doc links to the dossier and to the record with related:. A learning pin is one flat file under pins/learnings/ whose up: link names the session that created it.">
</picture>

### Doc folders and the identity rule

The doc-folder categories are `coaching-sessions/`, `dossiers/`,
`studies/`, `dashboards/` and `toolbox/`. Each document there is a folder.
Its **primary doc** has the name of the folder: `{folder-name}.md`. The
primary doc carries the frontmatter, which is the document's row in the
index. `records/` and `pins/` hold flat files: a record or a pin is one
file, and the file stem is its name.

- **Names do not change after creation.** Wikilinks resolve by name. Archiving
  a dossier moves the folder but keeps the name.
- **Primary-doc names are unique.** Folder names, record stems and pin stems
  share one namespace. `validate` flags a duplicate and `create-pin` refuses
  one.
- **A session or dossier folder holds only the primary doc, `docs/` and
  `attachments/`.** Both subfolders are optional. `docs/` holds all content
  `.md` files. `attachments/` holds material that the coach produced with
  the doc (a chart, pulled platform data) and is not indexed. `validate`
  flags any other entry in the folder root.
- **The folder is the list.** No primary doc stores a list of its files. Each
  content file describes itself through its own frontmatter. `show` and the
  digest list the files.

The two substrates differ in their lifecycle:

- **`coaching-sessions/`** holds dated events. The body of the primary doc
  is the deliverable: a review, a plan, a consultation. The body is
  write-once (`references/coaching-sessions.md`).
- **`dossiers/`** holds the topics the coach curates. They evolve over many
  sessions. The primary doc is a **frontpage** with a fixed body (a
  Dataview table of `docs/`). The content is in `docs/`.

**`records/`** holds the inputs: everything the user or a third party
provides, such as a doctor's letter, a lab result or a note the user wrote.
A record is the **sidecar** `records/{YYYY}/{YYMMDD}-{slug}.md` with the
transcription; the original sits next to it under the same name
(`references/records.md`).

Studies, dashboards and tools are code projects. Only their primary doc uses
the frontmatter dialect. Its body is the project documentation.

Full rules: `skills/workspace-management/references/linking.md`,
`coaching-sessions.md`, `dossiers.md`, `records.md` and `projects.md` in the
same folder.

### Frontmatter dialect

Every indexed file starts with a YAML frontmatter block. The dialect is
closed: each surface allows a fixed set of keys. A new key is a plugin
change.

| Surface | Required | Optional |
|---|---|---|
| session primary doc | `date`, `type`, `status`, `summary` | `tags`, `related`, `supersedes` |
| dossier frontpage | `type`, `status`, `summary`, `last_updated` | `period`, `date`, `tags`, `related`, `supersedes`, `archived` |
| study, dashboard or tool primary doc | `type`, `status`, `summary`, `last_updated` | `date`, `tags`, `related`, `supersedes` |
| content file | `summary`, `up` | `date`, `status`, `tags`, `related` |
| record sidecar | `date`, `source`, `summary` | `tags`, `related` |
| pin | `title`, `date`, `category`, `status`, `up` | `related`, `tags` |

The table in `skills/workspace-management/SKILL.md` is the one the coach
reads. Sync tests keep both tables and the status enums below equal to the
constants in `coach_cli.py`.

- **`status`** is a fixed enum because hooks and queries branch on it.
  It is `draft | active | concluded | superseded` on docs and
  `active | parked | promoted | superseded | resolved | retired` on pins.
- **`type` and `tags`** are free-form. The session commands write `review`,
  `planning` and `housekeeping`; other sessions use labels such as
  `consultation` or `note`. `validate` flags near-duplicate spellings and
  `/coach:housekeeping` merges them.

#### Budgets

`validate` nudges when a text is over its limit. The end-of-turn check
blocks on two of them ([Validation](#validation)). The CLI never cuts text.

| Constant | Value | Limit |
|---|---|---|
| `SUMMARY_MAX_CHARS` | 300 | `summary` on every surface, in characters |
| `PIN_TITLE_MAX_CHARS` | 100 | pin `title` |
| `PIN_BODY_NUDGE_CHARS` | 600 | pin body: nudge. `create-pin` refuses a new body above it |
| `PIN_BODY_STRONG_CHARS` | 1000 | pin body: stronger nudge |

### Parent doc: `up:`

`up:` names the primary doc a file belongs under (`references/linking.md`).
A content file's `up:` follows from its folder, so `validate` checks the
exact value.

### Wikilinks

`related:`, `supersedes:` and `up:` hold quoted wikilinks. A link resolves by
basename. Folder name, primary-doc name and link target are the same string,
so a bare `[[name]]` survives a move such as archiving. Wikilinks in
document bodies are free enrichment: Obsidian renders them; the CLI does not
index them.

`related:` has one direction, and `validate` checks every link in a
record's sidecar (`references/linking.md`, Link Direction).

Content-file basenames are not unique by construction, so each one carries
its owner's temporal fragment: the dossier's `period`
(`run-2026-autumn.md`) or the session date as `YYMMDD`
(`gym-deep-dive-260819.md`).

The quoting rule is in the "The Frontmatter Dialect" section of
`skills/workspace-management/SKILL.md`. The link checks and the rules for
prose links are in `references/linking.md`.

### Validation

`validate` checks structure: frontmatter, links and folder shape. It runs in
four places:

| Where | Command | Effect |
|---|---|---|
| PreToolUse, `enforce-doc-schema.sh` | `validate --pending` | blocks the write |
| PostToolUse, `check-doc-on-write.sh` | `validate --doc PATH` | nudges in the writing session |
| Stop, `enforce-changed-files.sh` | `validate --changed-since FILE` | blocks the end of the turn |
| SessionStart digest | `validate` (full corpus) | lists every violation under Housekeeping flags |

**Blocking violations** (the write is denied). An unknown key or a status
outside the enum blocks a full-file Write, and blocks an Edit only when the
Edit adds it. A violation that was on disk before the Edit stays a nudge.
These checks block only a full-file Write:

- a missing required key, and a content file's `up:` that does not name
  its doc folder;
- a malformed date;
- frontmatter that does not parse.

The creation of a `docs/` file whose name does not carry its owner's
temporal fragment also blocks.

The end-of-turn check treats every changed doc file and pin as a full-file
Write. It also blocks on the `summary` and pin `title` budgets, which are
nudges at write time, so the coach can draft first and shorten before the
turn ends. It leaves out the `docs/` basename rule, because a file time
cannot tell a new file from a changed one.

**Nudges** (the write goes through): everything else `validate` reports is
a nudge. The "The Frontmatter Dialect" section of
`skills/workspace-management/SKILL.md` has the block and nudge rules.

### Dossier lifecycle

A dossier is in `dossiers/active/` while current sessions use it, and in
`dossiers/archive/{YEAR}/` after it closes. `coach_cli.py archive` does
both steps in one operation: it sets `status: concluded` (unless the dossier
is already `superseded`), stamps `archived: YYYY-MM-DD`, and moves the folder
to the archive year of that date. `validate` flags a live status in
`archive/`, a closed status in `active/`, a stamp without the move, a move
without the stamp, and an archive year that does not match `archived:`.

Archived dossiers stay in the corpus: wikilinks resolve, and `show`, `by-tag`
and `by-type` find them. `active-dossiers` and the digest skip them.

## Pins

A pin is one flat file under `pins/{category}/{YYYY}/{YYMMDD}-{slug}.md`. It
holds something that must outlive the session that found it. Lifecycle state
lives on the pin, so a concluded session never has to change. Mint pins with
`create-pin`. Full rules: `skills/workspace-management/references/pins.md`.

**Categories.** The folder is the category, and the `category:` key repeats
it. The three categories form a 2x2 of question type (fact or rule) by state
(unresolved or resolved):

|  | unresolved | resolved |
|---|---|---|
| **fact** ("is X true?") | open question | learning |
| **rule** ("what should we do?") | open question | directive |

- **Open questions** are what the coach watches. The digest shows each one
  until it closes, with no time window.
- **Directives** are standing constraints on future coaching. The title is
  the constraint.
- **Learnings** are confirmed facts about the user, kept so that the coach
  can find them. A learning that leads to a directive stays active.

**Statuses.** `active` and `parked` are live; `promoted`, `superseded`,
`resolved` and `retired` are closed. `parked` is for a pin that still holds
but has a distant trigger; it is the one digest filter. Pins close by
status flip, never by age. Each flip adds one log line at the end of the
body, with a wikilink to the session that made the decision. Closing a pin
adds a `related:` link to the resolving session or the successor.

**Admission.** The user approves every pin, and there are no count caps.
The full admission rules are in `references/pins.md`.

## Skills

Three kinds of files shape the coach: plugin skills, subagent personas and
workspace skills.

### Plugin skills

Plugin skills ship in `skills/` and are the same for every user. Each one is
the slash command `/coach:{slug}`.

| Skill | What it covers |
|---|---|
| `workspace-management` | the substrates, the frontmatter dialect, budgets, the placement rule, the query CLI. Topic references in `references/` |
| `code-style` | code rules for `studies/`, `dashboards/` and `toolbox/`. The builder personas preload it |
| `skill-builder` | installs, adapts, writes and edits workspace skills |
| the other skills | the procedure and the rules of one workflow each |

`onboard`, `setup-profile` and `add-connector` set
`disable-model-invocation: true`, so only the user can start them. The coach
can start the other skills itself. The user guide table
[Commands](user-guide.md#commands) describes the commands a user starts.

`agent-instructions.md` is not a skill. `load-workspace-context.sh` injects
it into every session.

### Subagent personas (beta)

The coach hands code-heavy builds to a persona in `agents/`. The coach keeps
the conversation with the user. The persona gets the brief and its preloaded
skills. It never talks to the user. It does the build and reports back. Each persona preloads
`workspace-management` and `code-style`.

| Persona | Builds |
|---|---|
| `study-engine` | one run of a hypothesis-driven study in `studies/` |
| `dashboard-builder` | a dashboard in `dashboards/`, with its data refresh |
| `tool-builder` | a reusable personal tool in `toolbox/` |

The personas work and are in real use. Their interfaces and outputs can
still change.

### Workspace skills

Workspace skills live in the workspace at `.claude/skills/{slug}/SKILL.md`.
Claude Code finds them by their frontmatter; there is no registration step.
They come from two sources:

- **The skill library** in `templates/skill-library/`: training philosophy
  skills (one method each) and platform skills (for example a workout text
  format). Nothing installs without the user's choice. Installing copies
  the folder into the workspace, and the copy belongs to the user.
- **Custom skills**, written by the user, by a human coach for the people
  they coach, or with `/coach:skill-builder`.

`templates/skill-library/README.md` has the frontmatter schema.

## Data flow

1. **Session start.** The hooks inject the coach instructions, `context/` and
   the digest.
2. **Data.** The coach gets training data from the platforms on demand,
   through MCP servers (in the workspace `.mcp.json` or Claude-native
   connectors) or through API scripts. The capability table and the
   cross-platform rules in `context/instructions.md` map each data category
   to a platform.
3. **Inputs.** What the user or a third party provides is filed as a
   record, with `/coach:add`.
4. **Session doc.** A plan, review or consultation writes a coaching-session
   doc. The session reads the dossiers and records it needs and links them
   in `related:`.
5. **Outputs.** Knowledge that will evolve goes to a dossier. A standing
   rule goes to `context/` or to a skill. Something to watch or keep
   becomes a pin with `up:` pointing at the session. Plans go to the
   platforms.
6. **Next session.** The session summary and the new pins appear in the next
   digest.
7. **Git.** The workspace is a git repository. The coach commits after
   every change and pushes when a remote is configured. Git is the history:
   `context/` files change in place and state lives in `status:`. Dossiers
   are the only documents that also move, from `active/` to `archive/`.

### Sessions and dossiers

Session bodies hold the discussion. Dossiers hold the artifacts. The loop
runs both ways:

- **Sessions read dossiers and records.** Before the coach analyses a
  topic, it reads the dossiers and records for it. It finds them through
  the digest's dossier index, `records` and `by-tag`.
- **Sessions write dossiers.** When a conclusion holds knowledge that will
  evolve, it goes into a dossier. The session links the dossier.

A session doc moves `draft` to `active` to `concluded`. A later session that
replaces it sets `supersedes:`, and the old doc flips to `superseded`. The
body is write-once; the rules for corrections and addenda are in
`references/coaching-sessions.md`. `/coach:plan` and `/coach:review` end by
running `/coach:conclude`.

`current-focus.md` holds the high-level focus, the season outline and a
`Plan dossier:` link. The plan itself lives in that dossier. At a block
transition, the new block goes into a plan dossier and the outgoing one is
archived with the CLI `archive` op (`skills/plan/SKILL.md`).
The coach updates `current-focus.md` when a fact in it changes
(`agent-instructions.md`, End of Session).

## Extension points

Platform connectors (`platform-connectors/{slug}/connector.md`) and library
skills (`templates/skill-library/{slug}/SKILL.md`) are drop-in folders. They
need no change to a command or a registry. [CONTRIBUTING.md](../CONTRIBUTING.md)
explains how to add one, and which core changes need an issue first.

Some frameworks install as plugins. `/coach:skill-builder` suggests to
install a framework plugin at project scope. In the zato marketplace, a
framework plugin is an entry in `.claude-plugin/marketplace.json`.
`templates/skill-library/README.md` has the criterion.
