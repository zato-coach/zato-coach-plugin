# User guide

This guide explains how your workspace works and what the coach can do. The
[README](../README.md) has the install steps. For the internals, read
[architecture.md](architecture.md).

A coach setup has four parts:

- **The plugin** (this repository) turns a general agent (Claude Code) into
  the coach: the coaching method, the skills, the hooks, the subagent
  personas, the skill library and the connector library. It is the same for
  everyone.
- **Your workspace** is a private folder of (primarily) Markdown files: your
  context, coaching sessions, dossiers, records, pins, studies, dashboards
  and tools,
  plus the skills and platform connections you picked.
- **The interface** is where you chat with the coach: Claude Code in the
  Claude desktop app or in a terminal, or Obsidian with the Claudian plugin,
  which shows the workspace next to the chat.
- **Your external platforms** are where your training data lives. The coach
  reads and writes them on demand through connectors.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/diagrams/coach-architecture-dark.svg">
  <img src="../assets/diagrams/coach-architecture-light.svg" alt="The four parts: you chat with the coach through an interface, Claude Code in a terminal or Obsidian with Claudian; the coach runs on your machine with the plugin and its subagents; it reads and writes your workspace folder and reaches external platforms on demand.">
</picture>

## Your workspace: knowledge and memory in one place

Your workspace is the coach's knowledge base and its memory at the same time.
What you bring in (a medical report, a physio protocol, your own notes) and
what the coach writes down (sessions, decisions, learnings) live in the same
workspace, in the same format, and link to each other. A review links to the
records it used and to the dossier it changed.

The workspace has a fixed structure. The plugin sets it up and keeps it in
shape:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/diagrams/workspace-layout-dark.svg">
  <img src="../assets/diagrams/workspace-layout-light.svg" alt="Left: the folder tree of a workspace with example documents: context/ (always loaded), coaching-sessions/2026/ with one folder per session, dossiers/active/ with a dossier folder that holds its primary document, docs/ and attachments/, records/2026/ with what you or others provide, one sidecar file each, pins/learnings/2026/ with one file per pin, then studies/, dashboards/, toolbox/, inbox/ (drop anything here), .claude/skills/ and .mcp.json. Right: the rules the plugin enforces (one primary doc per folder, frontmatter on every document, wikilinks between documents) and the result: readable for you, navigable for the coach.">
</picture>

- Each session, dossier, study, dashboard and tool is a folder. Its primary
  document has the same name as the folder. A record is one sidecar file;
  its original sits next to it under the same name, or several files sit in
  a folder with that name. A pin is one file.
- Each document starts with frontmatter: a summary, tags and, for most
  kinds, a status. Together they are the index of the workspace.
- Documents link to each other with `[[wikilinks]]`.

The plugin checks these rules on every write the coach makes.
`/coach:housekeeping` finds and fixes what broke, for example after you edited
files by hand.

Because of these rules, the same files work for you and for the coach. You
read them in any editor or in Obsidian, which shows the links as a graph, and
git keeps the history. The coach finds what it needs through the frontmatter,
the links and a query CLI, without reading everything.

### Your documents

Drop anything into the `inbox/` folder of your workspace: a doctor's letter,
a lab result, your notes after a race, a plan from another coach, pictures,
a voice memo. You can also paste text or name a file in the chat.

At the start of a session the coach sees how many items the inbox holds.
`/coach:add` files each item as a record, keeps the original and moves it
out of the inbox. Then the coach works out what the item changes (a
dossier, the plan, your profile), does that work in a session and tells you
what it did.

- A **record** holds a transcription of what matters for coaching, without
  administration such as addresses and billing text, and the original file
  next to it. A record does not change after it is filed.

  ```
  records/2026/
  ├── 260601-blood-panel.md          # the record: transcription
  ├── 260601-blood-panel.pdf         # the original
  ├── 260914-physio-assessment.md    # the record
  └── 260914-physio-assessment/      # several originals
      ├── 260914-letter.pdf
      ├── 260914-exercise-plan.pdf
      ├── 260914-hip-flexion-angle.jpg
      ├── 260914-single-leg-squat.jpg
      └── 260914-gait-video.mp4
  ```
- What the coach writes goes into sessions and **dossiers**. A dossier is a
  topic that the coach keeps up to date, such as a race plan or a working
  model of an injury. It links the records it uses.
- What you say in the chat is not a record. It stays in the session
  document that the coach writes for that conversation.

The coach weighs documents as evidence from one point in time, not as fixed
verdicts.

