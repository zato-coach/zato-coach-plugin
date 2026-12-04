# Design Rules

The design principles for plugin development.

## One Home Per Rule

Every instruction the coaching agent reads lives in exactly one place. A
one-line pointer at the point of use is navigation, not duplication.

Per file kind:

- A reference owns the full rules.
- A `SKILL.md` core compresses and routes.
- A skill that runs a workflow carries the procedure and the rules of that
  workflow. A skill that reads or writes workspace files points at
  `workspace-management` for everything about files.
- A template carries one short hint per key plus one pointer line.
- A code comment carries mechanics plus a pointer.
- A migration is historical and never the only home.

Plan and review step 1 carry the scope essentials in one line next to the
pointer, because the coach may not open the reference.

Preloaded and never restated: skill and subagent frontmatter,
`agent-instructions.md`, `context/*.md` and the session digest. Example: no
skill repeats the commit rule of `agent-instructions.md`. Two exceptions:
`/coach:onboard` runs before a workspace exists, and a subagent persona
gets no `agent-instructions.md`, so it carries what it needs from it.

Hand off by name. When a step is the job of another command, the step names
the command and stops: "run `/coach:conclude`". It does not restate,
summarize or point at the rules of that command; the command loads its own.
A command does not repeat as a side effect what a later command always
does. Example: `/coach:conclude` proposes the pins, so `/coach:plan` and
`/coach:review` do not.

Cross-references are backtick paths, never markdown links. Another skill or
an agent persona names a reference as
`${CLAUDE_PLUGIN_ROOT}/skills/workspace-management/references/<file>.md`
(Claude Code substitutes the variable on load); the
`workspace-management` core names it as `references/<file>.md`, and a
sibling reference by bare filename.

When a template and code must both carry a rule, a sync test in
`scripts/tests/` pins them. A PR that states a rule in a second place says
why in its body.

## State the Present

Plugin files describe the plugin as it is. No change-logs, no "previously",
no sentence whose only job is to negate a removed idea. Git holds the
history. Migration guides are the one place that describe a transition.

## The Query CLI

`scripts/coach_cli.py` is the single owner of frontmatter parsing. No other
file parses workspace YAML with grep or sed. Hooks stay thin wrappers that
call the CLI.

The CLI stays a self-contained PEP 723 script, not a published package. A
schema or default change keeps `scripts/tests/` green and in sync with the
`workspace-management` skill, the templates and the migration guides.

## Fix the Rule, Not the Exception

When a rule needs an exception, question the rule first.

- **No carve-outs.** Example: every housekeeping pass writes a session doc,
  also when nothing changed, so no step handles "no session doc".
- **One key, one meaning.** A key means the same on every surface. Example:
  `up:` names the primary doc a file belongs under. A content file points to
  the doc whose folder holds it; a pin points to the doc that produced it.
  If `up:` meant "folder parent" on one surface and "origin" on the other,
  every rule about `up:` would need a carve-out for one of them.
- **Hard prerequisites, not fallbacks.** Example: git is required, so no
  instruction says "skip if the workspace is not a repo".
- **Uniform rules, not per-type exceptions.** Example: `date:` is optional
  and `last_updated` is required on every artifact doc (dossier, study,
  dashboard, tool).

Limits: human readability and later data migration can justify structure
that looks redundant. Examples: `dossiers/active/` and
`dossiers/archive/{YEAR}/` keep the folders readable. The pin `category:`
key repeats the folder so the record stays explicit for a later move to a
database (`skills/workspace-management/references/pins.md`).

## Prose for LLMs

These rules apply to prose that steers the coach: the coaching methodology,
the coach workflow and the coach persona (AGENTS.md, Terminology). The
precision test does not apply to plugin mechanics (files, keys, paths);
write them as precisely as they need to be.

The prose lives in every text that an LLM reads as instructions:
`agent-instructions.md`, skills and their references, library skills,
connector docs, agent personas, templates and hook output. The coach's own
writing for the record (pins, dossiers, context files) follows the same
assumptions; `agent-instructions.md` (Writing for the Record) owns that
rule.

### Assumptions

- The reader is as capable as the writer, often more. Usually an LLM writes
  the instructions too.
- Models get better. A value written today stays in the plugin after the
  model's knowledge moves past it.
- The reader takes text literally. A written number becomes a rule, often a
  ceiling.

### Write What the Model Cannot Know

An instruction carries what the reading model cannot know. It leaves out
what the model already knows.

Write:

- **Methodology: the identity of a framework.** The rules that make a
  protocol this protocol: the 80/20 split of polarized training, the 180
  formula of the MAF method, the percentages of 5/3/1. The user chose the
  framework, so its rules are a choice, not knowledge.
- **Workflow and persona: product decisions.** How the coach works in this
  plugin: the order of steps, what is saved when, when to ask the user, how
  the coach uses the user's recorded injuries and conditions.

Leave out:

- **General knowledge and consensus.** If it is consensus, the model knows
  it.
- **Generic guardrails.** Disclaimers, "not medical advice" and "see a
  clinician first" gates are built into the model. Do not restate them. A
  framework that requires a guardrail as part of its identity keeps it.
- **Decisions that depend on the user.** Write the goal. The model picks
  the value for the user.
- **Cases the model derives from the situation.** No case lists for what
  follows from the situation: which plan horizons apply to training
  without blocks, which periods a review can cover.

### The Precision Test

Apply it to every precise value (number, range, dose) and every absolute
("never", "always", "must") in the prose that steers the coach.

Keep the value only if it is a choice the model cannot know: framework
identity or a product decision. If it stands in for knowledge, or if the
right value depends on the user, write the goal and leave the value to the
model. When you keep a value, do not list what may override it. The model
adapts it to the user.

Examples:

- A Zone 2 range in a longevity protocol: the identity of the framework.
  Keep it.
- "Creatine 3-5 g a day" in a library skill: consensus, and the right dose
  depends on the user's goal (higher doses for cognitive benefits). Write
  the goal, not the dose.

### Human Confirmation

A PR that adds or changes a precise value or an absolute that steers the
coach lists each one in the PR body, with the reason it passes the
precision test. A product owner confirms the list.

### Fix the Plugin or Trust the Model

When the coach makes a wrong decision, check three things:

1. Was the instruction there?
2. Was it loaded at that moment (hook, skill, reference)?
3. Did a more specific instruction (a skill step) pull the other way?

If the instruction was missing, was not loaded, or a more specific
instruction pulled the other way, fix the plugin. Prefer a fix that makes
the plugin consistent over a new rule. Example: one skill saves a plan
before the user sees it, while the other skills show a draft and ask
first. Align that skill with the others.

Otherwise the decision was model judgment. Example: the coach assumed the
user was fresh, while the persona rule "Ask when you need information" was
loaded and nothing pulled the other way. Do not add a rule for it, unless
the result harms the user or repeats across runs.

## Platform Specifics

Platform-specific content lives in the platform's connector doc,
`platform-connectors/{slug}/connector.md`: auth, tool names, capabilities,
quirks, the smoke test. When the coach needs platform-specific instructions,
for example a fixed format for one workout type on one platform, they go into
a platform skill in the library, such as `platform-intervals-icu-swim`. No
other skill, doc, template or hook describes a platform.

- Generic text points to the connector doc, for example "follow `## Verify`
  in its `connector.md`", not to the platform.
- A platform name may appear as one of several examples, or in the list of
  connectors that ship. Never with its mechanics.
