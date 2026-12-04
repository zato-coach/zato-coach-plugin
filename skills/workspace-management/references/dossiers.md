# Dossiers

Reference of the `workspace-management` skill: the dossier name grammar and
temporal battery, `period:` semantics, the active/archive lifecycle and the
`archive` op, the frontpage rule, content-file key semantics, content vs
attachments, and what the user said. A dossier is a topic the coach curates
and writes; what the user or a third party provides is a record
(`records.md`).

## Folder Shape

```
dossiers/
├── active/                          # flat, permanently small: the hot set
│   ├── {temporal}-{type}-{slug}/    # temporal prefix when definable
│   │   ├── {temporal}-{type}-{slug}.md   # frontpage: frontmatter + fixed body
│   │   ├── docs/                    # all content .md; basenames suffix the fragment
│   │   └── attachments/             # produced material, never indexed
│   └── {type}-{slug}/               # endless: named for what it is
└── archive/
    └── {YEAR}/                      # only year folders under archive/
        └── {name}/                  # closed threads; YEAR = year of `archived:`
```

An active dossier is an open thread across sessions. `dossiers/active/`
holds only what current sessions consult.

## Name Grammar

**A dossier name leads with a temporal component when one is reasonably
definable, as narrow as possible and as broad as necessary**
(`{temporal}-{type}-{slug}`). A dossier with a definable scope is one of a
series (the next block, the next race), and the prefix keeps
every name in the series unique. Recommended battery:

| scope | prefix | example |
|---|---|---|
| day | `{YYMMDD}-` | `260920-race-berlin-marathon` |
| week | `{YYYY}-wk{WW}-` | `2026-wk36-race-week-berlin` |
| month | `{YYYY}-{MM}-` | `2026-06-trainingslager-alpen` |
| quarter / half | `{YYYY}-q{N}-`, `{YYYY}-h{N}-` | `2026-q3-trainingsplan-base` |
| season | `{YYYY}-{season}-` | `2026-autumn-trainingsplan-run-focus` |
| year | `{YYYY}-` | `2026-race-season` |
| internal system | `{YYYY}-{token}-` | `2026-blocka-trainingsplan-base-reha` |
| series iteration | `{YYYY}-v{N}-` | `2026-v2-trainingslager-team` |

**Endless dossiers stay unprefixed**, named for what they are, freshness
carried by `last_updated`: a working model, a standing protocol, a
longitudinal blood panel (`working-model-back-foot`, `supplement-protocol`,
`medical-blutbilder`). Never force a year onto longitudinal material.
Definable-or-not is a judgment at creation; `validate` never
second-guesses it. An archived name stays taken, so the scope decision is
made once, at birth.

The `{type}-` part is a nudge: take it when the slug alone would not say what
kind of thing this is (`medical-blutbilder`, not `blutbilder`); skip it when
the slug already carries the type (`2026-summer-trainingsplan`, never
`2026-summer-plan-trainingsplan`).

A **series iteration** is one run of a recurring format (a camp series, a
clinic series, an annual test cycle) where a day date is unknown or false
precision. The number counts across the series, and the year is the one the
iteration starts in: a 4th iteration starting in 2027 is `2027-v4`. Every
iteration of the series takes this form, also one with a known day.

## `period:`

The temporal component is declared, never parsed: the frontpage's `period:`
key holds the fragment as free text (`period: 260601`, `period: 2026-autumn`,
`period: 2026-blocka`). An endless dossier has no `period:`. The battery
above is vocabulary; the CLI never interprets the value. It checks one
thing: a declared value literally prefixes the folder name. The declared
fragment also drives the `docs/` basename check (`linking.md`). `period:` is
the dossier's anchor. An optional frontpage `date:` is the day the dossier
was opened; it drives no check.

**A period is an anchor, not a validity interval.** It names the slot the
dossier belongs to; nothing bounds what lands inside. A content file may
carry its own `date:` outside the period (a follow-up note after the race
day, a block that spills past its season); the dossier keeps its name.

## Lifecycle: active/ and archive/{YEAR}

