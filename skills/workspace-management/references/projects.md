# Projects: Studies, Dashboards, Toolbox

Reference of the `workspace-management` skill: the folder shapes of the
code-bearing categories, where their documentation lives, study runs, the
`data/` convention, the Obsidian-native view bundle, the toolbox niche and
admission, dispatching a builder persona, and the data channel (MCP or
scripts).

A **study** is a hypothesis-driven investigation of one question, proactive
where a review is reactive. A **dashboard** is a living visualization
refreshed with new data for as long as its question matters; it has no
conclusion. A **tool** is reusable personal code. Studies and dashboards are
built by their subagent personas (`study-engine`, `dashboard-builder`, in
beta); the personas own the build workflow, this file owns the shape.

## Folder Shapes

```
studies/{YYMM}_{topic}/
├── {YYMM}_{topic}.md      # primary doc, type: study; body: question,
│                          #   hypothesis, design, standing conclusion, runs
├── src/                   # shared method modules, versioned by git
├── tests/                 # optional pytest suite for src/
├── docs/                  # optional: study-report.md, presentations
└── runs/
    └── run_{YYMMDD-HHMMSS}/
        ├── {YYMM}_{topic}_run_{YYMMDD-HHMMSS}.md  # run doc
        ├── scripts/       # the run as code: a_fetch.py, b_run.py, ...
        ├── data/          # derived tables of this run (tracked)
        │   └── raw/       #   this run's fetch dumps (.gitignored)
        └── output/        # this run's charts and tables

dashboards/{slug}/
├── {slug}.md              # primary doc, type: dashboard; body: what it shows,
│                          #   how to open, how to refresh
├── docs/                  # long-form material (metric definitions, caveats)
├── views/                 # Obsidian-native entry points (below)
├── src/                   # app code, when more than the entry point
├── data/                  # materialized data (aggregate tracked, raw/ ignored)
└── index.html             # or another entry point

toolbox/{tool_name}/
├── {tool_name}.md         # primary doc, type: tool; body: usage + provenance
├── src/                   # the module(s): public API + private helpers
├── scripts/               # thin uv-runnable CLI entry points
└── tests/                 # minimal pytest suite + fixtures
```

Only the primary doc speaks the frontmatter dialect; every other file,
a study's run doc included, is unvalidated project material. Code never sits
loose at a tool's root; those four entries are the whole root.

## Documentation Has One Home

The primary doc is the project's database row **and its documentation**: the
frontmatter is the row (`status:` moves `draft` to `active` to `concluded`),
the body is what makes the project self-contained: a study states its
question and standing answer; a dashboard is launchable and refreshable
from the body alone. Never a separate `README.md` (`validate` flags one).
An optional `docs/` holds material that outgrows the body (study reports,
presentations, metric definitions, data caveats, code layout); it is never
required.

A dashboard's body stays an **orientation page**: what it shows, how to open
it, how to refresh it (exact commands), dependencies, data sources. The
thing the user opens is the view or the app, not the documentation.

The primary doc's `summary:` is one flat line. It rides into every session
through the digest's capability index; launch and usage mechanics stay in
the body.

- **Dashboard or tool:** what it shows or does and when to reach for it.
- **Study:** the standing conclusion and when to reach for it. Before the
  first conclusion, the question. A run that changes the standing
  conclusion updates the summary.

## Study Runs

A **run** is one execution of a study's question, with more data or a
changed method.

**Extend the study or start a new one.** Extend the existing study when the
new work still serves its question: a further hypothesis, or a slightly
broader question that still includes the original one. Update the question
and hypotheses in the primary doc; the next run tests them. Start a new
study when the question itself changes, so that the standing conclusion no
longer answers it. The new study `supersedes:` the old one, or links it in
`related:` when the old question stays valid on its own.

- **Name.** `runs/run_{YYMMDD-HHMMSS}/`, the local start time of the run to
  the second. The run doc is `{YYMM}_{topic}_run_{YYMMDD-HHMMSS}.md`, so its
  basename is unique in the vault and `[[...]]` links to it resolve.
- **Scripts are the execution log.** The run's `scripts/` hold every step
  as code, named with a letter prefix (`a_fetch.py`, `b_run.py`, ...).
  Run in letter order with `uv run`, they reproduce the run. Each script
  finds the study root and its run folder from its own path
  (`Path(__file__)`), so the working directory does not matter.
- **Data per run.** Each run fetches into its own `data/raw/`. A re-run
  for newer upstream data fetches again. A run that needs the same input
  as an earlier run (only the method changed) copies that run's fetch
  script and its `data/raw/` instead of fetching again.
