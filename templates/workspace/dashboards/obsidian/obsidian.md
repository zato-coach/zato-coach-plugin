---
type: dataview
status: active
summary: |
  Scaffolded Dataview views over the coaching corpus — live, read-only
  mirror of the query CLI, rendered in Obsidian.
last_updated: YYYY-MM-DD
---

# Obsidian Dashboards

Human-facing, read-only views over the coaching corpus, rendered live by the
**Dataview** community plugin. Open [[0_Home]] to browse. They mirror the
query CLI (`coach_cli.py`) so you can browse your own data in the Obsidian
GUI — the CLI + the coach remain the layer that *writes* and *validates* the
corpus. The view files here are plain markdown project material — no
frontmatter, maintained like any human-facing view.

The workspace is a native Obsidian vault: every doc folder's primary doc is
`{folder-name}.md` with inline frontmatter, so every graph node carries its
descriptive slug, `related:`/`supersedes:` wikilinks render as real graph
edges and backlinks, and dossiers/studies/dashboards are first-class Dataview
rows just like sessions.

## One-time setup

These notes are inert markdown until Dataview is installed:

1. Obsidian → **Settings → Community plugins** → turn off Restricted mode
2. **Browse**, search **Dataview**, **Install**, then **Enable**
3. Open **Settings → Community plugins → Dataview** and turn on **Enable
   JavaScript Queries** — off by default, and required by any dashboard that
   ships an Obsidian-native view (`dashboards/{slug}/views/`). The views in
   this folder work without it.
4. Reopen any note here — the ```dataview``` blocks render as live tables.

(`.obsidian/community-plugins.json` already lists `dataview`, so it
auto-enables once the plugin files are present.)

Two more community plugins, same **Browse** dialog:

- **Claudian** (recommended) runs the Claude Code chat inside Obsidian, so
  you coach next to your notes. The coach plugin itself is already bound to
  this workspace by the terminal install, so Claudian finds it. Claudian
  does not run `source .env`: open Claudian → **Settings → General →
  Environment → Shared Environment** and paste the variables from `.env`,
  one `NAME=value` line each (drop the `export`). Without this the platform
  connectors have no credentials in a Claudian session.
- **Hidden Folder Access** (fully optional) shows dot-folders such as
  `.claude/` in the file explorer.

## Bare links stay unambiguous

Primary docs are folder-named and unique corpus-wide, so `[[folder-name]]`
always resolves on its own. Content files in a period-declaring dossier
carry the period fragment in their basename (`gym-2026-summer.md`), and a
coaching session's `docs/` files carry the session's date
(`gym-deep-dive-260819.md`), so the recurring collision case — the next
block, season, or same-typed session reusing the same generic topic word —
never produces a second `gym.md`. For the rest (an endless dossier's
docs), `validate` warns on a duplicate content-file basename; the remedy
is a rename to a more specific slug.

## Rendering: strict line breaks

The scaffolded config sets `strictLineBreaks: true`, so the vault renders
Markdown per the spec (like GitHub): a single newline inside a paragraph is a
space, not a line break. This keeps the coach's hard-wrapped prose rendering
as clean paragraphs. The flip side: never rely on bare single newlines for
visual line breaks in your own notes — use a list, or end the line with two
trailing spaces (an explicit break). Label blocks (`Name: …` / `Age: …`)
belong in lists.

## The views

- [[0_Home]] — live mirror of the session digest: recent sessions, the
  pinboard, active dossiers
- [[1_Coaching Log]] — every session, grouped by month
- [[2_Shelf]] — every evolving artifact (dossiers/studies/dashboards/toolbox)
  with lifecycle state; each dossier row lists its `docs/` content files (via
  their `up:` backlinks — the frontpage's own Contents table shows the same
  per-dossier); below them, the records on file, newest first
