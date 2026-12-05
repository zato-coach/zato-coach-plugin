---
name: workspace-management
description: Rules for the workspace memory model. The coaching-sessions and dossiers substrates, the records/ substrate for what the user or a third party provides, the pins/ substrate for lifecycle items (open questions, directives, learnings), the always-loaded context/ core, the closed frontmatter dialect, the code-bearing project folders (studies, dashboards, toolbox), folder decomposition, linking, and the query CLI. MUST be read before writing, editing or navigating any workspace doc, folder or memory.
---

# Workspace Management

All user data lives in the workspace directory (the current working
directory). The plugin is read-only coaching logic; the workspace is the
read/write data layer. **The workspace is the coach's only memory.** Never
persist anything to Claude's auto-memory (`~/.claude/projects/.../memory/`).

This core is sufficient for routine writes. One reference per category owns
the full rules, all in
`${CLAUDE_PLUGIN_ROOT}/skills/workspace-management/references/`:
`coaching-sessions.md`, `dossiers.md`, `records.md`, `pins.md`,
`context.md`, `projects.md`, `linking.md`, plus `obsidian-vault.md` for the
vault interop.
Read one when the work goes beyond the core or a write-guard hook points you
at it.

## Substrates

- **`coaching-sessions/`**: write-once dated events, the coach's debrief of one
  engagement (a review, a plan, a consultation, a note).
- **`dossiers/`**: topics the coach curates, evolving and multi-file by
  design (race strategies, medical threads, technique state, working
  models).
- **`records/`**: the inputs, written once: everything the user or a third
  party provides (a doctor's letter, a lab result, a note the user wrote, a
  data export).
- **`pins/`**: lifecycle items, one flat file each (open questions,
  directives, learnings).
- **`context/`**: the always-loaded working set, injected into every session.
- **`studies/`, `dashboards/`, `toolbox/`**: code-bearing projects. They speak
  the same dialect through their folder-named primary doc, so the CLI sees one
  corpus across all doc categories.

There are no narrative log files and no content graveyard. State lives in
each doc's `status:`; git is the archive; all upkeep is per-item status flips
surfaced by the digest. Dossiers alone pair the status flip with a location
(`active/` vs `archive/{YEAR}/`).

## Docs State the Present

When a decision changes or the user corrects something, rewrite the affected
text as if the doc were written fresh today: "We do A" becomes "We do B".
Keep a reason only when the current state cannot be understood or trusted
without it. Never narrate the edit ("previously", "update:", "no longer",
"changed on"); git keeps every prior state, and a change worth recording as an
event is a coaching session or a `supersedes:` chain. This binds your own
framing prose too: re-scan for edit-narration vocabulary before you commit an
edit. Two exceptions: a dated `## Addendum` on a concluded session
(`references/coaching-sessions.md`), and a file that reproduces a document the
workspace did not author (`references/records.md`, Transcription).

## Directory Layout

```
context/*.md                                      # always-loaded, size-guarded
coaching-sessions/{YEAR}/{YYMMDD}-{type}-{slug}/  # write-once dated events
dossiers/active/{name}/                           # hot set; temporal prefix when definable
dossiers/archive/{YEAR}/{name}/                   # closed threads, filed by the year they closed
records/{YYYY}/{YYMMDD}-{slug}.md                 # inputs from the user or a third party, one sidecar each
pins/{category}/{YYYY}/{YYMMDD}-{slug}.md         # lifecycle items, one flat file each
studies/{YYMM}_{topic}/                           # code + report projects, timestamped runs/
dashboards/{slug}/                                # code + view apps
toolbox/{tool_name}/                              # reusable personal tools
inbox/                                            # dropped in by the user; /coach:add files each item
.claude/skills/                                   # user procedures, incl. operational formats
.mcp.json                                         # MCP connector config (workspace-owned)
```

**One identity rule:** every indexed doc folder's primary doc is
`{folder-name}.md`, names are immutable after birth, and primary-doc basenames
are unique by construction; `[[folder-name]]` resolves to it in the CLI and in
Obsidian alike. A session or dossier root holds exactly the primary doc,
`docs/` (all content `.md`) and `attachments/` (material produced with
the doc). Root shape and links: `references/linking.md`; Obsidian interop:
`references/obsidian-vault.md`.