### Personal instructions

Your workspace includes `context/instructions.md`, a personal rules file
loaded into every session. This is where you configure:

- **Platform integration**: the capability table (what each platform gives
  you) and the cross-platform rules (which platform is the source of truth
  when two overlap)
- **Coaching style** (`## Communication Style`): your tech level, and how you
  want the coach to talk to you: tone, directness, how much pushback, how
  deep into the science
- **Promoted standing rules**: terse rules graduated from directive pins

Workout format specifics (for example, how to format a bike workout for
Intervals.icu) belong in workspace skills, not instructions. Keep this file
terse.

### Studies, dashboards and tools (beta)

For questions that need code, the coach hands the build to a subagent: a
study that tests a hypothesis on your data, a dashboard that stays up to date,
or a small reusable tool. The results live in your workspace next to
everything else.

<!-- Screenshot: a dashboard from the demo workspace. -->

## How the coach remembers

The coach keeps its knowledge in your workspace:

- **Coaching sessions**: one dated document per plan, review or
  consultation, with a short summary.
- **Dossiers**: topics that evolve over time, such as a medical thread, a
  race strategy or a technique log.
- **Records**: what you or others provide, such as a doctor's letter, a
  lab result, your own notes or a data export.
- **Pins**: open questions the coach is watching, standing rules for future
  coaching, and confirmed learnings about you. Each pin needs your approval.
- **Context**: your profile, personal rules and current focus.

The coach does not read the whole workspace in every session. It loads it in
three layers:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/diagrams/context-layers-dark.svg">
  <img src="../assets/diagrams/context-layers-light.svg" alt="Three layers, widening from top to bottom. Always loaded: the coach persona from the plugin, and context/ with profile, personal rules and current focus. Loaded at session start: the digest, read from frontmatter, with the last session summaries, active pin titles, active dossiers, dashboards and tools. Looked up when needed: full session docs, dossier files, pin bodies, studies and platform data. The coach finds documents through frontmatter, wikilinks and the query CLI.">
</picture>

- **Always loaded:** the coach persona from the plugin
  (`agent-instructions.md`), a short and generic description of how the coach
  works, and the files in `context/`, which hold everything specific to you.
  `context/` is part of every session, so keep it short. The coach warns when
  the folder gets too large.
- **Loaded at session start:** a digest of the summaries of the last
  sessions, the titles of all active pins, the lists of active dossiers,
  dashboards and tools, and the number of records. It is read from the
  frontmatter of your documents.
- **Looked up when needed:** everything else. The coach opens a full
  session, a dossier, a record or a pin when a topic needs it, and gets
  platform data through the connectors.

To change what the coach always knows, use `/coach:update-profile` or edit
the files in `context/`. A fact or a rule that comes out of a session becomes
a pin, after your approval. When pins and dossiers pile up,
`/coach:housekeeping` resolves, promotes, parks or retires what is no longer
current.

<!-- Screenshot: session start in the demo workspace, the coach referring to a pin or a past session. -->

## Plan and review at any scale

`/coach:plan` and `/coach:review` take a scope: one session, a week, a month,
a block, a season, or a topic and a focus in plain words (`/coach:plan the
next 6 weeks of strength, hypertrophy focus`). Without a scope, the coach
infers it. The coach writes each plan and review as a session document and
discusses it with you. When you agree, it writes the planned sessions and
adjustments to your platforms, and closes the document with conclusions,
follow-up actions and pins.
When a decision waits on you, `/coach:conclude` closes it later.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/diagrams/knowledge-loop-dark.svg">
  <img src="../assets/diagrams/knowledge-loop-light.svg" alt="The coaching loop: Plan, Train, Review. What a review finds goes into your workspace, and the workspace informs the next plan. The loop runs at any scope: session, week, month, block, season.">
</picture>

<!-- Screenshot: a weekly review session document. -->

## Your platforms

A platform connects in one of three ways:

- A **library connector** from
  [`platform-connectors/`](../platform-connectors/README.md). Connectors for
  **Garmin Connect**, **Intervals.icu**, **TrainingPeaks** and **Hevy** ship
  with the plugin. They are a starting point, not a requirement.
- A **Claude-native connector** that you enable in your Claude account
  (claude.ai, Settings, Connectors). It needs no setup in the workspace. It
  loads only when you log in to Claude Code with your claude.ai account.
  With a token from `claude setup-token`, use one of the other ways.
