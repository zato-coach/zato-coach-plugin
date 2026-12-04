#!/usr/bin/env bash
# Stop hook: block the end of the turn when a file the turn changed breaks
# the blocking rules, whatever tool wrote it (Write, Edit, Bash, a script).
# The changed files are the ones newer than the stamp of
# record-turn-start.sh; the CLI checks them (validate --changed-since). The
# coach gets one chance to fix: when this hook already blocked the turn, the
# remaining violations go to the user instead. Other Stop hooks also set
# stop_hook_active, so the hook tracks its own block in ${stamp}.blocked.

set -e

# shellcheck source=hooks/lib.sh
. "$(dirname "$0")/lib.sh"

python3_runs || emit_continue
in_workspace || emit_continue

input=$(cat || true)
stamp=$(turn_stamp) || emit_continue
[ -f "$stamp" ] || emit_continue

# Path pre-filter: the folders of TURN_CHECK_DIRS in the CLI, so a turn
# without changed .md files there does not start the CLI.
changed=$(find "${WORKSPACE}/coaching-sessions" "${WORKSPACE}/dossiers" \
  "${WORKSPACE}/records" "${WORKSPACE}/pins" "${WORKSPACE}/context" \
  -name '*.md' -newer "$stamp" -print -quit 2>/dev/null || true)
[ -n "$changed" ] || emit_continue

if skipped_by_dev_mode; then
  emit_warn "${DEV_MODE_NOTICE}: the files changed in this turn are not checked"
fi

uv_found || emit_continue

level=0
violations=$(coach_cli validate --changed-since "$stamp" 2>/dev/null) || level=$?

# Block only on level 2 with the violations printed. uv itself also exits 2
# when it cannot run the CLI; then the turn ends.
{ [ "$level" -eq 2 ] && [ -n "$violations" ]; } || emit_continue

if [ -f "${stamp}.blocked" ]; then
  msg="⚠ Files changed in this turn still break the workspace rules:"$'\n\n'
  msg+="${violations}"$'\n\n'
  msg+="The next session-start digest lists them again."
  emit_warn "$msg"
fi

reason="Files changed in this turn break the workspace rules:"$'\n\n'
reason+="${violations}"$'\n\n'
reason+="Fix them now, then end the turn. This check covers every write, also "
reason+="through Bash or a script. The doc schema is in "
reason+="${PLUGIN_ROOT}/skills/workspace-management/SKILL.md. Keep the user's "
reason+="data: move an unknown key into the body, do not delete it. Over the "
reason+="context/ hard limit: shorten context/ or move detail into a dossier, "
reason+="and tell the user what you changed."

touch "${stamp}.blocked"
emit_block "$reason"
