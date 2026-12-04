---
name: add-connector
description: Connect training platforms to a workspace through a Claude-native connector, a library connector or another MCP server. Configures the connection, secrets, and Platform Integration.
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
  an API key or follows the cookie or OAuth steps in the body. Follow the body, put the `env-vars` in `.env` (Secrets, below) and
  merge its `## .mcp.json block` keyed by `mcp-key`.
- **Another MCP server.** A community project (for example on GitHub) or
  the provider's own server, remote by URL or local by command. Its docs
  give the entry. A remote server takes a key in its entry (for example a
  header that references `${NAME}`) or a sign-in through `/mcp` after the
  restart; the sign-in works when the provider supports it for Claude
  Code. Put each secret in `.env` (Secrets, below) and reference it as
  `${NAME}` in the entry.
- **Nothing.** Tell the user. The platform ends here, with no row: steps 4
  and 5 do not run for it. A platform with only an API can get a script in
  `toolbox/`
  (`${CLAUDE_PLUGIN_ROOT}/skills/workspace-management/references/projects.md`).

**Secrets.** A secret goes in `.env` at the workspace root, one
`export NAME="value"` line each. The workspace `.gitignore` keeps `.env`
out of git. Create the file if it is missing; replace an existing line for
the same name. Ask with `AskUserQuestion` (header: "API key"):

- **Add it yourself** (recommended): give the full path of `.env` and the
  line with a placeholder value; the user adds it. The key stays out of
  the chat.
- **Tell me the key**: write the line for the user. The key then appears in
  the conversation.

If the user prefers another store, for example the `env` block of
`.claude/settings.local.json`, use it.

### 4. Update Platform Integration

Fill in Platform Integration in `context/instructions.md`
(`${CLAUDE_PLUGIN_ROOT}/skills/workspace-management/references/context.md`,
Platform Integration). Two library connectors with the same `category`
are a hint that they need cross-platform rules.

### 5. Verify and wrap up

New tools load at the next session start; a server that needs sign-in
loads after the user signs in through `/mcp`. If the tools are not
available yet, tell the user so (relaunch with `source .env && claude` if
a new secret was added). If they are available, verify each new platform
now: for a library connector, run its `## Verify`; for the other ways,
call one read-only tool. Then demonstrate the connection with a quick
coaching insight on a recent session.

When the user set up another MCP server, tell them that they can add it to
the library: `${CLAUDE_PLUGIN_ROOT}/platform-connectors/README.md` and a
pull request to the plugin repository.
