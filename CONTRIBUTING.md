# Contributing

Thanks for your interest in Zato, the AI health & training coach plugin. This document explains
**what kinds of contributions we welcome, where, and how** — so you can tell
before you invest whether a change is a quick merge or a longer conversation.

## Community stance: contribute at the edges, propose at the core

The plugin has two natural layers, and we treat contributions differently in
each. This isn't gatekeeping for its own sake — it follows the architecture's
own seams, so most contributions self-sort.

### 🟢 Contributions welcome — the extension points

These are designed as drop-in folders. Adding one needs **no changes to any
command or registry**, they're isolated from the core, and a user can install
them or ignore them. We're happy to accept many of these.

- **Platform connectors** — `platform-connectors/{slug}/connector.md`.
  One self-describing folder per platform, discovered at runtime by
  `/coach:onboard` and `/coach:add-connector`. See
  [`platform-connectors/README.md`](platform-connectors/README.md)
  for the frontmatter schema and body format, and copy
  [`platform-connectors/_template/`](platform-connectors/_template/) to start.
- **Coaching skills** — `templates/skill-library/{slug}/SKILL.md`.
  Curated, opinionated training frameworks users browse during onboarding.
  See [`templates/skill-library/README.md`](templates/skill-library/README.md)
  for what makes a good skill and the frontmatter schema.

