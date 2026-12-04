# Coaching Log

Every coaching session, grouped by month, newest first. Back to [[0_Home]].

```dataview
// Renders as a live table in Obsidian (Dataview). Without it, ask the coach (CLI: `recent-sessions`).
TABLE WITHOUT ID
  key AS Month,
  rows.file.link AS Sessions,
  length(rows) AS Count
FROM "coaching-sessions"
WHERE file.name = regexreplace(file.folder, ".*/", "") AND date
SORT date DESC
GROUP BY dateformat(date, "yyyy-MM") AS Month
SORT Month DESC
```

---

## Full log

```dataview
// Renders as a live table in Obsidian (Dataview). Without it, ask the coach (CLI: `recent-sessions`).
TABLE WITHOUT ID
  file.link AS Session,
  date AS Date,
  type AS Type,
  status AS Status,
  summary AS Summary
FROM "coaching-sessions"
WHERE file.name = regexreplace(file.folder, ".*/", "")
SORT date DESC
```
