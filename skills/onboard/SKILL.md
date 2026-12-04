---
name: onboard
description: First-time workspace setup. Scaffolds files, configures platforms, gets the user coaching-ready in minutes.
disable-model-invocation: true
---

# /coach:onboard

Light onboarding for new users. Goal: get to a working system as fast as possible
so the user experiences real coaching before investing time in profile details.

## Setup context

The user created a workspace folder, installed the plugin into it at project
scope (`claude plugin marketplace add zato-coach/zato-coach-plugin --scope
project` + `claude plugin install coach@zato-marketplace --scope project`, per
the README, or a local clone / `--plugin-dir` while developing it), and
started Claude Code there. The folder is the workspace; it may be empty or
already hold files.

The plugin root is `${CLAUDE_PLUGIN_ROOT}` — wherever Claude Code installed
the plugin. Every plugin path in this command is written against it;
use the paths as given.

## Steps

### 0. Read the coach instructions

Read `${CLAUDE_PLUGIN_ROOT}/agent-instructions.md`.

### 1. Welcome & confirm the workspace

Greet the user warmly. Explain in one sentence what the coach does.

The workspace is the current directory — the project-scope install binds the
plugin to it. Confirm the path to the user. If they'd rather use a different
folder, don't scaffold elsewhere: tell them to create it, open a terminal
there, repeat the two install commands, and start again.

If the directory already has a `context/` folder, warn that a workspace looks
like it already exists and ask how to proceed.

### 2. Scaffold workspace files

`.claude/settings.json` already exists: the project-scope install wrote the
marketplace and plugin declaration there. The template ships the same
declaration plus the workspace defaults, so the copy below overwrites it
with a superset. No merging needed.

Use the CLI to copy the entire template directory into the workspace in one
command. **Do NOT write files individually** — use `cp -r`:

```bash
cp -r "${CLAUDE_PLUGIN_ROOT}/templates/workspace/." .
```

This copies everything in one shot, preserving directory structure:
- `.workspace-version`, `.gitignore`
- `context/` — profile, instructions, current-focus (the always-loaded
  core; every `context/*.md` is injected on session start)
- `.claude/skills/` — empty
- Empty dirs: `coaching-sessions/`, `dossiers/` (with its `active/` +
  `archive/` lifecycle split), `records/`, `studies/`, `toolbox/`,
  `inbox/`
- `dashboards/` — ships with one scaffolded dashboard: `dashboards/obsidian/`,
  the Dataview starter views with their folder-named primary doc
  (`obsidian.md`)
- `.mcp.json`: empty MCP config.

Then stamp the scaffold date on the Obsidian dashboard's primary doc: replace
the `last_updated: YYYY-MM-DD` placeholder in
`dashboards/obsidian/obsidian.md` with today's ISO date.

### 3. Tech comfort level

Use `AskUserQuestion` with the question **"How comfortable are you with technical
tools like Git, command line, and config files?"** (header: "Tech level") and
options:
- **Not at all** → set tech-level to `beginner`
- **Somewhat — I can follow instructions** → set tech-level to `intermediate`
- **Very — I'm a developer** → set tech-level to `developer`

Fill in the `tech-level:` line under `## Communication Style` in
`context/instructions.md`. The levels are defined in the coach instructions
(step 0); apply the chosen one from here on.

### 4. Platform setup

Run the procedure in `${CLAUDE_PLUGIN_ROOT}/skills/add-connector/SKILL.md`,
then continue with step 5. Its plugin-root placeholder stands for
`${CLAUDE_PLUGIN_ROOT}`.

### 5. Version tracking

If the workspace is not a git repository, run `git init`. The history stays
on this machine. Tell a `developer` that a remote for cloud backup is
possible if they ask for it, but we recommend keeping it local only.

Check `git config user.name` and `git config user.email`. When either is
empty, use `AskUserQuestion` once with the question **"Which name should
appear as author in your training log history?"** (header: "Git author") and
options:
- **Neutral author (Zato Coach)** → name `Zato Coach`, email
  `coach@zato.invalid`
- **My name and email** → ask for both

Set the answer with `git config --local user.name` and `user.email`. Take
no name or email from your context, the account or the environment.

### 6. Create the onboarding session & wrap up

The onboarding session tracks progress until `/coach:setup-profile` is
done. Create it with today's date as `{YYMMDD}` and `{YYYY-MM-DD}`:

`coaching-sessions/{YEAR}/{YYMMDD}-onboarding-profile-setup/{YYMMDD}-onboarding-profile-setup.md`

```markdown
---
date: {YYYY-MM-DD}
type: onboarding
status: active
summary: |
  Onboarding: workspace scaffolded. Profile setup pending (/coach:setup-profile).
---

# Onboarding: Workspace and Profile Setup

## Profile Setup
- [ ] Identity: name, age, training background
- [ ] Sports & Disciplines: what you train
- [ ] Goals: what you're working toward
- [ ] Injuries & Constraints: current limitations
- [ ] Training Preferences: schedule, style, preferences
- [ ] Current Focus: what you're doing now
```

Commit all workspace files (and push in case a remote exists).

**Closing message**: tell the user:
- They're ready to go
- Their coaching will improve significantly once they complete their profile:
  `/coach:setup-profile`

**How to start the coach next time:** a new Claude Code session from the
workspace directory — the plugin is bound to this folder and loads on its own:
```
cd {workspace path}
source .env && claude
```
If they're using a different secrets approach (global shell exports or
`.claude/settings.local.json` rather than `.env`), they can drop the
`source .env &&` part. Someone running the plugin from a checkout with
`--plugin-dir` keeps passing that flag.

**Suggest something concrete to try**: "Ask me to plan your next training
week".

**Brief workspace orientation**:
- Inform the user that their workspace will be fully set up during the next 
  stage (/coach:setup-profile), but here's a brief overview of their workspace.
- The `context/` folder holds their coaching profile — it's maintained by the
  coach but they can read or edit it manually too.
- `coaching-sessions/` will accumulate dated session debriefs (reviews, plans);
  `dossiers/` holds the topics the coach keeps between sessions (race
  strategies, technique notes, a medical thread); `records/` holds what
  they or others provide, such as a doctor's letter, a lab result or their
  own notes.
- `inbox/` is where they drop anything for the coach: documents, notes,
  pictures, a medical history. The coach files each item as a record with
  `/coach:add` and keeps the original. They can also hand a document over
  in the chat.
- The workspace is a ready-to-open **Obsidian vault**. For the best
  experience, suggest opening the workspace folder in the free Obsidian
  app — it adds a graph of their coaching corpus, backlinks, and live
  dashboards. If they are interested, walk them through the "One-time
  setup" section of `dashboards/obsidian/obsidian.md` (Dataview for the
  dashboards, Claudian to run this chat inside Obsidian, Hidden Folder
  Access). If they will use Claudian, list the variable names from their
  `.env` and tell them to paste those as `NAME=value` lines into Claudian →
  Settings → General → Environment → Shared Environment, since Claudian
  does not source `.env`. Obsidian is entirely optional: the coach and
  every command work the same without it.
