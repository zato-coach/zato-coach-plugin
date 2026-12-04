---
date: YYYY-MM-DD
type: review            # session kind, free-form: review | planning | housekeeping | consultation | note
status: draft           # draft | active | concluded | superseded
summary: |
  Max ~2 telegraphic sentences (≤300 chars); self-contained, names the concrete window.
tags: []                # free-form slugs; check `coach_cli.py tags` first
related: []             # quoted wikilinks: "[[260330-race-starnberger-see]]"
supersedes: null        # wikilink of a session this one replaces, or null
# Scaffold as `{folder-name}.md`. Rules: skills/workspace-management/references/coaching-sessions.md
---

# [Title]: [Descriptive Subtitle]

## Context
<!-- Self-contained: what was planned, current focus, relevant constraints. -->

## Analysis
<!-- The coach's assessment: specific numbers, comparisons, trends. -->

## Discussion Notes

- [YYYY-MM-DD] User: ...
- [YYYY-MM-DD] Coach: ...

## Conclusions
<!-- Written when status → concluded. -->

## Actions Taken
<!-- Specific changes made; check off when done. -->
- [ ] [Action + which file/system was updated]

<!-- Live mirrors of the pins this session touched. Keep both blocks verbatim. -->

```dataviewjs
// Renders as a live table in Obsidian (Dataview). Without it, ask the coach
// for this session's pins (CLI: `show`).
const me = dv.current().file.name;
const linksMe = v => dv.array(v ?? []).some(l =>
  String(l?.path ?? l).split("/").pop().replace(/\.md$/, "") === me);
const minted = dv.pages('"pins"').where(p => linksMe(p.up));
if (minted.length) {
  dv.header(2, "Pins minted here");
  dv.table(["Pin", "Category", "Status"],
    minted.sort(p => p.file.name)
      .map(p => [p.file.link, p.category, p.status]));
}
```

```dataviewjs
// Renders as a live table in Obsidian (Dataview). Without it, ask the coach
// for this session's pins (CLI: `show`).
const me = dv.current().file.name;
const linksMe = v => dv.array(v ?? []).some(l =>
  String(l?.path ?? l).split("/").pop().replace(/\.md$/, "") === me);
const flipped = dv.pages('"pins"')
  .where(p => linksMe(p.related) && !linksMe(p.up));
if (flipped.length) {
  dv.header(2, "Pins flipped here");
  dv.table(["Pin", "Category", "Status"],
    flipped.sort(p => p.file.name)
      .map(p => [p.file.link, p.category, p.status]));
}
```
