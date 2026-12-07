# Platform Connectors

Per-platform onboarding docs. Each connector is a folder that
`/coach:onboard` and `/coach:add-connector` discover and follow. To add
support for a new platform, add one folder. No command changes.

The library is optional. Any MCP server or Claude-native connector works
without a connector doc: see
[Your platforms](../docs/user-guide.md#your-platforms) in the user guide.

Skill-library items in `templates/skill-library/` are copied into the
workspace. Connector docs are not: the coach reads them from the plugin
during setup.

## Layout

```
platform-connectors/
  README.md              ← this file
  _template/connector.md ← scaffold for a new connector
  {slug}/connector.md    ← one folder per platform
```

The slug is the platform's `mcp-key` (the key under `mcpServers` in
`.mcp.json`), for example `hevy`, `intervals-icu`, `trainingpeaks`.

## Connector packages

Each connector is an MCP server that Claude Code starts on your machine from
the workspace `.mcp.json`. The servers are open-source packages outside this
repository, downloaded on first use:

| Connector | Package | Source |
|---|---|---|
| Garmin Connect | [`garmin-personal-mcp`](https://pypi.org/project/garmin-personal-mcp/) | PyPI |
| Hevy | [`hevy-mcp`](https://www.npmjs.com/package/hevy-mcp) | npm |
| Intervals.icu | [`intervals-kit`](https://pypi.org/project/intervals-kit/) | PyPI |
| TrainingPeaks | [`trainingpeaks-mcp`](https://github.com/JamsusMaximus/trainingpeaks-mcp) | GitHub |

Review them as you would any software you install.

## Frontmatter Schema

Every `connector.md` carries operational metadata in frontmatter. It holds
only **stable** facts, which do not change when the MCP server gets new
features. In particular there is **no capability list**: what a server can do
drifts over time, and the onboarding flow asks the user what they actually
use rather than trusting a static table.

```yaml
---
name: Human-readable platform name
description: One-line summary, shown in the platform-selection menu
auth: api-key | cookie | oauth | none   # how the connector authenticates
requires: [node]                         # runtime prerequisites: node | uv
category: endurance                      # free-form token, for example endurance, strength, nutrition
env-vars: [VAR_NAME, ...]                # keys the server reads from .env ([] if none)
mcp-key: slug                            # key merged into .mcp.json mcpServers
---
```

- `auth` tells the coach how to authenticate: an API key, the cookie or
  OAuth steps in the body, or no credential step for `none`.
- `requires` names the runtime the server needs. The coach checks it before
  setup (`npx` for `node`, `uvx` for `uv`).
- `env-vars` names the keys that the user enters in `.env` (Keys, below).
- `category` is a free-form token for the domain the platform covers, not an
  enum; pick an existing token when one fits, or make up a new one. Two
  connected platforms with the same category are a hint that they need
  cross-platform rules.
- `mcp-key` ties the doc to its `.mcp.json` block and names the folder.

## Body

After the frontmatter, the body is free-form markdown that the coach reads and
follows for this platform. It should contain, in order:

1. **Setup guidance:** the platform-specific credential steps: which key or
   cookie, where the user gets it, the `.env` lines; for cookie or OAuth
   auth, the auth steps. Platform facts the user needs, for example what
   the connector cannot do. Keys (below) defines the key store.
   `/coach:add-connector` owns the runtime check, opening `.env` for the
   user, the restart note and the coaching insight.
2. **`## Verify`:** a read-only smoke test that the coach runs after
   setup.
3. **A fenced `json` block** under a `## .mcp.json block` heading containing
   exactly this connector's entry: the object that goes under `mcpServers`,
   keyed by `mcp-key`. The flow merges this verbatim into the workspace
   `.mcp.json`. This is the single source of truth for the server command; the
   workspace template ships an empty `{ "mcpServers": {} }`.

## Keys

The keys of all connectors live in one file: `.env` at the workspace root,
one `NAME=value` line each. `.gitignore` keeps `.env*` out of git.

A server that needs keys loads `.env` itself when it starts. Its entry
runs the server command through `sh`. It holds no `${...}` placeholder and
no `env` block for keys:

```json
"intervals-icu": {
  "command": "sh",
  "args": ["-c", "set -a; . ./.env; set +a; exec uvx intervals-kit"]
}
```

- `set -a` exports every variable that `.env` sets, so a line needs no
  `export`.
- `sh` reads `.env` as shell code: put a value with spaces or `$` in
  single quotes (`NAME='value'`).
- `./.env` is relative: Claude Code starts the server in the workspace
  folder.

A server without keys keeps its plain command (TrainingPeaks).

## Adding a New Connector

1. Copy `_template/connector.md` to `{new-slug}/connector.md`.
2. Fill in the frontmatter and body, including the `.mcp.json block`.
3. Open a pull request to the plugin repository
   ([CONTRIBUTING.md](../CONTRIBUTING.md)).
