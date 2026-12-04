# Shelf

Every evolving artifact (dossiers, studies, dashboards, tools) with
lifecycle state, and the records on file. Back to [[0_Home]].

## Dossiers

```dataview
// Renders as a live table in Obsidian (Dataview). Without it, ask the coach (CLI: `by-type`).
TABLE WITHOUT ID
  file.link AS Dossier,
  period AS Period,
  type AS Type,
  status AS Status,
  last_updated AS Updated,
  summary AS Summary,
  filter(file.inlinks, (d) => contains(meta(d).path, file.folder + "/docs/")) AS Contents
FROM "dossiers"
WHERE file.name = regexreplace(file.folder, ".*/", "")
SORT choice(status = "active", 0, choice(status = "draft", 1, 2)) ASC, last_updated DESC
```

## Studies

```dataview
// Renders as a live table in Obsidian (Dataview). Without it, ask the coach (CLI: `by-type`).
TABLE WITHOUT ID
  file.link AS Study,
  type AS Type,
  status AS Status,
  date AS Opened,
  summary AS Summary
FROM "studies"
WHERE file.name = regexreplace(file.folder, ".*/", "")
SORT date DESC
```

## Dashboards

```dataview
// Renders as a live table in Obsidian (Dataview). Without it, ask the coach (CLI: `by-type`).
TABLE WITHOUT ID
  file.link AS Dashboard,
  type AS Type,
  status AS Status,
  date AS Opened,
  summary AS Summary
FROM "dashboards"
WHERE file.name = regexreplace(file.folder, ".*/", "")
SORT date DESC
```

## Toolbox

```dataview
// Renders as a live table in Obsidian (Dataview). Without it, ask the coach (CLI: `by-type`).
TABLE WITHOUT ID
  file.link AS Tool,
  status AS Status,
  last_updated AS Updated,
  summary AS Summary
FROM "toolbox"
WHERE file.name = regexreplace(file.folder, ".*/", "")
SORT last_updated DESC
```

## Records

```dataview
// Renders as a live table in Obsidian (Dataview). Without it, ask the coach (CLI: `records`).
TABLE WITHOUT ID
  file.link AS Record,
  date AS Date,
  source AS Source,
  summary AS Summary
FROM "records"
WHERE regexmatch("records/[0-9]+", file.folder)
SORT date DESC
```
