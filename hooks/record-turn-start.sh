#!/usr/bin/env bash
# UserPromptSubmit hook: mark the start of the turn for
# enforce-changed-files.sh, which checks the workspace files changed after
# it. Creates or touches the session's stamp file (turn_stamp in lib.sh):
# its mtime is the turn start. Silent.

set -e

# shellcheck source=hooks/lib.sh
. "$(dirname "$0")/lib.sh"

python3_runs || emit_continue
# /coach:onboard creates the workspace in its first turn, so a folder bound
# to the plugin gets a stamp too.
in_workspace || plugin_bound || emit_continue

input=$(cat || true)
stamp=$(turn_stamp) || emit_continue
mkdir -p "$(dirname "$stamp")"
# Stamps of ended sessions are not removed at their end; prune old ones.
find "$(dirname "$stamp")" -type f -mtime +7 -delete 2>/dev/null || true
rm -f "${stamp}.blocked"
touch "$stamp"

emit_continue
