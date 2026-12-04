---
name: housekeeping
description: Corpus-hygiene pass. Triage the pinboard (open questions, directives, learnings) and lingering dossiers; resolve, promote, park, or retire stale state so the session digest stays lean. Use when the digest nudges or the user asks.
---

# /coach:housekeeping $ARGUMENTS

Walk the accreting parts of the corpus and bring their lifecycle state up to
date. This is maintenance, **not** a review of training.

$ARGUMENTS: optional. Narrow the pass (e.g. `pins`, `open questions`,
`learnings`, `dossiers`). Empty runs the full pass.

Pin lifecycle, the question-resolution rule and the flip log:
`${CLAUDE_PLUGIN_ROOT}/skills/workspace-management/references/pins.md`. Every
flip made in this
pass appends one flip-log line with this session's wikilink as the trigger.

## Steps

1. **Survey** the corpus state via the query CLI:
   - `coach_cli.py pins`: every active pin, all categories, with bodies
   - `coach_cli.py pins --status parked`: the dormant set
   - `coach_cli.py active-dossiers`: dossiers still `active`/`draft`
   - `coach_cli.py validate`: schema/budget violations across the corpus
   - `coach_cli.py check-context-size`: `context/` size severity

2. **Triage active open-question pins**: for each, with the user, decide
   per the question-resolution rule:
   - **resolve**: answered, dead end, or moot → `status: resolved`
   - **promote**: mint the successor directive or learning pin, or write
     the promotion into `context/` in the same pass; the question closes
     `promoted` with a `related:` edge to its successor
   - **leave active**: still being watched; a real choice, not a default
   Give the oldest pins the hardest look.

3. **Triage active directive pins**: still true (`active`), no longer holds
   (`superseded`), or graduated to `instructions.md` / profile
   (`promoted`; write the promotion in the same pass, then flip the pin).
   Same oldest-first scrutiny.

4. **Review learnings**: **retire** what turned out wrong, trivial, or no
   longer relevant (`retired`), **supersede** what a sharper fact replaced
   (link the successor in `related:`), **promote** what proved
   identity-stable into the profile. Most learnings stay active.

5. **Review parked pins** (`pins --status parked`): for each, **re-wake**
   (flip back to `active`), **retire** (the fitting closed status), or
   **keep parked**.

6. **Sweep cooled dossiers to the archive**: for each candidate, with the
   user, run the archive op. Pass `--on` when the thread closed earlier
   than today. Archival semantics:
   `${CLAUDE_PLUGIN_ROOT}/skills/workspace-management/references/dossiers.md`.
   Clear any location/status drift `validate`
   flags.

   ```bash
   uv run "${CLAUDE_PLUGIN_ROOT}/scripts/coach_cli.py" --workspace . \
     archive dossiers/active/{name} [--on YYYY-MM-DD]
   ```

7. **Merge near-duplicate types**: scan `coach_cli.py by-type` and the
   digest's near-duplicate type flags, then with the user rename the
   off-spelling to the canonical one in each affected doc's frontmatter
   (e.g. `planing` → `planning`, `race-plan` vs `race_plan` → one form).

8. **Rename colliding content-file basenames**: `validate` warns when two
   content files share a basename or when a basename carries no temporal
   fragment. With the user, rename per the collision rule in
   `${CLAUDE_PLUGIN_ROOT}/skills/workspace-management/references/linking.md`,
   then update any prose
   wikilinks that pointed at the old name
   (`grep -rn '\[\[gym' --include='*.md'` finds them).

9. **Clear validate violations**: fix each one at its source while the
   context is loaded; these also ride in the digest.

10. **Fix context/ size**: if `check-context-size` warns, apply the
    Size Budget rule in
    `${CLAUDE_PLUGIN_ROOT}/skills/workspace-management/references/context.md`.

11. Write the session doc (`type: housekeeping`, `status: concluded`).

12. **Re-check**: `coach_cli.py digest` (or `validate`) to confirm the flags
    cleared. Report the outcome to the user.
