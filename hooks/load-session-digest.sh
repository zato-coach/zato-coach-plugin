#!/usr/bin/env bash
# SessionStart hook: inject the workspace digest that `coach_cli.py digest`
# computes from frontmatter: recent sessions, the pinboard, active dossiers,
# the record count, the dashboards and tools index, and housekeeping flags.
# Shows the CLI error when the digest fails.
# hooks.json gives it 30 s: the first `uv run` on a machine installs PyYAML.

set -e

# shellcheck source=hooks/lib.sh
. "$(dirname "$0")/lib.sh"

python3_runs || emit_continue
in_workspace || emit_continue

if skipped_by_dev_mode; then
  emit_context SessionStart "${DEV_MODE_NOTICE}"
fi

# Without uv the digest cannot run. check-prerequisites.sh owns the one
# missing-uv warning, so stay silent here.
uv_found || emit_continue

# Compute the digest. Capture stderr so a CLI failure surfaces in-session
# instead of vanishing.
digest_err=""
if ! digest=$(coach_cli digest 2>/tmp/coach-digest-err.$$); then
  digest_err=$(cat "/tmp/coach-digest-err.$$" 2>/dev/null || true)
  rm -f "/tmp/coach-digest-err.$$"
  emit_context SessionStart "⚠ Workspace digest failed (scripts/coach_cli.py digest exited non-zero). Stderr:"$'\n'"${digest_err}"$'\n\n'"Fix the underlying issue (often a malformed frontmatter block — run the CLI's validate subcommand) before relying on workspace state."
fi
rm -f "/tmp/coach-digest-err.$$"

msg="# Workspace Digest (computed on session start)"$'\n\n'
msg+="Computed by the plugin query CLI from workspace frontmatter. Treat as"$'\n'
msg+="already-read."$'\n\n'
msg+="---"$'\n\n'
msg+="${digest}"

emit_context SessionStart "$msg"