## The Frontmatter Dialect

Every indexed file carries inline YAML frontmatter at the top; the surface
selects the key set. Templates:
`${CLAUDE_PLUGIN_ROOT}/templates/session-template.md`,
`${CLAUDE_PLUGIN_ROOT}/templates/frontpage-template.md`,
`${CLAUDE_PLUGIN_ROOT}/templates/content-template.md` (for `docs/` files),
`${CLAUDE_PLUGIN_ROOT}/templates/record-template.md`,
`${CLAUDE_PLUGIN_ROOT}/templates/pin-template.md`. **The dialect is closed**:
each surface allows a fixed set of keys, nothing else. A new key is a plugin
change, never an ad-hoc addition in one workspace.

| Surface | Required | Optional |
|---|---|---|
| session primary doc | `date`, `type`, `status`, `summary` | `tags`, `related`, `supersedes` |
| dossier frontpage | `type`, `status`, `summary`, `last_updated` | `period`, `date`, `tags`, `related`, `supersedes`, `archived` |
| study, dashboard or tool primary doc | `type`, `status`, `summary`, `last_updated` | `date`, `tags`, `related`, `supersedes` |
| content file | `summary`, `up` | `date`, `status`, `tags`, `related` |
| record sidecar | `date`, `source`, `summary` | `tags`, `related` |
| pin | `title`, `date`, `category`, `status`, `up` | `related`, `tags` |

- `status` is a fixed enum: `draft | active | concluded | superseded` on docs,
  `active | parked | promoted | superseded | resolved | retired` on pins.
  `type` and `tags` are free-form; `validate` flags near-duplicate spellings
  and `/coach:housekeeping` merges them. Check tags against `coach_cli.py tags`
  before minting a new one.
- `related:`, `supersedes:` and `up:` hold quoted wikilinks:
  `"[[name]]"` (a bare `[[...]]` scalar is a nested list in YAML).
  Wikilinks in prose are free enrichment; the CLI indexes frontmatter only.
- **Frontmatter is an index, not the document.** Fill it completely, keep
  it telegraphic; the body holds the detail. Budgets enforced by `validate`:
  `summary` at most 300 chars on every surface; pin `title` at most 100; a pin
  body is nudged past 600 chars and strongly past 1000, never cut.
- Two write-time guards. **Block** (PreToolUse, `validate --pending`): an
  unknown key or an out-of-enum status; on a full-file Write also a missing
  required key, a content file's `up:` that does not name its doc folder,
  or a malformed date; on an incremental Edit only a violation the edit
  introduces; and the creation of a `docs/` file whose basename lacks its
  owner's temporal fragment. **Nudge** (PostToolUse, `validate --doc`):
  budgets, dangling links, a required key an Edit removes or breaks, a
  fragment-less `docs/` basename already on disk.
  Fix a nudge immediately, while the session still has the context to shorten
  well.
- One end-of-turn check. **Block** (Stop, `validate --changed-since`): every
  doc and pin the turn changed, whatever tool wrote it (Bash and scripts
  too), gets the full-file Write block and the `summary` and pin `title`
  budgets, also for a violation the file had before. Draft freely, but
  shorten before the turn ends. A turn that changed `context/*.md` also
  blocks while the folder is over its hard limit (`references/context.md`).
  You get one chance to fix before the turn ends.

## The Placement Rule

**Origin first.** Everything the user or a third party provides is a
**record**, whatever it holds. What the user says in the chat stays in the
session that records the conversation. Full rule: `references/records.md`
(The Origin Rule).

What the coach writes is placed on two axes: knowledge vs procedure,
topic-triggered vs always-on.

- **Knowledge** (facts about the user or the world) goes to a **dossier**,
  a topic the coach curates (technique state, a working model, protocols as
  information). It is read when topic-relevant and links the records it
  uses.
- **Procedure, topic-triggered** (how the coach acts in a situation: workout
  formats, platform conventions, methodology) goes to a **skill**
  (`.claude/skills/{slug}/SKILL.md`, via `/coach:skill-builder`), but only
  when the rule holds indefinitely. A time-bounded rule (a workout framework
  for the current block) stays in its dossier or, if terse and standing for
  now, in `context/instructions.md`. Promoting a dossier's procedure into a
  skill takes the user's explicit confirmation: ask how to treat it
  (follow exactly, inspiration, historical).
