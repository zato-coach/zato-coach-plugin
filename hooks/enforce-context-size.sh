#!/usr/bin/env bash
# PreToolUse hook (Write|Edit): deny a write to a top-level context/*.md file
# when the projected size of the always-loaded context/ set is past the hard
# limit, with the fix as the reason.
# check-context-size.sh nudges at the warn threshold after the write. The
# thresholds and the projection live in the CLI (check-context-size --pending).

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
  emit_warn "${DEV_MODE_NOTICE}: the context/ size is not enforced"
fi

uv_found || emit_continue

level=0
violation=$(coach_cli check-context-size --pending <<<"$input" 2>/dev/null) || level=$?

# Deny only on level 2 (past the hard limit) with the violation printed. uv
# itself also exits 2 when it cannot run the CLI; then the write goes
# through. Level 1 is the PostToolUse hook's job.
{ [ "$level" -eq 2 ] && [ -n "$violation" ]; } || emit_continue

reason="This write would push the always-loaded context/ working set past its hard size limit:"$'\n\n'
reason+="${violation}"$'\n\n'
reason+="Shorten this write or context/, or move detail into a dossier, then "
reason+="re-issue the write. A write that does not make context/ larger goes "
reason+="through. "
reason+="Tell the user what you changed."

emit_deny "$reason"
