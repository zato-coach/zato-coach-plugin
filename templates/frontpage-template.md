---
# Primary doc of a dossier, study, dashboard or tool folder. Scaffold as `{folder-name}.md`.
# Rules: skills/workspace-management/references/dossiers.md and references/projects.md
date: YYYY-MM-DD            # optional: the day the folder was opened
period: YYYY-season         # dossiers only, optional; omit if endless
type: race                  # free-form: race, medical, reference, study, dashboard, tool
status: active              # draft | active | concluded | superseded
summary: |
  Max ~2 telegraphic sentences (≤300 chars): what this folder is. A study: its
  standing conclusion (its question until it has one) and when to reach for it.
tags: []                    # free-form slugs; check `coach_cli.py tags` first
related: []                 # quoted wikilinks: "[[medical-knee]]"
supersedes: null            # wikilink of a doc this one replaces, or null
last_updated: YYYY-MM-DD    # required: the day the artifact last changed
---

<!-- Dossier frontpage: keep the body below verbatim. Study, dashboard, tool:
     replace it with the project documentation. Delete this comment. -->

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
