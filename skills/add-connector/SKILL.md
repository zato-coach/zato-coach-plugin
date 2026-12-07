---
name: add-connector
description: Connect training platforms to a workspace through a Claude-native connector, a library connector or another MCP server. Configures the connection, keys, and Platform Integration.
disable-model-invocation: true
---

# /coach:add-connector $ARGUMENTS

Connect the platforms the user trains with to the workspace.

$ARGUMENTS: optional, a platform name.

## Steps

### 1. Find what is connected

A platform has a connection when it has a key under `mcpServers` in the
workspace `.mcp.json` or tools of an MCP server in this session (a
Claude-native connector, a user- or local-scope server). Consider only
servers that give training, health or calendar data: a mail or notes
connector is not a platform. A platform is done when it has a connection
and a row in the capability table of `context/instructions.md`.

The library connectors are
`${CLAUDE_PLUGIN_ROOT}/platform-connectors/*/connector.md` (ignore
`_template/`). Read their frontmatter.

### 2. Pick the platforms

If `$ARGUMENTS` names a platform, use it. Otherwise ask which platforms the
user trains with: `AskUserQuestion` (header: "Platforms",
`multiSelect: true`). The options are the platforms that are not done,
library connectors first (label = `name`, description = `description`).
`AskUserQuestion` takes at most four options: name further platforms that
are not done in the question text. The user can name any other platform as
free text.

Run steps 3 and 4 for each platform the user picks.

### 3. Choose the way and set it up

A platform that already has a connection skips this step. Check with the
user which ways exist for this platform. The user picks one. A library
connector and another MCP server merge into `.mcp.json`; do not overwrite,
keep every entry that is already there.

- **Claude-native connector.** The user enables it in their Claude account
  (claude.ai, Settings, Connectors). It needs no `.mcp.json` entry. Its
  tools appear as `mcp__claude_ai_{Name}__*`. It loads only in a session
  logged in with a claude.ai account, not in a session that authenticates
  with `CLAUDE_CODE_OAUTH_TOKEN` (from `claude setup-token`). For such a
  session, use another way.
- **Library connector.** One of the `connector.md` files from step 1.
  Check the runtime in `requires` (`npx` for `node`, `uvx` for `uv`) and
  offer to help install a missing one. `auth` says whether the user gets
  an API key or follows the cookie or OAuth steps in the body. Follow the
  body, let the user enter the `env-vars` in `.env` (Keys, below) and
  merge its `## .mcp.json block` keyed by `mcp-key`.
- **Another MCP server.** A community project (for example on GitHub) or
  the provider's own server, remote by URL or local by command. Its docs
  give the entry. A local server that needs keys uses the form in
  `${CLAUDE_PLUGIN_ROOT}/platform-connectors/README.md` (Keys). A remote
  server takes a sign-in through `/mcp` after the restart. If the provider
  has no sign-in for Claude Code, use another way.
- **Nothing.** Tell the user. The platform ends here, with no row: steps 4
  and 5 do not run for it. A platform with only an API can get a script in
  `toolbox/`
  (`${CLAUDE_PLUGIN_ROOT}/skills/workspace-management/references/projects.md`).

**Keys.** A key goes in `.env` at the workspace root. Never read or print
`.env`. Ask with `AskUserQuestion` (header: "Key"):

- **Add it yourself** (recommended): the user enters the key in `.env`.
  The key stays out of the chat. Steps 1 to 3 below.
- **Tell me the key**: the user types the key in the chat and you write
  the `NAME=value` line to `.env`. The key then appears in the conversation.
  Append with `printf '%s\n' 'NAME=value' >> .env`, and never print the
  line back.

For "Add it yourself":

1. If `.env` is missing, create it with one comment line that names the
   variables, never with values. `{env-vars}` is the comma-separated list
   of the connector's `env-vars` (for another server, the key names from
   its docs):
   ```bash
   [ -e .env ] || echo "# One NAME=value line per key: {env-vars}" > .env
   ```
2. Open it in the default text editor: `open -e .env` on macOS,
   `xdg-open .env` on Linux. If that fails, give the full path of `.env`.
   In the macOS Finder, Cmd+Shift+. shows hidden files.
3. Tell the user the lines to add, one `NAME=` line per key (names only,
   never values), to enter each key after its `=`, and to save the file.

### 4. Update Platform Integration

Fill in Platform Integration in `context/instructions.md`
(`${CLAUDE_PLUGIN_ROOT}/skills/workspace-management/references/context.md`,
Platform Integration). Two library connectors with the same `category`
are a hint that they need cross-platform rules.

### 5. Verify and wrap up

New tools load at the next session start; a server that needs sign-in
loads after the user signs in through `/mcp`. If the tools are not
available yet, tell the user to start a new session in the workspace
folder. A server reads `.env` when it starts: after a key changes,
reconnect it in `/mcp` or start a new session. If the tools are available,
verify each new platform now: for a library connector, run its
`## Verify`; for the other ways, call one read-only tool. Then demonstrate
the connection with a quick coaching insight on a recent session.

When the user set up another MCP server, tell them that they can add it to
the library: `${CLAUDE_PLUGIN_ROOT}/platform-connectors/README.md` and a
pull request to the plugin repository.