- [[3_By Tag]] — the whole corpus pivoted by tag
- [[4_Housekeeping]] — aging active pins, parked pins, stuck drafts (mirror
  of the digest's flags; `/coach:housekeeping` is the authoritative pass)
- [[5_Pinboard]] — the pin corpus: active pins by category, the dormant set,
  recently closed

They're plain markdown — copy one and edit the `dataview` block to make your
own view. Two useful idioms: primary docs are folder-named, so
`WHERE file.name = regexreplace(file.folder, ".*/", "")` selects doc rows and
skips content files; and content lives in `docs/` (sessions and dossiers
alike), so `FROM "dossiers"` + `WHERE endswith(file.folder, "/docs")`
selects exactly the dossier content rows (on a
dossier frontpage, `WHERE file.folder = this.file.folder + "/docs"` scopes
that to the one dossier — always via `this.file.folder`, never a hardcoded
path, so the block survives archival's pure move). Avoid
`contains(file.folder, this.file.folder)` — the substring match catches the
frontpage itself and attachment subfolders. Records and pins are the
exceptions to the folder-named idiom: each is a flat file. A record is
`records/{YYYY}/{name}.md`, so `FROM "records"` +
`WHERE regexmatch("records/[0-9]+", file.folder)` selects the records and
skips a Markdown file in a record's file folder. A pin sits under
`pins/{category}/{YYYY}/`, so `FROM "pins"` selects the pins directly
(category via
`regexreplace(file.folder, "pins/([^/]+).*", "$1")`), and every pin's `up:`
is a real graph edge back to its originating doc — a session's backlinks
pane lists the pins it spawned.

## Recommended: vault ignore filters

`.obsidian/app.json` ships `userIgnoreFilters` that keep non-doc noise out of
the graph, quick switcher, and search: `.claude/`, `.local/`,
`attachments/`, and the project material *inside*
studies/toolbox/dashboards folders (`src/`, `scripts/`, `output/`, …, and
each study run's `scripts/`, `data/` and `output/`). The folder-named
primary docs of those projects and a study's run docs stay visible. The
primary docs are frontmatter-indexed graph citizens that `related:` links
target; the run docs are the targets of each study's `## Runs` links. This
dashboard ([[obsidian]] and its view files) stays fully visible.

Obsidian treats `.obsidian/app.json` as user-owned vault config, so plugin
updates never rewrite it. If your workspace predates these filters (or you
customized the file), paste the current `userIgnoreFilters` list from the
plugin's `templates/workspace/.obsidian/app.json` into yours —
Settings → Files and links → Excluded files edits the same list.

One rule when extending the filters yourself: **never add a bare `docs/`
entry.** Session and dossier content lives in each doc folder's `docs/` and
must stay visible —
a generic `docs/` filter would hide every doc folder's content from graph,
switcher, and search while the frontpage Dataview tables kept rendering
(Dataview ignores these filters), leaving the vault looking inconsistent.
The study filter scopes its `docs/` exclusion to `studies/…` for exactly
this reason.

## The rules (two)

Read, navigate, and link freely: body edits and prose wikilinks are welcome
in every body, and a record's body links only to records of its date or
earlier (the CLI's link index is the frontmatter). But:

1. **Don't edit doc frontmatter through Obsidian's Properties panel**: it
   rewrites/reorders YAML, strips the quotes off `"[[...]]"` wikilinks, and
   can mangle `summary: |` blocks — all bypassing the coach's write-time
   schema guards (those only govern the coach's own writes). The scaffolded
   config already sets `propertiesInDocument: source`, so frontmatter shows
   as raw YAML instead of the interactive panel. Let the `/coach:*` commands
   own structured metadata.
2. **Don't rename or move doc files/folders in Obsidian.** A doc's folder
   name IS its identity — the primary doc must stay name-matched to its
   folder, and wikilinks resolve by that name. Ask the coach to rename;
   it updates the folder, the primary doc, and every inbound link together.

If you slip on either, nothing is lost: the session-start `validate` pass
flags the drift in the next digest and the coach repairs it (git keeps every
prior state).
