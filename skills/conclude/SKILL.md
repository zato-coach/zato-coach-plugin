---
name: conclude
description: Conclude an open coaching-session. Writes conclusions, proposes and executes actions, finalizes frontmatter, promotes findings if warranted. Use when a session discussion is done.
---

# /coach:conclude $ARGUMENTS

Wrap up an open coaching-session document.

$ARGUMENTS: optional. Path or description of the session to conclude.
If empty, targets the most recent non-concluded session (query CLI:
`recent-sessions` shows status via frontmatter).

## Steps

1. **Identify** the session to conclude.

2. **Propose specific actions**; get the user's confirmation.

3. **Execute the confirmed actions** on the platforms (via MCP) and in the
   dossiers; if a platform cannot be reached, tell the user. Then complete
   the body with what was done where.

4. **Propose and update pins**. Rules:
   `${CLAUDE_PLUGIN_ROOT}/skills/workspace-management/references/pins.md`.
   Confirm each proposed item with the user via the `AskUserQuestion` tool.
   For each approved item, mint it via the CLI:
   ```bash
   uv run "${CLAUDE_PLUGIN_ROOT}/scripts/coach_cli.py" --workspace . \
     create-pin {open-questions|directives|learnings} {slug} \
     --title "…" --up "[[this-session-folder]]" [--body "…"] [--tag …]
   ```
   Flip any existing pin this session touched to the status that now tells
   the truth.

5. **Evaluate promotion** per the placement rule in `workspace-management`.

6. **Finalize the frontmatter**: `status: concluded`; `summary:`, `tags:`
   and `related:` reflect the outcome (summary rule in
   `${CLAUDE_PLUGIN_ROOT}/skills/workspace-management/references/coaching-sessions.md`).
