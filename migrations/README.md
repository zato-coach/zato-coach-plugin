# Migrations

A migration guide brings an existing workspace from workspace version N-1
to N. The current version is in `templates/workspace/.workspace-version`.

## When to write a guide

When a plugin change needs existing workspaces to change (layout,
frontmatter schema, scaffolded files, settings), increase the template
version by one and write one guide for that step. A new workspace gets the
current shape from the template and needs no guide.

## File name

`NNN_short-description.md`. `NNN` is the version the guide brings the
workspace to, with three digits. The guide for version 2 is
`002_short-description.md`. Numbers have no gaps.

## Content

````markdown
# Migration NNN: short title

- **From**: workspace-version N-1
- **To**: workspace-version N
- **Plugin version**: the first plugin version that ships this guide
- **Date**: YYYY-MM-DD

## Summary

What changed in the plugin, and why the workspace must change with it.

## Workspace Impact

- `path/in/workspace` → what changes there.
- `.workspace-version` → `N`.

## Steps

Execute from the workspace root.

### Step 1: ...

### Step K: Bump the version

```bash
echo N > .workspace-version
```

## Verification

- [ ] One check per change.
- [ ] `cat .workspace-version` shows `N`.
````

- Each step can run a second time without harm.
- A step that changes what the user wrote asks the user first.
