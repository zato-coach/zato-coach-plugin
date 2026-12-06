<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/logo/zato-lockup-dark.svg">
  <img src="assets/logo/zato-lockup-light.svg" alt="Zato" height="64">
</picture>

# Zato Coach Plugin

**Your AI health and training coach, with a memory. Made for Claude.**

[![CI](https://github.com/zato-coach/zato-coach-plugin/actions/workflows/ci.yml/badge.svg)](https://github.com/zato-coach/zato-coach-plugin/actions/workflows/ci.yml)

Zato is an AI health and training coach with a built-in knowledge and memory
system (often called a "second brain" or "LLM wiki") and a defined workspace
structure. It connects to the training, tracking, health and wellness
platforms you already use. It plans and reviews with you, and keeps what it
learns about you from one session to the next. It runs as a plugin in
[Claude Code](https://code.claude.com/docs/en/overview), in the Claude
desktop app or in a terminal.

- **It remembers.** Plans, reviews, your documents and confirmed learnings
  are kept as files. Each session starts where the last one stopped.
- **It works with your real data.** Connectors for Garmin Connect,
  Intervals.icu, TrainingPeaks and Hevy read your workouts and, where the
  platform has them, load and wellness data. Where the platform accepts
  them, the coach writes planned sessions back. These connectors are a
  starting point. The coach works with any connector, so feel free to use
  another one or find one for your platform
  ([Your platforms](docs/user-guide.md#your-platforms)).
- **You own your files.** They are plain Markdown in a folder on your
  machine. Git keeps their history on your machine (local only by
  default, no remote). You can open them as an
  [Obsidian](https://obsidian.md) vault.
- **Any sport, any goal.** Endurance, strength, rehab, longevity or general
  fitness. Optionally, add a training philosophy (Norwegian threshold,
  race-based paces, concurrent strength and endurance, Longevity Protocol,
  ...) as a skill and the coach follows it in every session.

To see a workspace in use, look around the
[demo workspace](https://github.com/zato-coach/zato-coach-demo-workspace)
of an invented athlete before you set up your own.

<!-- Demo GIF: a first coaching session in the demo workspace. -->

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/diagrams/coach-architecture-dark.svg">
  <img src="assets/diagrams/coach-architecture-light.svg" alt="The four parts: you chat with the coach through an interface, Claude Code in a terminal or Obsidian with Claudian; the coach runs on your machine with the plugin and its subagents; it reads and writes your workspace folder and reaches external platforms on demand.">
</picture>

## Requirements

- **macOS, Linux, or Windows with [WSL](https://learn.microsoft.com/windows/wsl/install).**
- **[Claude Code](https://code.claude.com/docs/en/setup)** in a terminal,
  or the Claude desktop app (macOS, Windows), and an account that can use
  Claude Code.
- **The latest Opus or Fable model**, at medium effort or higher. The advice
  of the coach is only as good as the model: a higher effort or the larger
  model gives better results.
- **[`uv`](https://docs.astral.sh/uv/)**: `curl -LsSf https://astral.sh/uv/install.sh | sh`
  or `brew install uv`.
- **`git`**, so that Claude Code can download the plugin from GitHub and the
  workspace has local version control.
- **`python3`**, for the plugin hooks. When `python3` or `uv` is missing, the
  plugin says so when a session starts.

Onboarding checks what each connector needs and helps you install it.

## Quickstart

About 5 minutes to the first coaching conversation, plus 10 to 15 minutes for
your profile. Start in the Claude desktop app or in a terminal.

Your workspace is a private folder that holds everything about you. You can
open it in Finder or Explorer at any time. `/coach:onboard` (about 5 minutes)
creates the workspace files, sets up your platform connectors and sets up git
version control (local only by default).

### Desktop app

1. In the Claude desktop app, open **Plugins** → **Add marketplace** →
   **Add from a repository** and type `zato-coach/zato-coach-plugin`. The
   marketplace then shows under **Manage marketplaces**. Make sure that the
   `coach` plugin from this marketplace is installed and active.
2. Open the **Code** tab (top left) and start a new session (**+**). Below
   the chat line, create or select an empty folder for your workspace, for
   example `my-coach`.
3. Type `/coach:onboard`. If the app does not detect it as a command, the
   plugin is not active: activate it and try again.
4. When the coach asks you to restart, start a new session in the same
   folder, or click reload (circular arrow) in the connectors panel on the
   right. Then the connectors load.

Not yet tested in the desktop app: connectors that keep their key in `.env`
(Garmin, Hevy, Intervals.icu) and the plugin update.

### Terminal

1. Create the workspace folder.
   ```bash
   mkdir my-coaching-workspace && cd my-coaching-workspace
   ```
2. Register the Zato marketplace (this repository):
   ```bash
   claude plugin marketplace add zato-coach/zato-coach-plugin --scope project
   ```
3. Install the coach plugin, bound to this folder:
   ```bash
   claude plugin install coach@zato-marketplace --scope project
   ```
4. Start Claude Code:
   ```bash
   claude
   ```
   Then type `/coach:onboard`.
5. Exit Claude Code (`/exit`) and start it again, so that the connectors load:
   ```bash
   source .env && claude
   ```
   (Use `claude` only if there is no `.env`.)

### After onboarding

1. Type `/coach:setup-profile`. The coach asks who you are, what you train,
   your goals, your injuries and your current training (10 to 15 minutes).
   You can stop at any point and run it again later to continue.
2. (Recommended) Open the workspace folder as a vault in
   [Obsidian](https://obsidian.md). There you see your documents, their links
   as a graph, and live dashboards. Install these community plugins
   (**Settings → Community plugins**, turn off Restricted mode, then
   **Browse**):
   - **Dataview** (0.5.68 or newer), for the dashboards.
     `dashboards/obsidian/obsidian.md` in your workspace has the one-time
     setup.
   - **Claudian**, to chat with the coach inside Obsidian. Claudian does not
     run `source .env`: copy the variables from `.env` into **Settings →
     General → Environment → Shared Environment**, one `NAME=value` line
     each.
   - **Hidden Folder Access** (optional), to show dot-folders such as
     `.claude/` in the file explorer.
3. Start coaching. Ask a question, review your last session
   (`/coach:review`), or plan your next week (`/coach:plan week`).

Every session after that, open the workspace folder in one of these:

- **Desktop app**: a new session in the **Code** tab with the workspace
  folder selected.
- **Terminal**: `source .env && claude` in the workspace folder (or `claude`
  if there is no `.env`).
- **Obsidian**: open Claudian.

To update the plugin, run this in the workspace folder:

```bash
claude plugin update coach@zato-marketplace --scope project
```

Or update from inside Claude Code: `/plugin` → **Marketplaces** →
`zato-marketplace`. There you can also **Enable auto-update**. Then run
`/reload-plugins` or start a new session. The coach walks you through any
workspace migrations the update needs.

If something does not work, ask the coach in the chat.

## Commands

| Command | What it does |
|---------|--------------|
| `/coach:onboard` | First-time setup: workspace files, platform connectors, git version control |
| `/coach:plan [scope]` | Plans a session, week, block or season and writes the sessions to your platforms |
| `/coach:review [scope]` | Reviews a session, week, month, block, season or topic |
| `/coach:conclude` | Closes a session document with conclusions, actions and pins |
| `/coach:add` | Files what you drop into `inbox/` or hand over in the chat as records, and updates what they change |

All commands: [Commands](docs/user-guide.md#commands) in the user guide.

## Privacy

Zato has no server and collects no telemetry. Claude Code sends its own usage
metrics to Anthropic. Its
[data usage page](https://code.claude.com/docs/en/data-usage) says what they
contain and how to turn them off.

- **The model provider** (Anthropic by default) gets the conversation: your
  messages, the coach's answers, and every file and connector result the
  coach reads. A key that you type into the chat goes there too. When you set
  up a connector, choose the option that keeps the key out of the chat (for
  example **Add it yourself**).
- **Your training platforms**: local connectors run on your machine and call
  the platforms directly with your credentials. A Claude-native connector or
  a remote MCP server runs at its provider, which gets your sign-in or key.
- **Your git remote**, if you add one, gets the workspace. We recommend that
  you do not set up a remote and use a local, private repository only. This
  is the default setup during onboarding.
- **Your machine** keeps the workspace, your API keys (in the gitignored
  `.env`) and the session transcripts.

## Documentation

- [User guide](docs/user-guide.md): workspace, memory, platforms, skills, commands.
- [Architecture](docs/architecture.md): the internals, for developers.
- [Design rules](docs/design-rules.md): the design principles for plugin development.
- [The Agent-Native Health Stack](docs/agent-native-health-stack.md): the white paper.
- [Platform connectors](platform-connectors/README.md): the connector library.

## Contributing

Contributors run the coach from a local clone and can turn off single hooks
with a `.coach-dev-mode` file. See [CONTRIBUTING.md](CONTRIBUTING.md). Prose
that steers the coach follows [docs/design-rules.md](docs/design-rules.md).

## Not medical advice

Zato is a training tool. It is not a medical device and does not replace a
doctor, physiotherapist or other health professional. Its output comes from a
language model and can be wrong. Get professional advice before you train
through pain, injury, illness or a medical condition. You decide what you do
with the coach's suggestions.

## Authors

[Helge Esch](https://github.com/helgeesch) and
[Josua Sassen](https://github.com/jrsassen).

## License

[Apache-2.0](./LICENSE). Keep the [NOTICE](./NOTICE) when you distribute
this plugin. If you use or build on it, credit and link the
[original repo](https://github.com/zato-coach/zato-coach-plugin).