- **Standing rule that must shape every session**, in a few terse lines, goes
  to **context** (`instructions.md` or the profile). Promoted directives land
  here. A rule that outgrows a few lines becomes a skill.

**Output placement:** a generated document never lands in the workspace
root. Dated debrief: `coaching-sessions/`. Evolving artifact: `dossiers/`.
Hypothesis-driven analysis: `studies/` (`study-engine` persona). Living
visualization: `dashboards/` (`dashboard-builder` persona). Reusable
personal tool: `toolbox/`. Ad-hoc one-off output: the producing session's
`attachments/`, or a dossier if it will evolve. Not every conversation
produces output worth storing. Session bodies hold discussion, not
artifacts.

## The Query CLI

The plugin ships `scripts/coach_cli.py` (run via
`uv run "${CLAUDE_PLUGIN_ROOT}/scripts/coach_cli.py" --workspace . <cmd>`).
Use it instead of globbing or grepping doc folders. `--help` is the
authoritative command reference. The SessionStart digest already injects
`recent-sessions`, the pinboard (every active pin, title + filename),
`active-dossiers`, the record count, the dashboards/tools index and
housekeeping flags; treat that as read and reach for the CLI for deeper
queries (`pins`, `records`, `by-tag`, `by-type`, `tags`, `show`, `validate`)
and the atomic ops (`create-pin`, `archive`).

## Categories: Essentials

**Coaching sessions.** `{YYMMDD}-{type}-{slug}`; `type` is structural
(`review`, `planning`, `housekeeping`, `consultation`, `note`), aboutness is a
tag. The body is the deliverable and is write-once after conclusion. The
`summary` is self-contained and names the concrete window. The atomic unit is
one standalone deliverable, not one conversation; place sub-analyses on the
decomposition ladder. Full rules: `references/coaching-sessions.md`.

**Dossiers.** `dossiers/active/` is the permanently small hot set; closed
threads sit in `archive/{YEAR}/`. A name leads with a temporal component when
one is reasonably definable, declared in `period:`; an endless dossier has
no `period:` and is named for what it is. Archive when a dossier is no longer
operationally relevant, with the CLI `archive` op. The frontpage body is
fixed; content lives in `docs/`. Full rules: `references/dossiers.md`.

**Records.** One sidecar per input, `{YYMMDD}-{slug}.md` under the year
of `date:`, the day the material is of. It holds the frontmatter and the
transcription. The record's files carry its name: one file
`{YYMMDD}-{slug}.{ext}` next to the sidecar, several in the file folder
`{YYMMDD}-{slug}/`. The transcription keeps what matters for coaching and
leaves out administration. Full rules: `references/records.md`.

**Pins.** One flat file per open question, directive or learning; the
category is a 2x2 of fact/rule by unresolved/resolved. Per-item user approval
for every pin, no pins is the normal outcome of a session, pins are not a task
manager, titles state the fact or constraint. Pins decay by status flip,
never by age. Mint via `create-pin`. Full rules: `references/pins.md`.

**Context.** `context/*.md` is globbed into every session: `profile.md`,
`instructions.md`, `current-focus.md`. `current-focus.md` stays high level
and links the plan dossier. Every byte is paid for in every session; keep
what you write short and move detail into a dossier. Full rules:
`references/context.md`.

**Projects.** Studies, dashboards and tools carry their documentation in the
primary doc's body, never a `README.md`; `data/raw/` is ignored, the rest of
`data/` is tracked. A study keeps each run in `runs/run_{YYMMDD-HHMMSS}/`
(scripts, data, output, run doc); its primary doc holds the standing
conclusion. A builder persona gets the brief as its only context.
Full rules: `references/projects.md`.

**Linking.** In `related:`, the doc that does the work links to what it
used and what it produced; nothing links back. A record links only to
records of its date or earlier, anywhere in its sidecar. Reference docs and
pins by wikilink on every prose surface, never by literal path. Every
content file carries its owner's temporal fragment in its basename (the
dossier's `period:`, the session's date as `YYMMDD`). Full rules:
`references/linking.md`.
