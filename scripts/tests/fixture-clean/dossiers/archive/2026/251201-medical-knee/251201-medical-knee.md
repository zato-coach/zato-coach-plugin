---
# A day-form dossier: the dated name and `period:` carry the day. It sits
# in archive/2026/ because that is when the thread *closed* — `archived:`
# is independent of the period and alone picks the folder.
period: 251201
type: medical
status: concluded
summary: |
  Left knee irritation episode. Resolved after two deload weeks.
tags: [knee, medical]
last_updated: 2026-01-10
archived: 2026-01-15
---

# Contents

```dataview
// Renders as a live table in Obsidian (Dataview). Without it, browse `docs/`
// directly — every file there self-describes — or ask the coach (CLI: `show`).
TABLE WITHOUT ID
  file.link AS Doc,
  summary AS Summary,
  tags AS Tags,
  status AS Status
WHERE file.folder = this.file.folder + "/docs"
SORT file.name ASC
```
