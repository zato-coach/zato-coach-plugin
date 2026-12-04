#!/usr/bin/env bash
# PostToolUse hook (Write|Edit): after a write to a doc file (a primary doc, a
# docs/ content file or a pin), run `validate --doc` on it and nudge with
# every violation while the session can still fix them well. The digest
# reports the same violations at the next session start. Rules:
# skills/workspace-management/SKILL.md.

set -e

# shellcheck source=hooks/lib.sh
. "$(dirname "$0")/lib.sh"

read_write_target

# Path pre-filter: every .md outside attachments/, so we don't spawn the CLI
# on every code edit. The CLI classifies the rest.
case "$rel" in
  */attachments/*) emit_continue ;;
  *.md) : ;;
  *) emit_continue ;;
esac

if skipped_by_dev_mode; then
  emit_context PostToolUse "${DEV_MODE_NOTICE}"
fi

uv_found || emit_continue

status=0
violations=$(coach_cli validate --doc "$file_path" 2>/dev/null) || status=$?

# Exit 0 = clean; exit 2 = PATH didn't resolve to a doc (stderr-only, nothing
# to surface). Only exit 1 with violations on stdout is worth a nudge; a
# failing uv prints nothing.
{ [ "$status" -eq 1 ] && [ -n "$violations" ]; } || emit_continue

msg="⚠ Doc-shape check on the file you just wrote (${rel}):"$'\n\n'
msg+="${violations}"$'\n\n'
msg+="Fix this now, while this session still has the context to shorten or"$'\n'
msg+="restructure well. Budgets and rules:"$'\n'
msg+="${PLUGIN_ROOT}/skills/workspace-management/SKILL.md."$'\n'
msg+="Left unfixed, the same violations resurface in every session-start digest."

emit_context PostToolUse "$msg"
