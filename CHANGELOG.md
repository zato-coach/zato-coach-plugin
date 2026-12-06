# Changelog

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
