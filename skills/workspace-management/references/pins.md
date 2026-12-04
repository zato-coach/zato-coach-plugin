# Pins

Reference of the `workspace-management` skill: the pin substrate, the
meaning of the pin keys, the category system, the status enum and `parked`,
the flip log, admission, the question-resolution rule, promotion, and the
digest.

## The Pin Substrate

A **pin** is one flat `.md` file under
`pins/{category}/{YYYY}/{YYMMDD}-{slug}.md`: an open question, a directive,
or a learning. It is an item with its own identity: wikilinkable, with
backlinks, per-item git history, and a status that flips without touching
the write-once session that spawned it.

A pin has no folder: no folder-named primary doc, no `docs/` or
`attachments/` (anything that would go there belongs in a session body or a
dossier). The stem (`{YYMMDD}-{slug}`) is the pin's wikilink identity and
shares the slug namespace with doc folders and records; `validate` flags a
collision and `create-pin` guards it before writing. The `{YYMMDD}-` prefix
equals `date:` and the `{YYYY}` folder is that date's year (`validate` keeps
them in agreement). Like every name in the corpus, the stem never changes
after birth (`linking.md`). Mint pins with the CLI's atomic `create-pin` op;
never hand-scaffold the name. Template:
`templates/pin-template.md`.

## The Pin Keys

One uniform dialect for every category (key set in `SKILL.md`). The
pin's content is the markdown **body**: context, stakes, evidence
pointers, wikilinks welcome; the thread stays in session bodies.

- `title` states the fact or constraint. It is the retrieval interface: the
  digest ingests titles only.
- `date` is the creation date.
- `category` mirrors the folder, which stays authoritative; the key exists so
  an open pin file is legible without its path and the row stays explicit
  for a later move to a database. `validate` flags a disagreement.
- `status` takes the pin enum, enforced at write time (below).
- `up:` names the doc that produced the pin (`linking.md`).
- `tags` is the same free-form corpus vocabulary as doc tags. `by-tag` spans
  pins, so a tag pull surfaces the pinned facts and constraints alongside the
  docs that discuss them; most valuable on learnings. Tags supplement the
  title, never substitute for it.

The body budget is tiered (`SKILL.md`) because the body grows over the
pin's life: every status flip appends a log line. A pin is born terse;
`create-pin` rejects a newborn body over the soft tier.

## The Category System

Category = folder, and the set is a 2x2 of mood by resolution:

|  | **unresolved** | **resolved** |
|---|---|---|
| **fact** ("is X true?") | open question | **learning** |
| **rule** ("what should we do?") | open question | directive |

- **Open questions** are what the coach is **watching**: interrogative,
  unresolved ("Does the left shoulder grumble recur, or was it a one-off?").
  The digest surfaces every active question until closed, not
  recency-windowed: a question's clock is the time it stays unanswered.
