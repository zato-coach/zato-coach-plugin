# shellcheck shell=bash
# Shared code of the hook scripts. Every hook sources this file. Nothing here
# runs python3 at source time: check-prerequisites.sh sources this file and
# must work without python3.

# The plugin root is the folder above hooks/.
PLUGIN_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# The workspace is the folder the session started in. Claude Code runs hooks
# in the Bash tool's current folder, which the coach can move into a
# subfolder with cd.
WORKSPACE="${CLAUDE_PROJECT_DIR:-${PWD}}"
SCRIPT_NAME="$(basename "$0")"
# shellcheck disable=SC2034
DEV_MODE_NOTICE="⚠ Hook '${SCRIPT_NAME}' skipped via .coach-dev-mode (plugin dev mode)"

# Silent output. On PreToolUse it lets the normal permission flow proceed: it
# is not permissionDecision allow, which would suppress the user's prompt.
emit_continue() {
  printf '{"continue": true}\n'
  exit 0
}

# emit_context EVENT MSG: add MSG to the session as additionalContext of
# the hook event EVENT.
emit_context() {
  python3 -c '
import json, sys
print(json.dumps({
    "continue": True,
    "hookSpecificOutput": {
        "hookEventName": sys.argv[1],
        "additionalContext": sys.stdin.read(),
    },
}))
' "$1" <<<"$2"
  exit 0
}

# emit_warn MSG: let the tool call proceed and show MSG to the user.
# systemMessage is a top-level field, so it does not touch the permission
# decision.
emit_warn() {
  python3 -c '
import json, sys
print(json.dumps({"continue": True, "systemMessage": sys.stdin.read()}))
' <<<"$1"
  exit 0
}

# emit_deny REASON: deny the PreToolUse tool call; Claude gets REASON.
emit_deny() {
  python3 -c '
import json, sys
print(json.dumps({
    "hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": sys.stdin.read(),
    },
}))
' <<<"$1"
  exit 0
}

# emit_block REASON: block the Stop; Claude gets REASON and goes on with the
# turn.
emit_block() {
  python3 -c '
import json, sys
print(json.dumps({"decision": "block", "reason": sys.stdin.read()}))
' <<<"$1"
  exit 0
}

# Run python3 instead of looking it up: stock macOS has a /usr/bin/python3
# stub that fails until the Command Line Tools are installed.
python3_runs() {
  python3 -c '' >/dev/null 2>&1
}

# A coach workspace is a folder with context/profile.md.
in_workspace() {
  [ -f "${WORKSPACE}/context/profile.md" ]
}

# The folder's .claude/settings.json enables coach@zato-marketplace. A grep
# over the file with its line breaks removed, not a JSON parser, so that it
# works without python3. It matches the key anywhere after "enabledPlugins",
# so a key set to true in a later object also matches.
plugin_bound() {
  local settings="${WORKSPACE}/.claude/settings.json"
  [ -f "${settings}" ] && tr -d '\n\r' <"${settings}" \
    | grep -qE '"enabledPlugins".*"coach@zato-marketplace"[[:space:]]*:[[:space:]]*true'
}

# uv is on PATH, so the query CLI can run.
uv_found() {
  command -v uv >/dev/null 2>&1
}

# .coach-dev-mode lists this hook as false (format: templates/.coach-dev-mode).
# The caller tells the session that it skipped, so a bypassed hook is never
# silent.
skipped_by_dev_mode() {
  [ -f "${WORKSPACE}/.coach-dev-mode" ] \
    && sed 's/#.*//; s/[[:space:]]//g' "${WORKSPACE}/.coach-dev-mode" \
       | grep -qxF "${SCRIPT_NAME}=false"
}

# The start of the Write|Edit hooks: exit silently unless python3 runs and
# the payload names a file inside the coach workspace. Sets $input (the
# payload), $file_path (absolute, as Claude Code sends it) and $rel (relative
# to the workspace).
# shellcheck disable=SC2034  # the hooks read $rel
read_write_target() {
  python3_runs || emit_continue
  input=$(cat || true)
  file_path=$(python3 -c '
import json, sys
try:
    print(json.load(sys.stdin).get("tool_input", {}).get("file_path", ""))
except Exception:
    pass
' <<<"$input")
  in_workspace || emit_continue
  case "$file_path" in
    "${WORKSPACE}"/*) rel="${file_path#"${WORKSPACE}"/}" ;;
    *) emit_continue ;;
  esac
}

# coach_cli ARGS: run the query CLI on the workspace.
coach_cli() {
  uv run --quiet "${PLUGIN_ROOT}/scripts/coach_cli.py" --workspace "${WORKSPACE}" "$@"
}

# turn_stamp: the path of the file whose mtime marks the start of the
# session's current turn. record-turn-start.sh writes it,
# enforce-changed-files.sh reads it. It lives in the plugin data folder,
# outside the workspace. Fails when the payload in $input has no session_id.
turn_stamp() {
  local id
  id=$(python3 -c '
import json, sys
try:
    print(json.load(sys.stdin).get("session_id", ""))
except Exception:
    pass
' <<<"$input")
  id=${id//[^A-Za-z0-9_-]/-}
  [ -n "$id" ] || return 1
  printf '%s/turn-start/%s\n' "${CLAUDE_PLUGIN_DATA:-${TMPDIR:-/tmp}/coach-plugin}" "$id"
}
