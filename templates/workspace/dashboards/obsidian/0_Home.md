# Coaching Home

A live, read-only mirror of the session digest — see [[obsidian]] for setup
and the editing rule. Other views: [[1_Coaching Log]] · [[2_Shelf]] ·
[[3_By Tag]] · [[4_Housekeeping]] · [[5_Pinboard]].

Primary docs are folder-named (`{folder}.md`), so `file.name =
regexreplace(file.folder, ".*/", "")` selects exactly the doc rows and skips
content files.

---

## Recent sessions

```dataview
// Renders as a live table in Obsidian (Dataview). Without it, ask the coach (CLI: `digest`).
TABLE WITHOUT ID
  file.link AS Session,
  date AS Date,
  type AS Type,
  status AS Status,
  summary AS Summary
FROM "coaching-sessions"
WHERE file.name = regexreplace(file.folder, ".*/", "")
SORT date DESC
LIMIT 12
```

---

## Pinboard

Every active pin — questions being watched, standing constraints, retained
facts. Full view (parked, closed): [[5_Pinboard]].

```dataview
// Renders as a live table in Obsidian (Dataview). Without it, ask the coach (CLI: `digest`).
TABLE WITHOUT ID
  link(file.link, title) AS Pin,
  regexreplace(file.folder, "pins/([^/]+).*", "$1") AS Category,
  date AS Since
FROM "pins"
WHERE status = "active"
SORT regexreplace(file.folder, "pins/([^/]+).*", "$1") ASC, date DESC
```

---

## Active dossiers

Evolving artifacts (`status: active` or `draft`), most recently updated first.

```dataview
// Renders as a live table in Obsidian (Dataview). Without it, ask the coach (CLI: `digest`).
TABLE WITHOUT ID
  file.link AS Dossier,
  type AS Type,
  status AS Status,
  last_updated AS Updated,
  summary AS Summary
FROM "dossiers"
WHERE file.name = regexreplace(file.folder, ".*/", "")
  AND (status = "active" OR status = "draft")
SORT choice(status = "active", 0, choice(status = "draft", 1, 2)) ASC, last_updated DESC
```
