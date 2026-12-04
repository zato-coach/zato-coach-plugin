---
name: TrainingPeaks
description: Endurance platform. Structured workouts, Fitness/Fatigue/Form, full calendar, power & HR zones
auth: cookie
requires: [uv]
category: endurance
env-vars: []
mcp-key: trainingpeaks
---

# TrainingPeaks connector

Cookie-based auth, **different from API keys**. Endurance (swim/bike/run)
tracking, planning, and analysis. Wellness data: HRV, sleep, weight, logged
with `tp_log_metrics`.

## Setup

- Explain: TrainingPeaks doesn't issue API keys to individuals. Instead,
  the MCP server reuses your existing browser session cookie. The cookie is
  encrypted and stored in your OS keyring (macOS Keychain / Windows
  Credential Manager / Linux Secret Service), **never** in the workspace.
  With manual paste, the cookie passes through the chat. Auto-extract and
  the self-guided terminal commands keep it out. The MCP server exchanges
  it for short-lived OAuth tokens at runtime. No secret lives in `.env`.
- **Prerequisite**: the user must be logged in to
  [app.trainingpeaks.com](https://app.trainingpeaks.com) in a regular browser
  (Chrome, Firefox, Safari, or Edge).

- **Authentication mode**: use `AskUserQuestion` (header: "TP auth"):
  - **Auto-extract from browser**: fastest; reads the cookie from the
    logged-in browser session in one command.
  - **Paste cookie manually**: fallback if auto-extract fails or the user
    prefers full control. The cookie passes through the chat.
  - **Paste in my own terminal**: the user runs `tp-mcp auth` in their own
    terminal and pastes the cookie there, so it stays out of the chat. Follow
    the Self-guided section.

### Auto-extract path

1. Ask which browser they use via `AskUserQuestion` (header: "Browser"):
   Chrome, Firefox, Safari (macOS only), Edge, or "Try all" (auto). **Note**:
   Safari has been known to fail cookie extraction on macOS even when logged in.
   If they pick Safari, mention this up front and suggest Chrome, Firefox, or
   Edge if available: it saves a fallback round-trip.
2. **Warn before running**: "Your OS may show a permission prompt asking to
   read browser cookies. On macOS this is a Keychain or Full Disk Access dialog, on Linux
   GNOME/KDE it's a Secret Service prompt. This is expected: browser cookies are
   encrypted at rest and your OS requires permission to decrypt them. Approve it
   to continue. The cookie is then re-encrypted and stored in your OS keyring;
   Claude never sees the value."
3. Run via Bash (substitute `<browser>` with `chrome`, `firefox`, `safari`,
   `edge`, or `auto`):
   ```bash
   uvx --from "git+https://github.com/JamsusMaximus/trainingpeaks-mcp[browser]" tp-mcp auth --from-browser <browser>
   ```
   (The `[browser]` extra installs the cookie-extraction dependency. Only
   this command needs it, not `serve`.)
4. On success the command prints a confirmation. If it fails (locked keychain,
   no browser cookies found, browser not supported on this OS), fall back to
   manual paste: explain why and continue.

### Manual paste path

1. Walk them through DevTools:
   - Log into [app.trainingpeaks.com](https://app.trainingpeaks.com)
   - Open DevTools (`F12` or `Cmd+Option+I` on macOS)
   - Go to the **Application** tab → **Cookies** → `app.trainingpeaks.com`
   - Find the cookie named `Production_tpAuth` and copy its value
2. Collect the cookie via `AskUserQuestion` (use the auto-added free-text
   option; header: "Cookie"). Tell the user up front: the pasted value is part
   of the conversation, so it goes to the model provider like any chat message.
   `tp-mcp auth` then stores it in the OS keyring. It is not written to any
   workspace file.
3. Pipe the value into `tp-mcp auth` via Bash:
   ```bash
   printf '%s\n' '<cookie value>' | uvx --from git+https://github.com/JamsusMaximus/trainingpeaks-mcp tp-mcp auth
   ```
   Cookie values are URL-encoded, so single-quote wrapping is safe. The cookie
   does not appear in shell history when run via the Bash tool, since each
   invocation runs in a fresh shell.

### Self-guided

Point them at the auth commands they can run from any terminal. Neither
command passes the cookie through the chat.

- Read the cookie from the browser:
  ```bash
  uvx --from "git+https://github.com/JamsusMaximus/trainingpeaks-mcp[browser]" tp-mcp auth --from-browser auto
  ```
- Paste the cookie by hand (copy `Production_tpAuth` as in the manual paste
  path, then paste it when the command prompts for it):
  ```bash
  uvx --from git+https://github.com/JamsusMaximus/trainingpeaks-mcp tp-mcp auth
  ```

<https://github.com/JamsusMaximus/trainingpeaks-mcp> has more detail.

## Verify

Call `tp_auth_status` first. If authenticated, fetch the workouts of the
last 7 days with `tp_get_workouts`. If `tp_auth_status` reports not
authenticated, the auth step did not take: re-run the auth flow above.

## .mcp.json block

```json
"trainingpeaks": {
  "command": "uvx",
  "args": [
    "--from",
    "git+https://github.com/JamsusMaximus/trainingpeaks-mcp",
    "tp-mcp",
    "serve"
  ]
}
```