If your contribution lives entirely inside one of these folders, open a PR
directly. (A heads-up issue is welcome but not required — see the "propose a
connector/skill" issue templates if you'd like feedback on the idea first.)

### 🟡 Issue-first — the core

The core substrate — the workspace schema and frontmatter dialect, the query
CLI (`scripts/coach_cli.py`), hooks, the plugin skills, and
migrations — stays **roadmap-driven by the maintainers**.
We want the substrate to evolve from real coaching use and kept coherent.

That does **not** mean core PRs are unwelcome. Instead it means they're **issue-first**.
Open an issue describing the problem and your proposed direction *before*
writing the code, so we can align on the design and avoid you investing in a PR
we can't merge. Once we've agreed on an approach in the issue, the PR is a
straightforward next step.

### ⚪ Always welcome, anywhere

Regardless of layer, these never need a prior conversation:

- **Bug fixes** — including in core. If it's clearly broken, fix it and open a PR.
- **Documentation fixes** — typos, broken links, unclear wording, better examples.

When in doubt about which tier your change falls into, open an issue and ask —
we'd rather point you the right way early than have you guess.

## Development setup

There is no build step or package manager — the plugin is structured markdown
plus a small Python query CLI (`scripts/coach_cli.py`, a self-contained
[PEP 723](https://peps.python.org/pep-0723/) script run via
[`uv`](https://docs.astral.sh/uv/)).

The CI test suite covers the query CLI:

```bash
uv run --with pytest --with pyyaml pytest scripts/tests/ -q
```

Shell hooks are linted with `shellcheck`:

```bash
shellcheck hooks/*.sh
```

CI ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) runs both on every
pull request. Please make sure both pass locally before opening a PR.

The end-to-end onboarding test installs the plugin into an empty folder and
drives the first sessions of a new user through Claude Code, also with
python3, uv, git or node missing, and connects Intervals.icu when
test-account credentials are set. It needs a login and costs tokens, so CI
does not run it. See
[`tests/e2e/README.md`](tests/e2e/README.md).

### Running the plugin from your clone

Coaching workspaces install the plugin from this GitHub repository, which
doubles as a plugin marketplace (`.claude-plugin/marketplace.json`). To run
the coach from your local clone, start Claude Code in a dev workspace (any
folder, a scratch workspace is fine) with the clone as a plugin directory:

```bash
git clone git@github.com:zato-coach/zato-coach-plugin.git /path/to/zato-coach-plugin
cd /path/to/dev-workspace
claude --plugin-dir /path/to/zato-coach-plugin
```

This loads the plugin straight from the clone, so edits are live in the next
session. Skills resolve the plugin root through `${CLAUDE_PLUGIN_ROOT}`, hooks
from their own location (see `AGENTS.md` → Plugin Location), so the clone can
live anywhere.

To test the install path itself, register the clone as the marketplace at
project scope, the same scope users install at:

```bash
claude plugin marketplace add /path/to/zato-coach-plugin --scope project
claude plugin install coach@zato-marketplace --scope project
```

This installs a copy of the clone into Claude Code's plugin cache. After
editing the clone, run `/reload-plugins` in the session to pick the edits up.
The workspace scaffold writes the GitHub marketplace into
`.claude/settings.json`; that entry is inert while your clone is registered
under the same name, and `git checkout -- .claude/settings.json` restores the
local-path entry if you want the file to match.

### Silencing hooks while you work (`.coach-dev-mode`)

The plugin ships hooks on the `SessionStart`, `PreToolUse`, `PostToolUse`,
`UserPromptSubmit` and `Stop` events. The `SessionStart` hooks fire on every
workspace session (workspace context + digest injection, version /
onboarding / prerequisite checks); the `Write|Edit` hooks fire as docs are
written — the `PreToolUse` guards block closed-schema and context-size
violations before they land, and the `PostToolUse` hooks nudge on single-doc
validation and size overage after the fact. The `Stop` hook blocks the end of
a turn that changed a doc, pin or `context/*.md` file past the blocking
rules, whatever tool wrote it. When you're hacking on plugin code and don't
want one or more of them injecting context or blocking writes, drop a `.coach-dev-mode` file at your
dev workspace root. A template lives in this repo at
`templates/.coach-dev-mode`:

```bash
cp /path/to/zato-coach-plugin/templates/.coach-dev-mode .
```

Then flip the flag for any hook you want to bypass:

```
# SessionStart hooks
check-prerequisites.sh=true
check-workspace-version.sh=true
load-workspace-context.sh=false   # skipped
load-session-digest.sh=true
# Write|Edit hooks (the two enforce-*.sh are the only blockers)
check-doc-on-write.sh=true
enforce-context-size.sh=true
check-context-size.sh=true
enforce-doc-schema.sh=true
# Stop hook (blocks the end of a turn that changed a file past the rules)
enforce-changed-files.sh=true
```

`true` = hook runs as normal. `false` = hook skips its work and emits a
one-line warning into the session so you can see which hooks were bypassed
(no silent failures). Match is exact: lowercase `true`/`false`.
Whitespace and `#` comments are ignored. Unknown or missing entries default
to `true` (active).

`.coach-dev-mode` is gitignored in the workspace template, so dev-mode state
stays per-developer. Delete the file (or set every flag to `true`) to disable
dev-mode entirely.

## Guidelines for specific contributions

### Prose that steers the coach

Skills, `agent-instructions.md`, connector docs, agent personas, templates
and hook output are instructions an LLM reads. Write them per
[docs/design-rules.md](docs/design-rules.md) (Prose for LLMs).

### The query CLI (`scripts/coach_cli.py`)

`coach_cli.py` parses all workspace frontmatter. Follow
[docs/design-rules.md](docs/design-rules.md) (The Query CLI). The CLI is
core → **issue-first**.

### Frontmatter / schema changes

The workspace frontmatter dialect is defined by the `workspace-management`
skill (`SKILL.md` core + its `references/`), enforced by `coach_cli.py`, and
documented for existing workspaces in a migration guide
(`migrations/README.md`). A change here touches all of these
plus the templates at once —> always issue-first, and expect to update every
one of those surfaces together.

## Submitting a pull request

1. Branch off `main` (`feature/short-description` or `fix/short-description`).
2. Please keep the PR focused: one connector, one skill, one fix.
3. Make sure `pytest` and `shellcheck` pass locally.
4. Fill out the PR template so reviewers know the tier and scope at a glance.

## License

By contributing, you agree that your contributions are licensed under the
project's [Apache-2.0 License](LICENSE).