**Archive when a dossier is no longer operationally relevant**: its content
is absorbed into the working model or profile, or the thread it tracked has
closed. Not only when superseded; every dossier can close, endless ones
included. Archival is a pure move plus a frontmatter stamp; the name and
every link to it survive (`linking.md`). The CLI's `archive` op does both
atomically: `status` to `concluded` unless already `superseded`,
`archived: YYYY-MM-DD`, move to `archive/{year of that date}`.

```
uv run "<plugin root>/scripts/coach_cli.py" --workspace . \
  archive dossiers/active/{name} [--on YYYY-MM-DD]
```

`--on` is the close date and therefore picks the destination year (archiving
the 2026 block plan in January 2027: `--on 2026-12-31`). Default is today.

At creation the coach decides **born-hot vs born-cold**: a dossier on a
closed thread (last season's plan, written from its records) goes straight
to `archive/{year}/` with `status: concluded` and the `archived:` stamp; a
live protocol starts in `active/` with `status: active`.
`/coach:housekeeping` is the backstop sweep for dossiers that cooled in
place. `validate` keeps location and frontmatter in agreement: a live-status
dossier in `archive/`, a concluded or superseded one in `active/`, an
`archived:` stamp without the move or the move without the stamp, an archive
year that disagrees with `archived:`, and a `period:` that does not prefix
the name are all flagged. `archived` is legal on dossier frontpages only;
every other surface ends by status flip alone.

Archived dossiers stay inside the corpus namespace: wikilinks resolve,
`show`, `by-tag` and `by-type` see them; `active-dossiers` and the digest do
not. Reusing an archived name is caught as a duplicate slug at write time.

## The Frontpage

A dossier's primary doc is a **frontpage**: only its frontmatter row is
authored per dossier. The body is the fixed `# Contents` heading plus the
Dataview block shipped verbatim in `templates/frontpage-template.md` (its first
lines are the `//` fallback comment); `validate` and the write-time doc check
flag a diverging body. The coach never reads or updates the body.

- `last_updated:` is the day the dossier last changed.
- `summary:` says what the dossier is. It carries no file inventory; the
  table and `show` carry the listing.
- Orientation is data, not prose: reading order lives in the `docs/`
  filename sort (the block sorts `file.name ASC`), what each doc carries
  lives in its `summary:`. Numbered prefixes are an optional ordering
  convention; partial use is fine (a single `00-framework.md` that reads
  first). Pick prefixes at creation; a later rename breaks inbound links.

## Content-File Keys

A content file is a `docs/*.md` in a dossier or a session, with its own
frontmatter (`summary`, `up`, optional `date`, `status`, `tags`, `related`).
The rules below hold for both.

- `date:` is the day the file is of: the day a protocol step is performed,
  the day the content was written. Not a revision stamp; fixing a typo does
  not change it.
- `status:` marks a superseded draft as `status: superseded`; a dossier
  frontpage table's Status column surfaces it.
- Links and metadata live at the level where they hold. Doc-level
  `related:` goes on the `docs/` file it concerns and joins the
  dangling-link checks; primary-doc `related:` carries folder-level relations
  only (supersession context, sibling threads). Tags follow the same split;
  `by-tag` indexes both. `supersedes:` is primary-doc-only. A content file's
  `related:` pointing at its own folder is flagged; that edge is `up:`.

## Content vs Attachments

`docs/` is the only indexed content location, in a dossier and in a
session. **`attachments/` holds only material produced alongside the doc:**
a chart the coach rendered for a session, platform data the coach pulled
during a review, a page another agent built for a dossier. Nothing the user
or a third party provides goes into `attachments/`: it is a record, and the
doc links the record (`records.md`, The Origin Rule).

A content file references its attachments inline. Attachments are never
indexed or validated. An attachment `.md` is legal (a raw data pull, a
generated page): it exists without being indexed. If attached material
matters enough to be findable, distill it into a `docs/` content file.
Tabular data the coach reads is usually better as a markdown table in a
content file than as a CSV attachment.

## What the User Said

Dossier content that rests on the user's account says so in words ("the
user reports ..."). Its provenance is the session that changed the dossier
(`linking.md`, Link Direction).