- **Outputs per run.** Charts and tables go to the run's `output/`, with
  plain filenames (no run prefix).
- **The run doc** has no frontmatter. Its shape:
  - `# {Study title}: run {YYMMDD-HHMMSS}`
  - `## Changes`: what changed against the previous run, and the feedback
    that motivated it.
  - `## Commands`: only for steps that are not code, such as an MCP-direct
    fetch (tool names and parameters).
  - `## Results`: the results, with sample size and effect sizes.
  - `## Interpretation`: what the results mean for the question.
- **A finished run is a snapshot.** Later changes to `src/` do not keep it
  executable; the git commit that produced it is its reproducible state.

The **primary doc** holds the question, hypothesis and design, then two
run sections:

- `## Standing Conclusion`: the current answer, with a wikilink to the run
  that produced it. A run that changes it rewrites the section; git holds
  the earlier text. A study with no conclusion yet has no such section.
- `## Runs`: newest first, one line per run, the wikilink plus a one-line
  reading.

## `data/`

`data/raw/` holds fetch dumps and is gitignored: bulk, re-fetchable by the
project's fetch code. Everything else under `data/` is the project's own
product and stays tracked: a study run's derived table, a dashboard's
aggregate. The split is by how the data came to be, not by size. A study
keeps `data/` per run, inside the run folder. Data the conversation needs
now comes through MCP; bulk data and data a project keeps come through the
project's fetch code.

A study or a dashboard reads data the user handed over from the record
that holds it and does not copy it (`records.md`, The Origin Rule).

## The Obsidian-Native View Bundle

A vault view is a Dataview `dv.view()` bundle, never JS pasted into a note:

```
dashboards/{slug}/
├── views/{view}.md     # what the user opens: a few lines of dataviewjs
│                       #   calling dv.view() with this view's config
└── views/{view}/       # the bundle dv.view() loads by that path
    ├── view.js         #   the view class; reads the materialized data file
    └── view.css        #   Dataview injects this unscoped: namespace every
                        #   selector under one root class
```

The view note is plain project material (no frontmatter); the primary doc
links it. Dataview's **JavaScript Queries** setting is off by default; the
primary doc body says so.
The live view is never wedged into the primary doc, where frontmatter would
sit on top of the chart.

## Toolbox

`toolbox/` is the home for reusable code, next to knowledge (dossiers,
directives, profile) and procedure (skills).

**The niche.** A tool is code too light to justify its own repo, MCP server
or hosted API, often personal, shaped by one person's devices, data quirks
and questions. The ladder above the niche:

```
study src/  ->  toolbox/ tool  ->  standalone repo  ->  hosted service / API / MCP
 (one-off)      (light, personal,  (once size, complexity   (when it serves other
                 in-workspace)      or reuse-by-others        consumers or machines)
                                    warrants)
```

Past a threshold (multi-module packages, schedulers or daemons, anything
another person or system calls, its own dependency tree or release cadence)
a tool graduates to a standalone repo or service; the toolbox entry becomes
a thin client or is retired.

**Two entry paths**, both admission-gated:

1. **Promotion from a study.** Promote on the second concrete use or a
   concrete, named upcoming use, never "might be useful someday". The tool is
   rebuilt from the study code to meet the tool shape; the study's version
   stays put as the historical reference.
2. **Direct commission.** The user asks for a tool outright ("split my pool
   swims into segments, pace per segment"). The concrete, named need is the
   admission ticket; the coach never speculatively extracts a tool.

**Code shape: mini-service.** The `code-style` rules apply, with two
tool-specific additions: constructors for data sources (FIT files, API
exports, CSVs), and strict self-containment (no coupling to workspace paths
or one study's data layout), so graduation is a re-hosting exercise, not a
rewrite.

**Tests.** A tool carries a minimal `tests/` pytest suite, runnable via
`uv run --with pytest`. Convention, not scaffolding.

**Discovery.** The primary doc (`type: tool`) is the tool's row: `by-type
tool` lists the shelf, `show` opens one. The body holds usage and provenance
(commissioned directly, or rebuilt from which study).

## Dispatching a Builder Persona

The brief is the persona's only user context: point it at the profile
facts, dossiers and records that matter, and the persona reads them itself.

A **real commission** gets a coaching-session doc (`related:` links it to
the project): why the user wants it, the decisions that shaped the brief, the
follow-ups. A **throwaway** (a quick experiment, something the user frames as
disposable) gets none; the project's own primary doc is the whole documentation.
