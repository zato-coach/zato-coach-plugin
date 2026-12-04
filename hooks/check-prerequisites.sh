#!/usr/bin/env bash
# SessionStart hook: warn once when python3 does not run or uv is missing.
# The user gets a systemMessage that names the tool, what stops working and
# how to install it; the coach gets what it does not have. Also fires in a
# folder that binds the plugin before onboarding. It must work without
# python3, so it builds its JSON in bash.

set -e

# shellcheck source=hooks/lib.sh
. "$(dirname "$0")/lib.sh"

# JSON string of $1. Escaping runs in sed and awk, not in ${var//}: the
# backslash handling of ${var//pattern/repl} differs before bash 4.3.
json_str() {
  printf '"%s"' "$(printf '%s' "$1" | sed 's/[\\"]/\\&/g' \
    | awk 'NR > 1 { printf "\\n" } { gsub(/\t/, "\\t"); printf "%s", $0 }')"
}

# emit USER_MSG COACH_MSG: an empty USER_MSG sends nothing to the user.
emit() {
  local user_msg="$1" coach_msg="$2" user_json=""
  [ -z "$user_msg" ] || user_json=" \"systemMessage\": $(json_str "$user_msg"),"
  printf '{"continue": true,%s "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": %s}}\n' \
    "$user_json" "$(json_str "$coach_msg")"
  exit 0
}

# Without a profile, fire only where the plugin is bound and onboarding has
# not run.
in_workspace || plugin_bound || emit_continue

if skipped_by_dev_mode; then
  emit "" "${DEV_MODE_NOTICE}"
fi

python_ok=yes
python3_runs || python_ok=no
uv_ok=yes
uv_found || uv_ok=no
[ "${python_ok}${uv_ok}" = yesyes ] && emit_continue

# One line per tool: the Claude Code UI wraps the systemMessage itself.
user_msg=""
[ "${python_ok}" = yes ] || user_msg+="Zato coach: python3 is not installed. The coach starts without its instructions, your profile and its memory, and nothing checks what it writes. Install Python 3 (macOS: xcode-select --install; Linux: your package manager), then open a new terminal and start Claude Code again."$'\n'
[ "${uv_ok}" = yes ] || user_msg+="Zato coach: uv is not installed. The session digest does not load and nothing checks what the coach writes. Install uv (curl -LsSf https://astral.sh/uv/install.sh | sh), then open a new terminal and start Claude Code again."$'\n'

case "${python_ok}${uv_ok}" in
  noyes) coach_msg="⚠ python3 is not installed." ;;
  yesno) coach_msg="⚠ uv is not installed." ;;
  *) coach_msg="⚠ python3 and uv are not installed." ;;
esac
coach_msg+=" Tell the user once."$'\n'

if ! in_workspace; then
  coach_msg+="This folder holds no workspace yet. Onboarding and profile setup work"$'\n'
  coach_msg+="without these tools; the user needs them for the sessions after"$'\n'
  coach_msg+="/coach:setup-profile."$'\n'
  # load-workspace-context.sh gives the onboarding nudge, but needs python3.
  if [ "${python_ok}" = no ]; then
    coach_msg+="Tell the user to type /coach:onboard to set it up; you cannot start"$'\n'
    coach_msg+="it yourself."$'\n'
  fi
else
  if [ "${python_ok}" = no ]; then
    coach_msg+="The plugin's SessionStart hooks did not run: the coach instructions,"$'\n'
    coach_msg+="the workspace context and the workspace-version check are missing."$'\n'
    coach_msg+="Before you coach, read ${PLUGIN_ROOT}/agent-instructions.md and every"$'\n'
    coach_msg+="context/*.md file."$'\n'
    coach_msg+="In agent-instructions.md, \${CLAUDE_PLUGIN_ROOT} stands for ${PLUGIN_ROOT}."$'\n'
  else
    coach_msg+="The plugin's query CLI (scripts/coach_cli.py, run via \`uv run\`)"$'\n'
    coach_msg+="cannot run."$'\n'
  fi
  coach_msg+="The session digest did not load: read coaching-sessions/, dossiers/ and"$'\n'
  coach_msg+="records/ frontmatter directly when you need workspace state. The write-time"$'\n'
  coach_msg+="schema and size guards do not enforce: treat workspace state as"$'\n'
  coach_msg+="UNGUARDED and do not rely on schema or size enforcement."$'\n'
fi

emit "${user_msg}" "${coach_msg}"
