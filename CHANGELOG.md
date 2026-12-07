# Changelog

## 0.2.3 (2026-12-06)

Workspace version 2. After you update the plugin, the coach walks you through migration 002 in your next session.

- Connector keys: each connector that needs keys loads the workspace `.env` when it starts. You do not run `source .env` before `claude`, and the Claude desktop app works the same way.
- `/coach:add-connector` opens `.env` in your text editor so that you enter the key there. You can also tell the coach the key in the chat, but we do not recommend it.
- Migration 002 rewrites existing connector entries in `.mcp.json`, adds `.env*` to `.gitignore` and untracks tracked `.env*` files after it asks you.
- Obsidian with Claudian: the connectors read `.env` themselves. You do not copy keys into the Claudian settings.
- README: the Requirements name the model to use, and a pointer to the demo workspace lets you look around first.

## 0.2.2 (2026-12-05)

- The end-of-turn check blocks when a file the turn changed has a summary or a pin title over budget, also when the coach wrote it through Bash or a script.
- Homepage: https://zato.coach

## 0.2.1 (2026-12-04)

- README: the Quickstart covers the Claude desktop app next to the terminal.
- e2e tests: nested sessions run with their own home folder.

## 0.2.0 (2026-12-04)

First public release. Workspace version 1.

Zato is an AI health and training coach that runs as a Claude Code plugin.
It keeps its memory as Markdown files in your own workspace folder.

- Commands to onboard, set up and update the profile, plan, review,
  conclude a session, file what you hand over (`/coach:add`), connect
  platforms, build workspace skills and clean up the workspace.
- A workspace with context, coaching sessions, dossiers, records, pins,
  studies, dashboards and tools. It is a git repository and an Obsidian
  vault.
- Connectors for Garmin Connect, Intervals.icu, TrainingPeaks and Hevy.
- A library of training-philosophy skills to install into the workspace.
- Hooks that load the coach context at session start and check documents
  against the workspace schema when the coach writes them.
- A query CLI (`scripts/coach_cli.py`) that searches and validates the
  workspace.
