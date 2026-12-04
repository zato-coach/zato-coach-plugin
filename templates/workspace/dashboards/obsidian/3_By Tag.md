# Docs by Tag

Every doc (sessions, dossiers, records, studies and dashboards: one corpus)
grouped by its frontmatter tags. Obsidian also mirrors these in the
right-hand tag pane.
Back to [[0_Home]].

```dataview
// Renders as a live table in Obsidian (Dataview). Without it, ask the coach (CLI: `by-tag`).
TABLE WITHOUT ID
  key AS Tag,
  rows.file.link AS Docs,
  length(rows) AS Count
FROM "coaching-sessions" OR "dossiers" OR "records" OR "studies" OR "dashboards"
WHERE file.name = regexreplace(file.folder, ".*/", "") OR regexmatch("records/[0-9]+", file.folder)
FLATTEN file.etags AS Tag
GROUP BY Tag
SORT length(rows) DESC
```

---

## Browse one tag

Change `#swim` below to any tag to list just those docs, newest first.

```dataview
// Renders as a live table in Obsidian (Dataview). Without it, ask the coach (CLI: `by-tag`).
TABLE WITHOUT ID
  file.link AS Doc,
  default(date, default(period, last_updated)) AS Date,
  type AS Type,
  summary AS Summary
FROM ("coaching-sessions" OR "dossiers" OR "records" OR "studies" OR "dashboards") AND #swim
WHERE file.name = regexreplace(file.folder, ".*/", "") OR regexmatch("records/[0-9]+", file.folder)
SORT default(date, last_updated) DESC
```
