---
# A living doc: named for what it is, not when it started. The `medical-`
# prefix follows the type nudge (the slug alone wouldn't say what kind of
# thing this is). The body below is the fixed frontpage shape — only this
# frontmatter row is authored per-dossier.
type: medical
status: active
summary: |
  Longitudinal blood-panel table spanning years. Living doc — unprefixed
  name, no period:, freshness carried by last_updated.
tags: [medical]
last_updated: 2026-06-01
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