- **Any other MCP server** in your workspace `.mcp.json`, as in any Claude
  Code project: a community project or the provider's own server, as a
  remote server by URL or a local command. Some servers need a sign-in
  through `/mcp`.

The keys of the connectors that run on your machine (local connectors)
live in `.env` at the workspace root, one `NAME=value` line each. Git ignores it. When you connect a platform, the
coach opens `.env` in your text editor and you enter the key there. We
recommend this over typing the key in the chat. A local connector reads `.env` itself each time it starts.
After you change a key, reconnect the server in `/mcp` or start a new
session. In the macOS Finder, Cmd+Shift+. shows hidden files such as
`.env`. The entry form: [Keys](../platform-connectors/README.md#keys).

Onboarding and `/coach:add-connector` check with you which ways exist for a
platform, set up the one you pick, and add the platform to the capability
table in `context/instructions.md`. When two platforms cover the same data,
you tell the coach which one is the source of truth, so that it does not
count a session twice. For a platform with only an API, build an MCP server
first; a tool in `toolbox/` also works.

## Training philosophies and other skills

The coach follows three kinds of instructions:

| | What it is | Where it lives | Can you change it? |
|---|---|---|---|
| **Coaching methodology** | What the coach advises on training, nutrition and health | Workspace skills. Without one, general training knowledge | Yes. You choose and edit your skills |
| **Coach workflow** | How the coach works: plan, review, onboarding, what it saves and when | Plugin skills and hooks | Not the plugin skills. Your personal rules in `context/instructions.md` and platform skills adjust it |
| **Coach persona** | The coach's stance and style | `agent-instructions.md` | Tone and depth, in `## Communication Style` of `context/instructions.md` |

Most workspace skills set the coaching methodology. Platform skills, such as
a workout format for one platform, adjust the workflow.

A skill makes the coach apply one framework in every session. The model
already knows general training science and widely used frameworks; a skill
usually adds consistency, not new knowledge. Skills are optional. The coach
works well without one, and starting without one is a good default. The
plugin ships a library of training philosophy and platform skills in
[`templates/skill-library/`](../templates/skill-library/). Install one as it
is, or use the library as a source of ideas for your own.

`/coach:skill-builder` works at any time: it installs a library skill (and
adapts it to you), builds a custom skill through a guided discovery, or edits
one you already have.

The library is a set of templates. To install a skill, the coach copies its
folder into your workspace's `.claude/skills/{slug}/`. You can also copy one
by hand. The copy is yours to edit. Claude Code auto-discovers skills from
their frontmatter, with no registration step, and loads a skill when a task
matches its description.
[`templates/skill-library/README.md`](../templates/skill-library/README.md) has
the frontmatter schema for your own skills.

Some frameworks install as plugins instead, with `/plugin install` (pick
project scope). A copied library skill never updates. A plugin gets updates
like the coach plugin, and its skills are namespaced as
`plugin-name:skill-name`.

## Commands

You start a command by typing `/coach:{name}`. The coach can also start most
of them itself when the conversation calls for it, for example a review when
you ask for feedback on a session. `/coach:onboard`, `/coach:setup-profile`
and `/coach:add-connector` run only when you type them.

| Command | When to use | What it does |
|---------|-------------|--------------|
| `/coach:onboard` | First-time setup | Creates the workspace files, sets up platform connectors and git version control (local only by default) |
| `/coach:setup-profile` | After onboarding | Guided walkthrough of your profile: identity, sports, goals, injuries, current training. You can stop and continue later |
| `/coach:plan [scope]` | Planning ahead | Plans a session, week, block or season, writes the sessions to your platforms and saves the plan as a session document |
| `/coach:review [scope]` | Looking back | Reviews a session, week, month, block, season or topic and saves the review as a session document |
| `/coach:conclude` | After a discussion | Closes an open session document: conclusions, actions, summary and tags. Proposes pins one by one and moves findings into dossiers, skills or context when they belong there |
| `/coach:housekeeping` | When the digest asks for it, or on your own schedule | Cleans up pins and old dossiers so that the session digest stays small. Every pass writes a session document |
| `/coach:add` | Adding documents, notes or files | Files what you drop into `inbox/` or hand over in the chat as records, and updates what they change |
| `/coach:skill-builder` | Managing skills | Installs and adapts a library skill, suggests a framework plugin, writes a new skill with you, or edits an installed one |
| `/coach:add-connector` | Connecting a platform later | Connects a platform and updates your platform table |
| `/coach:update-profile` | When things change | Updates your profile: identity, sports, goals, constraints, injuries |
