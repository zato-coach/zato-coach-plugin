#!/usr/bin/env bash
# PostToolUse hook (Write|Edit): after a write to a top-level context/*.md
# file, nudge when the always-loaded context/ set is past its warn threshold.
# enforce-context-size.sh denies the writes past the hard limit. The
# thresholds live in the CLI (check-context-size); this hook holds none.

set -e

# shellcheck source=hooks/lib.sh
. "$(dirname "$0")/lib.sh"

read_write_target

# Path filter: top-level context/*.md only (the always-loaded set).
case "$rel" in
  context/*/*) emit_continue ;;
  context/*.md) : ;;
  *) emit_continue ;;
esac

if skipped_by_dev_mode; then
  emit_context PostToolUse "${DEV_MODE_NOTICE}"
fi

uv_found || emit_continue

level=0
violation=$(coach_cli check-context-size 2>/dev/null) || level=$?

# Nudge on level 1 or 2 with the violation printed; a failing uv prints
# nothing.
{ [ "$level" -ne 0 ] && [ -n "$violation" ]; } || emit_continue

msg="⚠ The context/ working set is over budget after the file you just wrote:"$'\n\n'
msg+="${violation}"$'\n\n'
msg+="Shorten context/ or move detail into a dossier, and tell the user what "
msg+="you changed."

emit_context PostToolUse "$msg"
