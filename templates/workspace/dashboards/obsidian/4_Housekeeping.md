# Housekeeping

A human-facing mirror of the digest's housekeeping flags: what's accreting,
what's dormant, what's aging. The authoritative pass is
`/coach:housekeeping` (this view uses a flat 8-week clock as a triage
heuristic — pins have no staleness machinery, only judgment). Back to
[[0_Home]].

## Aging active pins (older than 8 weeks)

```dataview
// Renders as a live table in Obsidian (Dataview). Without it, ask the coach (CLI: `digest`).
TABLE WITHOUT ID
  link(file.link, title) AS Pin,
  regexreplace(file.folder, "pins/([^/]+).*", "$1") AS Category,
  date AS Since
FROM "pins"
WHERE status = "active" AND date < date(today) - dur(8 weeks)
SORT date ASC
```

## Parked (dormant, deliberately quiet)

```dataview
// Renders as a live table in Obsidian (Dataview). Without it, ask the coach (CLI: `digest`).
TABLE WITHOUT ID
  link(file.link, title) AS Pin,
  regexreplace(file.folder, "pins/([^/]+).*", "$1") AS Category,
  date AS Since
FROM "pins"
WHERE status = "parked"
SORT date ASC
```

## Drafts that never concluded

```dataview
// Renders as a live table in Obsidian (Dataview). Without it, ask the coach (CLI: `digest`).
TABLE WITHOUT ID
  file.link AS Doc,
  default(date, default(period, last_updated)) AS Date,
  type AS Type,
  summary AS Summary
FROM "coaching-sessions" OR "dossiers"
WHERE file.name = regexreplace(file.folder, ".*/", "") AND status = "draft"
SORT default(date, last_updated) ASC
```
