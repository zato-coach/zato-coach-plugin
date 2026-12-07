# Migration 002: connectors load their keys from .env

- **From**: workspace-version 1
- **To**: workspace-version 2
- **Plugin version**: 0.2.3
- **Date**: 2026-12-06

## Summary

Connector entries in `.mcp.json` passed keys as `${NAME}`. Claude Code
fills these in from the environment that starts it, so the user had to
load `.env` into the shell before `claude`. The desktop app has no such
step, and the keys did not reach the servers.

A connector that needs keys now loads `.env` itself when it starts. The
user starts a session with plain `claude` or a new session in the desktop
app, and no longer loads `.env` into the shell first. `.env` lines need
no `export`: one `NAME=value` line each. Lines with `export` still work.

`.gitignore` now covers `.env*`, so copies such as `.env.old` stay out of
git too.

## Workspace Impact

- `.mcp.json` → each entry that passes keys as `${NAME}` in `env` runs its
  command through `sh` and loads `.env` (only with the user's consent).
- `.env` → holds the keys of the changed entries.
- `.gitignore` → ignores `.env*`.
- Tracked files that match `.env*` → untracked, kept on disk (only with the
  user's consent).
- `.workspace-version` → `2`.

## Steps

Execute from the workspace root. Never read or print `.env`.

### Step 1: Rewrite the connector entries in `.mcp.json`

The script lists the entries it changes and the ones it cannot change.
Run it without `--apply` first:

```bash
python3 - <<'PYEOF'
import json, pathlib, shlex, sys
apply = "--apply" in sys.argv
path = pathlib.Path(".mcp.json")
config = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
servers = config.get("mcpServers", {})
changed = []
for name, entry in servers.items():
    if "${" not in json.dumps(entry):
        continue
    env = entry.get("env", {})
    keys = [k for k, v in env.items() if "${" in str(v)]
    rest = {k: v for k, v in entry.items() if k not in ("command", "args", "env")}
    if ("command" not in entry or not keys or "${" in str(entry["command"])
            or any(env[k] != "${" + k + "}" for k in keys)
            or "${" in json.dumps([entry.get("args", []), rest])):
        print(f"by hand {name}")
        continue
    command = shlex.join([entry["command"], *entry.get("args", [])])
    new = {"command": "sh", "args": ["-c", f"set -a; . ./.env; set +a; exec {command}"]}
    other_env = {k: v for k, v in env.items() if k not in keys}
    if other_env:
        new["env"] = other_env
    servers[name] = new | rest
    changed.append(name)
    print(f"change {name} (keys: {', '.join(keys)}): {json.dumps(servers[name])}")
if apply and changed:
    path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    print("written")
PYEOF
```

When it prints no `change` line, go to the next step. Otherwise show the
user the entries and ask before you change them. On yes, run the same
script again with `python3 - --apply <<'PYEOF'` as the first line.

After `--apply`, name the keys of the changed entries to the user. The
servers now read them only from `.env`. Let the user check or enter them
there as `/coach:add-connector` does
(`<plugin root>/skills/add-connector/SKILL.md`, Keys): create `.env` if it
is missing, open it, and the user enters the keys. Do not copy the keys
yourself. Keys in the `env` block of `.claude/settings.local.json` move to
`.env`; the user removes them there. This prints only their names, never
the values:

```bash
python3 -c 'import json; print(*json.load(open(".claude/settings.local.json")).get("env", {}), sep="\n")' 2>/dev/null || true
```

An entry under `by hand` uses `${NAME}` in a form the script does not
change, for example in the command, a URL or a header of a remote server. Its keys
reach the server only when the variables are set in the environment that
starts Claude Code. Tell the user and help them change the entry if they
want.

### Step 2: Ignore `.env*` in `.gitignore`

```bash
grep -qxF '.env*' .gitignore 2>/dev/null || printf '\n# Keys: .env and its copies\n.env*\n' >> .gitignore
```

### Step 3: Untrack files that match `.env*`

```bash
git ls-files -ci --exclude-standard | grep -E '(^|/)\.env' || true
```

If this lists files, tell the user that git tracks them and that their
content stays in the git history. If the workspace has a remote, the user
should renew the keys in them. Ask before you untrack them. On yes, for
each listed file:

```bash
git rm --cached --quiet -- "<file>"
```

### Step 4: Bump the version

```bash
echo 2 > .workspace-version
```

## Verification

- [ ] `grep -n '\${' .mcp.json` shows no key in the `env` of a local
      server, or only entries the user kept by choice.
- [ ] `git check-ignore -q .env.old` succeeds.
- [ ] `git ls-files -ci --exclude-standard | grep -E '(^|/)\.env'` shows
      nothing, or only files the user kept by choice.
- [ ] `cat .workspace-version` shows `2`.
- [ ] If no entry is left under `by hand` or declined, tell the user to
      start the next session with plain `claude` or a new session in the
      desktop app, without loading `.env` first. Otherwise those entries
      still need their variables in the environment that starts Claude
      Code.
