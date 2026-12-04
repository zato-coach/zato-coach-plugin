---
# Pin: pins/{category}/{YYYY}/{YYMMDD}-{slug}.md. Prefer the CLI mint:
#   uv run "<plugin root>/scripts/coach_cli.py" --workspace . \
#     create-pin {category} {slug} --title "…" --up "[[origin-doc]]" [--body "…"]
# Rules: skills/workspace-management/references/pins.md
title:                  # ≤100 chars, required: state the fact or constraint, not the topic
date:                   # YYYY-MM-DD, required: creation date
category:               # open-questions | directives | learnings, required; mirrors the folder
status: active          # active | parked | promoted | superseded | resolved | retired
up:                     # "[[originating doc]]", required
related: []             # optional quoted wikilinks: closure edges, successors
tags: []                # optional free-form slugs; check `coach_cli.py tags` first
---
Body optional, terse. Each status flip appends one flip-log line:
- 2026-08-18 parked ([[260818-housekeeping-pinboard]]): no OW block in the
  Aug–Oct plan; re-wake when an OW race lands on the calendar.
