---
name: Platform Name
description: One-line summary shown in the platform-selection menu
auth: api-key            # api-key | cookie | oauth | none
requires: [node]         # node | uv: runtime prerequisites
category: endurance      # free-form token, e.g. endurance, strength, nutrition
env-vars: [PLATFORM_API_KEY]   # keys the server reads from .env; [] if none
mcp-key: platform-slug   # key under mcpServers in .mcp.json; also the folder name
---

# {Platform Name} connector

Replace this body with the platform-specific content
(`platform-connectors/README.md`, Body).

## Setup

- For an API key: which key, where the user gets it (the steps on the
  platform's site), and the `.env` lines with the variable names.
- For cookie or OAuth auth: the exact auth commands and what the user must
  do first (for example be logged in to the web app).
- Platform facts the user needs, for example what the connector cannot do.

## Verify

Name a read-only check that confirms the connection, for example fetching
the most recent activity.

## .mcp.json block

This connector's entry, merged verbatim under `mcpServers` (keyed by
`mcp-key`). A server with keys loads `.env` itself
(`platform-connectors/README.md`, Keys):

```json
"platform-slug": {
  "command": "sh",
  "args": ["-c", "set -a; . ./.env; set +a; exec uvx example-mcp"]
}
```
