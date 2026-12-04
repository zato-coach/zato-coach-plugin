# Linking and Identity

Reference of the `workspace-management` skill: the identity rule, the
doc-folder root shape, `up:`, link direction, wikilinks in frontmatter and
prose, referencing by wikilink, content-file basenames and collisions.
Obsidian interop: `obsidian-vault.md`.

## The Identity Rule

Every indexed doc folder's primary doc is `{folder-name}.md`, name-matched
to its folder, never a constant filename. The name is the doc's identity:
the CLI discovers the row by that name-match, and `[[folder-name]]` resolves
to it in the CLI and in Obsidian alike.

- **Names are immutable after birth.** Wikilinks resolve by name, so a
  rename is a link rewrite across sessions, pins and `context/`. Get the
  name right at intake; archival and other lifecycle changes never rename.
- **Primary-doc basenames are unique by construction.** `validate` flags a
  collision at write time (the doc check, the moment a second folder takes
  the name) and corpus-wide in the digest. A record and a pin are one flat
  file each; their stems share this namespace (`records.md`, `pins.md`).

## Doc-Folder Root Shape

A session or dossier root holds exactly three things; `validate` flags a
root content `.md` or any other stray root entry:

- `{folder-name}.md`, the primary doc (the database row).
- `docs/`, all content `.md` files.
- `attachments/` (`dossiers.md`, Content vs Attachments).

The two substrates differ only in the primary doc's body: a session's body
is the deliverable (`coaching-sessions.md`), a dossier's is a fixed
frontpage (`dossiers.md`).

## `up:`

`up:` names the primary doc this file belongs under, as a quoted wikilink.
For a content file, that is the doc whose folder it sits in. For a pin, it
is the doc that produced it. Obsidian's graph does not show folders; `up:`
adds the link as a graph edge and a backlink.

## Link Direction

One rule for `related:` on sessions, dossiers, records and projects, and
for every link in a record: **the doc that does the work links to what it
used and what it produced. Inputs and products do not link back.**

- A session links to the records it used and the dossiers it changed.
- A dossier links to the records it builds on.
- A record links only to records of its date or earlier (a follow-up
  letter to the first report), anywhere in its sidecar (frontmatter and
  body). The session or dossier that uses the record links it. `validate`
  flags any other link in a record.

## Wikilinks

**In frontmatter.** `related:` and `supersedes:` link docs by wikilink: the
value is the target's name (The Identity Rule), so the link resolves
unambiguously. `validate` flags a dangling or path-form value.
`supersedes:` carries extra checks: a target that is not itself
`status: superseded` warns, and a `supersedes:` cycle is flagged. A
`related:` link pointing at the doc's own folder is flagged; content files
are discovered by `show`, never listed on the primary doc. In Obsidian these
links render as graph edges and backlinks.

**In prose.** Wikilinks in a body are free enrichment: Obsidian renders
them, the CLI does not index them. The link index is frontmatter. A
record's body is the exception: it follows Link Direction.

**Reference docs and pins by wikilink on every prose surface, never by
literal path, never by bare basename in narration.** `validate` warns on a
literal path that names an indexed doc or pin. Exempt: fenced code blocks,
relative links to a doc's own files (`attachments/`, a record's files), and
real code paths inside project material under `studies/`, `dashboards/` and
`toolbox/`.

Write bare `[[name]]` for every target, never path-qualified: bare links
resolve by basename and survive folder moves such as archival.

## Content-File Basenames

Content files are `.md` files in a doc folder's `docs/`. **The folder is the
list**: no stored contents index anywhere; content files are discovered by
`ls` or `show` and self-describe through their frontmatter and a slug that
says what the file is (`swim.md`, `48h-analysis-mbb-t5-t7.md`, never a
contentless `notes.md`). The reading ladder is slug, frontmatter, body, skip.

Content-file basenames are **lazily unique**: no uniqueness guarantee, but a
bare prose link (`[[gym]]`) resolves only while the basename is unique
workspace-wide, and an older link can silently re-resolve to a new file.
`validate` warns on a workspace-wide duplicate (never blocks); the write-time
doc check surfaces a collision the moment the second file is written, and the
session-start digest is the durable backstop. On a collision,
`/coach:housekeeping` renames one file, the newer one, so the incumbent's
links stay intact, and updates the prose links that pointed at it.
Specialize, never synonym-hop: the new slug leads with the same topic word
(`gym.md` to `gym-reha-block.md`, not `fitness.md`).

**Every content file carries its owner's declared temporal fragment as a
basename suffix.** A dossier that declares a `period:` is one of a series,
and the next sibling wants the same generic slugs (`run.md`, `gym.md`),
so its `docs/` basenames carry the declared fragment verbatim
(`run-2026-autumn.md`); without a `period:` there is no check, and the check is
containment, so a narrower fragment that includes the declared one passes.
A session's `docs/` basenames suffix the session's date as `YYMMDD`
(`gym-deep-dive-260819.md`), derived from the primary doc's `date:`, never
from the folder name. The write guards in `SKILL.md` block a fragment-less
basename at creation and nudge one already on disk, in every session and
dossier.
