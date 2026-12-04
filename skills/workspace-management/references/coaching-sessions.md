# Coaching Sessions

Reference of the `workspace-management` skill: the session folder and name
grammar, plan and review scope, session key semantics, the summary rule,
concluding, the write-once body, continuing a concluded session, session
content files, and the decomposition ladder.

## Folder and Name Grammar

```
coaching-sessions/{YEAR}/{YYMMDD}-{type}-{slug}/
├── {YYMMDD}-{type}-{slug}.md   # primary doc, the deliverable itself
├── docs/                       # optional deep-dives: {slug}-{YYMMDD}.md
└── attachments/                # optional, produced material only
```

`{YYMMDD}` is the creation date and equals the primary doc's `date:`.
`{type}` in the folder name equals the frontmatter `type`. The canonical
slug order is `{time}-{domain}-{name}`, each part dropped when it does not
apply: time is the scope (`session`, `week`, `month`, `block`, `season`,
`race`), domain is the discipline (`swim`, `bike`, `run`, `gym`), name is the
session's or block's own name, else the lens or a short descriptor
(`260317-review-week/`, `260518-review-session-bike-vo2max/`,
`260601-planning-block-summer-base/`, `260301-review-month-strength-variety/`).
The slug order is a nudge, not a rule.

## Scope

`/coach:plan` and `/coach:review` take their scope in natural language along
three facets:

| Facet | In a review | In a plan |
|---|---|---|
| **Time** | the window the data comes from ("yesterday", "Mar 17-23", "since the race") | the horizon the plan covers ("Wednesday's bike", "the next 6 weeks") |
| **Topic** | the slice of activity: "strength", "swim", "shoulder rehab", a specific lift | the same |
| **Lens** | the question that leads: "variety", "fatigue management", "pacing" | the design problem that drives: "hypertrophy", "deload", "race taper" |

Infer missing facets from state; topic defaults to `all`, lens to `open`.
Confirm a non-trivial reading.

The time facet, a narrowed topic and a non-open lens go into `tags:`.

## Session Keys

- `type` is structural: the kind of coaching interaction or deliverable, not
  its subject. The commands write `review`, `planning`, `housekeeping`;
  freeform sessions add `consultation`, `note` and the like. Aboutness
  (`medical`, `swim`) is a tag: a medical consultation is
  `type: consultation` with a `medical` tag, while an evolving medical
  artifact is a dossier. A new kind needs no plugin change.
- No `last_updated`: a session is a write-once event, revisions live in git.
- No lifecycle lists: every open question, directive or learning is its own
  pin, so a concluded session's frontmatter never mutates. Status flips
  happen on the pin; the pin's `up:` names the session.

## The Summary

The digest is computed from frontmatter; a session with an empty summary is
invisible to future sessions. The `summary` reads on its own months later.
When the deliverable covers a concrete window or a narrowed facet, name it
("Weekly review (Jun 8-14)", not the bare cadence word); a discussion that
is not time-scoped states what it was.

## Lifecycle

A session doc is `draft` while the coach writes it, `active` while the user
discusses it, and `concluded` once closed.

## Write-Once Body

Once concluded the body is settled prose and the doc is write-once from
there. Lifecycle state lives on pins. `related:` additions stay normal at any
time: they index, they do not record.

## Continuing a Concluded Session

Convention, not enforcement:

- **Correcting a mistake**: overwrite in place; git keeps the history.
- **Continuing or extending**: append a dated `## Addendum YYYY-MM-DD`. It
  extends the session doc, not an edit log (the exception named in
  `SKILL.md`, Docs State the Present).
- **Substantial follow-up**: a new session with `supersedes:` pointing at the
  old one; flip the old session's status to `superseded`.

## Session Content Files

Most sessions are a single primary doc with no `docs/`. A `docs/` file holds
a deep-dive that serves the session and is too substantial to inline. Its
keys are the content-file keys (`dossiers.md`, Content-File Keys); durable
findings graduate to pins. The basename suffixes the session's
date as `YYMMDD` (`gym-deep-dive-260819.md`), derived from the primary doc's
`date:`; basename rules and enforcement: `linking.md`. Content files are
discovered by `show`, never listed on the primary doc.

## Decomposition Ladder

The atomic unit of a session folder is one standalone analytical deliverable
(its scope triple for reviews, its horizon for plans), not one conversation.
A single chat may produce N session folders; several open drafts at once is a
valid state, each moving `draft` to `active` to `concluded` on its own.

| The analysis | Goes |
|---|---|
| serves a parent deliverable and fits in prose | a section in the parent's primary doc |
| serves a parent but is substantial (own tables or subsections) | a content file in the parent's `docs/` |
| stands alone (own conclusions and actions, queried on its own later) | its own session folder, linked via `related:` |

- **Different kind: always split.** A plan is forward-looking with its own
  lifecycle; a review is backward-looking. Never fold one into the other.
- **Same kind: split when it stands alone, fold when it serves.** Does the
  sub-analysis answer one of the parent's coverage questions (fold, or a
  `docs/` file), or does it have its own conclusions and actions (own
  folder)?
