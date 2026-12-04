#!/usr/bin/env bash
# SessionStart hook: compare the workspace's .workspace-version with the
# plugin's templates/workspace/.workspace-version. Silent when they match.
# Lists the pending migration guides when the workspace is behind, flags gaps
# in that range, and warns when the version is missing, not an integer, or
# ahead of the plugin.

set -e

# shellcheck source=hooks/lib.sh
. "$(dirname "$0")/lib.sh"

python3_runs || emit_continue
in_workspace || emit_continue

if skipped_by_dev_mode; then
  emit_context SessionStart "${DEV_MODE_NOTICE}"
fi

target=$(tr -d '[:space:]' < "${PLUGIN_ROOT}/templates/workspace/.workspace-version")

# Read the workspace version. Refuse to guess in any of these cases:
#   - file missing        → most likely deleted from a current workspace
#   - file empty          → same
#   - non-integer garbage → malformed
# A guessed version that is too low would walk a current user through
# migrations the workspace already has, which is destructive. Make Claude
# help the user determine the real version instead.
WORKSPACE_VERSION_FILE="${WORKSPACE}/.workspace-version"
unreadable_reason=""
if [ ! -f "${WORKSPACE_VERSION_FILE}" ]; then
  unreadable_reason="The file does not exist."
else
  raw=$(tr -d '[:space:]' < "${WORKSPACE_VERSION_FILE}" || true)
  if [ -z "$raw" ]; then
    unreadable_reason="The file is empty."
  elif [[ "$raw" =~ ^[0-9]+$ ]]; then
    current="$raw"
  else
    unreadable_reason="The file contains non-integer content: ${raw}"
  fi
fi

if [ -n "$unreadable_reason" ]; then
  msg="⚠️  Workspace version cannot be determined."$'\n\n'
  msg+="File:   ${WORKSPACE_VERSION_FILE}"$'\n'
  msg+="Reason: ${unreadable_reason}"$'\n\n'
  msg+="The file should contain a single non-negative integer naming the"$'\n'
  msg+="workspace's schema version. Without it, the hook cannot determine"$'\n'
  msg+="which migrations (if any) apply, so it will not suggest any."$'\n\n'
  msg+="Do not proceed with normal coaching, and do NOT guess a version. A"$'\n'
  msg+="guess that is too low walks the user through migrations on what"$'\n'
  msg+="may already be a current workspace. Help the user find the correct"$'\n'
  msg+="version: check the git history of .workspace-version, inspect the"$'\n'
  msg+="workspace for schema markers from the guides in"$'\n'
  msg+="${PLUGIN_ROOT}/migrations/, or ask the user. Version 1 is the first"$'\n'
  msg+="version. A workspace that has the markers of no guide is at version 1."$'\n'
  msg+="Write the correct integer to the file before you continue."
  emit_context SessionStart "$msg"
fi

# Workspace at the expected version: silent.
if [ "$current" -eq "$target" ]; then
  emit_continue
fi

# Workspace ahead of the plugin: warn, no migration action.
if [ "$current" -gt "$target" ]; then
  msg="⚠️  Workspace is ahead of the installed plugin."$'\n\n'
  msg+="Workspace .workspace-version: ${current}"$'\n'
  msg+="Plugin expected version:      ${target}"$'\n\n'
  msg+="This usually means the plugin was downgraded, or the workspace was"$'\n'
  msg+="edited by a newer plugin elsewhere. Tell the user, suggest updating the"$'\n'
  msg+="plugin (\`claude plugin update coach@zato-marketplace --scope project\`"$'\n'
  msg+="from a shell in the workspace, then \`/reload-plugins\`; a local clone"$'\n'
  msg+="pulls its repo instead), and avoid running commands that may rely on"$'\n'
  msg+="schema features the current plugin doesn't know about until this is"$'\n'
  msg+="resolved."
  emit_context SessionStart "$msg"
fi

# Collect pending migrations: NNN_*.md where current < N <= target.
pending=()
found_versions=()
shopt -s nullglob
for f in "${PLUGIN_ROOT}/migrations/"[0-9][0-9][0-9]_*.md; do
  base=$(basename "$f")
  n=$((10#${base:0:3}))
  if [ "$n" -gt "$current" ] && [ "$n" -le "$target" ]; then
    pending+=("$n|$f")
    found_versions+=("$n")
  fi
done
shopt -u nullglob

# Sorted via a read loop rather than mapfile: hooks run on user machines,
# and stock macOS bash is 3.2 (no mapfile).
sorted_pending=()
if [ "${#pending[@]}" -gt 0 ]; then
  while IFS= read -r line; do
    sorted_pending+=("$line")
  done < <(printf '%s\n' "${pending[@]}" | sort -t'|' -k1,1n)
fi

# Detect gaps: every integer in (current, target] should have a migration file.
gaps=()
i=$((current + 1))
while [ "$i" -le "$target" ]; do
  found=0
  for v in "${found_versions[@]}"; do
    if [ "$v" -eq "$i" ]; then
      found=1
      break
    fi
  done
  if [ "$found" -eq 0 ]; then
    gaps+=("$i")
  fi
  i=$((i + 1))
done

msg="⚠️  Workspace schema migration required."$'\n\n'
msg+="Workspace .workspace-version: ${current}"$'\n'
msg+="Plugin expected version:      ${target}"$'\n\n'

if [ "${#sorted_pending[@]}" -eq 0 ]; then
  msg+="No migration files were found between v${current} and v${target} in"$'\n'
  msg+="${PLUGIN_ROOT}/migrations/. Tell the user, and do not proceed with"$'\n'
  msg+="normal coaching until this is resolved."
else
  msg+="Apply the following migration(s) sequentially, one at a time. After"$'\n'
  msg+="each migration, update the workspace's .workspace-version file to that"$'\n'
  msg+="migration's number before moving on to the next."$'\n\n'
  for entry in "${sorted_pending[@]}"; do
    n="${entry%%|*}"
    f="${entry#*|}"
    msg+="  v${n} → ${f}"$'\n'
  done
  if [ "${#gaps[@]}" -gt 0 ]; then
    msg+=$'\n'"⚠️  Gap detected in migration sequence. Expected migration file(s)"$'\n'
    msg+="for version(s) ${gaps[*]} were not found in ${PLUGIN_ROOT}/migrations/."$'\n'
    msg+="Proceeding with what's present, but flag this to the user: the"$'\n'
    msg+="missing migrations may indicate a plugin packaging issue or an"$'\n'
    msg+="incomplete migrations directory."$'\n'
  fi
  msg+=$'\n'"Read each migration file fully, walk the user through the steps,"$'\n'
  msg+="and resume normal coaching only once .workspace-version equals ${target}."
fi

emit_context SessionStart "$msg"
