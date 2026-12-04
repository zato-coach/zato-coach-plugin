#!/usr/bin/env bash
# PreToolUse hook (Write|Edit): deny a write to a doc file (a primary doc, a
# docs/ content file or a pin) when its projected frontmatter breaks the
# blocking rules of `validate --pending`. The block and nudge rules are in
# skills/workspace-management/SKILL.md; the CLI enforces them. The corpus
# `validate` in the session digest catches hand edits.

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
  emit_warn "${DEV_MODE_NOTICE}: the doc schema is not enforced"
fi

uv_found || emit_continue

level=0
violations=$(coach_cli validate --pending <<<"$input" 2>/dev/null) || level=$?

# Deny only on level 2 with the violations printed. uv itself also exits 2
# when it cannot run the CLI; then the write goes through.
{ [ "$level" -eq 2 ] && [ -n "$violations" ]; } || emit_continue

reason="This write breaks the doc schema:"$'\n\n'
reason+="${violations}"$'\n\n'
reason+="Fix the listed violations and retry. The dialect table is in "
reason+="${PLUGIN_ROOT}/skills/workspace-management/SKILL.md. This is a hard block: "
reason+="the write is rejected until it conforms."

emit_deny "$reason"