- **Directives** are standing constraints on future coaching ("HR demoted to
  secondary for swim analysis"). The title is the constraint, imperative and
  self-sufficient; the body carries only what the title cannot: the
  invalidation or reopen condition, the operational substitution. A
  directive **demands compliance**.
- **Learnings** are confirmed facts about the user, retained for retrieval
  ("fades badly in heat >28 C", "acute back regression resolves within 24h",
  a study's null result). A learning **only needs to be findable**. Learnings
  do not collapse into directives: a directive is policy, a learning is
  evidence; one fact informs many rules; facts with no rule at all are
  legitimate (recovery profiles, data-interpretation facts, negative
  findings); and a learning that spawns a directive stays active, linked
  from the directive via `related:`.

## One Status Enum

`active | parked | promoted | superseded | resolved | retired`, one flat enum
across every category. `active | parked` are live; the other four are closed
states that carry the *how* of closure. Closure edges live in `related:`: on
closing a pin, link the resolving session and/or the successor (pin or
context doc). Pins decay by **status flip, never by age**.

Semantics are guidance, not checks; use the state that tells the truth.
Typical closures: a question is `resolved` or `promoted`; a directive is
`superseded` (no longer true) or `promoted` (graduated to `context/`); a
learning is `retired` (wrong, trivial or no longer relevant; the *why* stays
in session prose), `superseded` (a sharper fact replaces it), or `promoted`
(identity-stable enough for `context/`).

**`parked` is the dormant state**: for a pin that still holds but whose
trigger is far off or external (a recheck due in months, a track to reopen
on a future signal). Excluded from the digest (the one digest filter), so
it stops nagging without dying. Park only what you would otherwise keep
active, never as a soft delete.

**What is no pin at all:** "what happened" is the session `summary`. A
one-time choice ("scheduled appointment for X") is session-body prose. State
("deconditioned, off since May 22") is the session summary.
Up-next pointers stay prose in session bodies.

## The Flip Log

**Every status flip appends exactly one log line at the end of the body**,
so the frontmatter `status:` always equals the last log line's status:

```
- {YYYY-MM-DD} {new-status} ({trigger}): {terse why, one line}
```

`{trigger}` is a wikilink to the session doc that made the call; every
deciding pass (a review, a conclude, a housekeeping run) persists as a
session. Examples:

- `- 2026-08-18 resolved ([[260818-review-week]]): pattern did not repeat in
  2 Aug exposures; Jul 7 stays attributed to the confounded stack.`
- `- 2026-08-18 parked ([[260818-housekeeping-pinboard]]): no OW block in
  the Aug-Oct plan (run focus); re-wake when an OW race lands on the
  calendar.`

The log line is the capsule; the full *why* stays in the resolving session's
prose. `related:` stays the indexed closure edge; the log's wikilink is
prose enrichment. Convention, not a check; nothing parses the body.

## Admission

No numeric count caps. Instead:

- **Per-item user approval for all pins.** `conclude` and every other
  surface *propose* pins; the user confirms each one.
- **No pins is the normal outcome of a coaching session.**
- **Pins are not a task manager**, for the agent or the user.
- Record an **open question** only when the coach needs reminding to decide
  later, not for every uncertainty.
- Record a **directive** only for something that should constrain future
  coaching decisions.
- Record a **learning** only when it is **confirmed** (an unconfirmed
  pattern is an open question), **non-obvious**, and **decision-relevant
  later**; trivia and one-off observations stay in review prose.
- **Titles state the fact or constraint, not the topic**: "Fueling <60g/h
  on 3h+ rides ends in a bonk", not "Fueling insight". A vague title means
  the body never gets read.

## The Question-Resolution Rule

On resolving an open question, the answer is typed by what it is:

1. **Rule-shaped**: mint a directive; the question closes `promoted`, edges
   via `related:`.
2. **Fact-shaped, clears the learnings admission bar**: mint a learning; the
   question closes `promoted` with a `related:` edge to it; the learning's
   `up:` is the resolving session, its `related:` carries the question.
3. **Everything else** (one-shot decisions, dead ends, moot questions): the
   question closes `resolved` with a `related:` edge to the resolving
   session; the *why* lives in that session's prose.

Consequence: all retained facts live in `pins/learnings/`, one query,
whether they arrived as answers to tracked questions or as unasked findings
from reviews and studies. Closed questions hold no answers; they point at
what they became.

## Promotion

Promotion target is `context/` only; which file and when: `context.md`. On
promotion the pin flips to `promoted` with a `related:` edge to the
successor.

## The Digest

The SessionStart digest ingests every active pin, title + filename, never the
body. No category subsets, no recency windows: the full pinboard index is
always in context, and the coach opens a pin's file on demand when a title
looks relevant.

The digest as a whole has a size budget (default 15 KB, named constants in
`coach_cli.py`). It grows from the corpus (the pinboard, lingering dossiers),
not from any single write, so the digest measures itself and emits a
`## Housekeeping flags` nudge (soft, then stronger past the block
multiplier). The remedy is `/coach:housekeeping`, the on-demand
corpus-hygiene pass that resolves, promotes, parks or retires accreted
state.
