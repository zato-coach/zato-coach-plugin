#!/usr/bin/env bash
# SessionStart hook: inject the always-loaded set: the plugin's
# agent-instructions.md, then every context/*.md file of the workspace, in
# full. The token ${CLAUDE_PLUGIN_ROOT} in agent-instructions.md becomes the
# plugin path, as Claude Code does for skills. The context/ folder is
# globbed, so a file the user adds loads in the next session. In a folder
# that binds the plugin but holds no workspace yet, inject only the
# instruction to tell the user to type /coach:onboard.

set -e

# shellcheck source=hooks/lib.sh
. "$(dirname "$0")/lib.sh"

python3_runs || emit_continue
in_workspace || plugin_bound || emit_continue
if skipped_by_dev_mode; then
  emit_context SessionStart "${DEV_MODE_NOTICE}"
fi

if ! in_workspace; then
  msg="# No coaching workspace here yet"$'\n\n'
  msg+="The coach plugin is bound to this folder, but the folder holds no"$'\n'
  msg+="workspace (no context/profile.md). Tell the user to type"$'\n'
  msg+="/coach:onboard to set it up; you cannot start it yourself. If the user"$'\n'
  msg+="opens with a question, answer it briefly first, then tell them."$'\n'
  msg+="Do not look for context files."$'\n'
  emit_context SessionStart "$msg"
fi

msg=""

# shellcheck disable=SC2016  # ${CLAUDE_PLUGIN_ROOT} is a literal token here
msg+="$(python3 -c '
import sys
text = open(sys.argv[1], encoding="utf-8").read()
print(text.replace("${CLAUDE_PLUGIN_ROOT}", sys.argv[2]), end="")
' "${PLUGIN_ROOT}/agent-instructions.md" "${PLUGIN_ROOT}")"
msg+=$'\n\n---\n\n'

msg+="# Workspace Context (loaded on session start)"$'\n\n'
msg+="Below are the contents of every always-loaded context/*.md file."$'\n'
msg+="Treat them as already-read; do not re-read unless you need a fresh"$'\n'
msg+="copy after edits. On-demand material (coaching-sessions/, dossiers/,"$'\n'
msg+="records/, studies/, dashboards/, toolbox/) is NOT preloaded: query or read"$'\n'
msg+="it when the conversation calls for it."$'\n\n'
msg+="---"$'\n\n'

shopt -s nullglob
for f in "${WORKSPACE}/context/"*.md; do
  relpath="context/$(basename "$f")"
  msg+="## ${relpath}"$'\n\n'
  msg+="$(cat "$f")"
  msg+=$'\n\n---\n\n'
done
shopt -u nullglob

emit_context SessionStart "$msg"
