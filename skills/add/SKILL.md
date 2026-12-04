---
name: add
description: File what the user hands over or drops into inbox/ (a note, a brain dump after a race, a doctor's letter, a lab result, a plan, pictures, a voice memo). Each item becomes a record. The coach then updates what the record changes (a dossier, a workspace skill, context/), in a session. Use when the digest shows inbox items or the user hands over material to keep.
---

# /coach:add $ARGUMENTS

File each item the user drops into `inbox/` or hands over in the chat.

$ARGUMENTS: optional. A path or pasted content. A description names the
item to file; what the user only says is not an item. Without arguments,
file every item in `inbox/`. If the inbox is empty, ask what to add.

## Filing

- **Every item becomes a record.** Where the original goes and what the
  transcription keeps: File Shape and Transcription in
  `${CLAUDE_PLUGIN_ROOT}/skills/workspace-management/references/records.md`.
  One item can hold several records. A file inside the workspace moves; a
  file outside it is copied.
- **Then decide what each record changes**: a dossier, a workspace skill
  (hand off to `/coach:skill-builder`), `context/`, or nothing. Do that
  work in a coaching session, the open one or a new one, and write there
  what changed and why. Placement and links: `workspace-management`. A
  record that changes nothing needs no session.
- **Tell the user** what was filed and what it changed.
