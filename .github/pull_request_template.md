<!--
Thanks for contributing! Keep PRs focused — one connector, one skill, one fix.
See CONTRIBUTING.md for how contributions are triaged.
-->

## What & why

<!-- What does this change, and what problem does it solve? -->

## Contribution tier

<!-- Tick the one that applies (see CONTRIBUTING.md). -->

- [ ] 🟢 **Extension** — a new/updated platform connector or skill-library skill (drop-in, PR-directly)
- [ ] ⚪ **Fix** — a bug fix or docs fix
- [ ] 🟡 **Core** — substrate / CLI / hooks / plugin skills

<!-- If Core: link the issue where the approach was agreed. Core changes are issue-first. -->
Related issue: <!-- #123, or "n/a" for a self-contained extension/fix -->

## Checklist

- [ ] `uv run --with pytest --with pyyaml pytest scripts/tests/ -q` passes
- [ ] `shellcheck hooks/*.sh` passes (if shell files changed)
- [ ] For a **schema/CLI** change: the `workspace-management` skill, templates (with `.workspace-version`) and a migration guide (`migrations/README.md`) are updated in sync
- [ ] For a **connector/skill**: it follows the frontmatter schema in the relevant README
- [ ] No personal or health data included in the diff
- [ ] No rule is stated in a second place, or the PR body says why
- [ ] Every precise value or absolute added or changed in methodology, workflow or persona prose is listed in the PR body with its reason (`docs/design-rules.md`, Human Confirmation)
