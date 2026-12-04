# Pinboard

The pin corpus in full — each pin is a flat file under
`pins/{category}/{YYYY}/`, its `up:` linking the doc that spawned it (a
session's backlinks pane shows its pins). The digest ingests the active set
(titles only) every session; this is the browsing view. Back to [[0_Home]].

## Open questions (active)

```dataview
// Renders as a live table in Obsidian (Dataview). Without it, ask the coach (CLI: `pins`).
TABLE WITHOUT ID
  link(file.link, title) AS Question,
  date AS Since
FROM "pins/open-questions"
WHERE status = "active"
SORT date DESC
```

## Directives (active)

```dataview
// Renders as a live table in Obsidian (Dataview). Without it, ask the coach (CLI: `pins`).
TABLE WITHOUT ID
  link(file.link, title) AS Directive,
  date AS Since
FROM "pins/directives"
WHERE status = "active"
SORT date DESC
```

## Learnings (active)

```dataview
// Renders as a live table in Obsidian (Dataview). Without it, ask the coach (CLI: `pins`).
TABLE WITHOUT ID
  link(file.link, title) AS Learning,
  date AS Since
FROM "pins/learnings"
WHERE status = "active"
SORT date DESC
```

## Parked (dormant, deliberately quiet)

```dataview
// Renders as a live table in Obsidian (Dataview). Without it, ask the coach (CLI: `pins`).
TABLE WITHOUT ID
  link(file.link, title) AS Pin,
  regexreplace(file.folder, "pins/([^/]+).*", "$1") AS Category,
  date AS Since
FROM "pins"
WHERE status = "parked"
SORT date ASC
```

## Recently closed

Unpinning doesn't destroy the pin — closed pins persist as the queryable
archive, their closure edges in `related:`.

```dataview
// Renders as a live table in Obsidian (Dataview). Without it, ask the coach (CLI: `pins`).
TABLE WITHOUT ID
  link(file.link, title) AS Pin,
  status AS Closed,
  regexreplace(file.folder, "pins/([^/]+).*", "$1") AS Category
FROM "pins"
WHERE status != "active" AND status != "parked"
SORT file.name DESC
LIMIT 15
```
