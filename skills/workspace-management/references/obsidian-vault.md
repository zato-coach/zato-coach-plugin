# The Workspace Is an Obsidian Vault

Reference of the `workspace-management` skill: how the workspace works as an
Obsidian vault and what the coach must not break. Link and identity rules:
`linking.md`.

Folder-named primary docs plus frontmatter wikilinks make every workspace an
Obsidian vault by construction (graph, backlinks, tag pane, Dataview).
Using Obsidian is the user's choice; the coach and the CLI never need it.
The scaffold ships a `.obsidian/` config (created once, then rewritten by
Obsidian, so git ignores all of `.obsidian/`) and starter
Dataview views in `dashboards/obsidian/`, which mirror the CLI and never
replace it. The scaffolded `userIgnoreFilters` keep non-doc noise out of the
graph, switcher and search; never add a bare `docs/` filter (rules and the
paste-in list: the `dashboards/obsidian/` primary doc's body).
A workspace without `.obsidian/` (fresh clone, new device) gets the
scaffolded config back with
`cp -rn "<plugin root>/templates/workspace/.obsidian" .`.

**The human reads in Obsidian; the coach writes the metadata.** Hand-edits
through Obsidian's Properties panel bypass the write-time guards (the
scaffolded `propertiesInDocument: source` keeps frontmatter raw), and
renames or moves in Obsidian break the name identity. The
session-start `validate` pass is the backstop for both.
