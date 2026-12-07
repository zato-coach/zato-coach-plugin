---
name: code-style
description: Code style for the workspace's code-bearing categories (studies/, dashboards/, toolbox/). Load before writing analysis, dashboard, or tool code.
---

# Code Style — Code-Bearing Categories

Pick the stack that fits the artifact — these rules are language-agnostic:

- Always OO: classes with explicit public/private members and constants.
- Minimize functions, constants, and variables outside classes — integrate
  them into the class they serve.
- Shared methods/constants across classes → a shared (possibly abstract)
  parent class.
- Entry points stay thin. Use-case-specific constants (folders, date
  ranges, user parameters) live only at the entry point and are passed
  into classes as init/method arguments — never global.
- Keep project-specific logic out of core classes — isolate it in child
  classes, dedicated overridable methods, or the entry point, so the code
  ports to the next project with a few targeted replacements. A nudge, not
  a strict rule: if a module is inherently project-specific, or the entry
  point would bloat, concentrating the specifics in one place is enough.
- Write code so it can be tested, and give non-trivial logic at least a
  minimal test (`toolbox/` requires its `tests/` suite; for studies and
  dashboards a light check of the core transform is enough).
- Minimize inline comments; prefer self-descriptive names.
- **Entry points that need platform credentials load the workspace `.env`
  themselves** — walk up from the script to the workspace root, set any var
  that isn't already in the environment, then read them. The documented
  command must work in a fresh shell, from a coach session, and from cron
  alike; never make the user load `.env` first. The line format (optional
  `export`, quoted values) is in
  `${CLAUDE_PLUGIN_ROOT}/platform-connectors/README.md` (Keys): strip
  `export` and matching quotes.

## For Python Code

- Type-hint religiously.
- `src/` holds the OO modules; `scripts/` holds thin uv-runnable entry
  points that use them from an `if __name__ == '__main__':` section — the
  main section is the entry point the rules above refer to.
- Tests run via `uv run --with pytest`.
