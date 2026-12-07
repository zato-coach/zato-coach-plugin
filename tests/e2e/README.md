# End-to-end onboarding test

Tests the path of a new user: install the plugin into an empty folder, run
`/coach:onboard`, `/coach:setup-profile` and a first coaching session. The
driver `run.py` starts real Claude Code sessions through the
[Agent SDK](https://code.claude.com/docs/en/agent-sdk/overview). A simulated
user answers the coach. Every step ends with checks and a PASS or FAIL, or
a SKIP when it cannot run here. The report shows "not run" for a step that
has no result in the run dir yet.

A Claude Code session can run the whole test and judge the result. Follow
[Procedure](#procedure).

The test costs tokens and needs a login, so CI does not run it. Run it
before a release and after changes to onboarding, setup-profile, the hooks or
the workspace template.

## Steps

| Step | What happens |
|---|---|
| `install` | `claude plugin marketplace add <source> --scope project` and `claude plugin install coach@zato-marketplace --scope project` in an empty folder |
| `onboard` | new session, `/coach:onboard`, no platform, local git |
| `setup-profile` | new session, `/coach:setup-profile` until the profile is complete |
| `first-session` | new session, `/coach:plan week` until a new coaching-session doc is concluded |
| `missing-python3` | new session in the workspace, `python3` off `PATH` |
| `missing-uv` | new session in the workspace, `uv` off `PATH` |
| `missing-git` | `claude plugin marketplace add` from GitHub in a new folder, `git` off `PATH` |
| `missing-node` | install and `/coach:onboard` in a new folder with Hevy chosen, `node`, `npx` and `npm` off `PATH` |
| `connector-intervals` | install and `/coach:onboard` in a new folder with Intervals.icu, then a new session with the account's credentials in `.env` only |

Each chat step is a new session, as for a user who restarts Claude Code. The
`missing-*` steps leave one tool off the nested sessions' `PATH`. The steps
in a new folder (`missing-git`, `missing-node`, `connector-intervals`) each
act as one more new user, with their own workspace and config dir.

`report.md` lists the checks of each step by name. Every chat step also
checks that each session loads exactly the plugin under test and only
the workspace's MCP servers, and that no hook fails (non-zero exit or an
outcome other than success). With the parent login (see below), every step
checks that your own Claude config is unchanged.

## Requirements

- `claude` (Claude Code), `uv` and `git` on your `PATH`.
- A login for the nested sessions. See [Authentication](#authentication).

## Run

From the repository root:

```bash
uv run tests/e2e/run.py all
```

The driver creates a run dir (a new temp folder, or `--root DIR`), prints its
path, runs the steps in order and stops at the first FAIL. A full run takes
about 5 to 10 minutes.

The run dir must be outside any git repo and any folder with a `CLAUDE.md`,
`CLAUDE.local.md`, `.claude/CLAUDE.md` or `AGENTS.md` above it. Claude Code
would read these files, and onboarding does not run `git init` inside a
repo. The driver refuses such a `--root`.

Options:

- `--source local` (default) installs from this checkout, with uncommitted
  changes. `--source github` installs from `zato-coach/zato-coach-plugin`,
  as a user does.
  With options 1 and 2 and `--source local`, Claude Code reads the plugin
  from this checkout during the run, so do not edit it or switch branches
  while the test runs.
- `--model` sets the coach model (default `sonnet`). `--persona-model` sets
  the simulated user's model (default `haiku`).

To run one step again against an existing run, or to rewrite the report:

```bash
uv run tests/e2e/run.py onboard --root DIR
uv run tests/e2e/run.py report --root DIR
```

A step runs on the workspace as the steps before it left it. To repeat a
chat step on a clean state, start a new run.

## Authentication

The driver reads only the variables below, in this order, and
`CLAUDE_CONFIG_DIR` in option 3. It never passes an `ANTHROPIC_API_KEY` or
`CLAUDE_CODE_OAUTH_TOKEN` from your environment into the test.

1. `ZATO_E2E_CLAUDE_TOKEN`: a token from `claude setup-token` (Claude
   subscription). The driver passes it as `CLAUDE_CODE_OAUTH_TOKEN` to the
   nested sessions only.
2. `ZATO_E2E_ANTHROPIC_API_KEY`: an Anthropic API key. The driver passes it
   as `ANTHROPIC_API_KEY` to the nested sessions only.
3. Neither set: the nested sessions use the login stored in your own Claude
   Code config dir. The report says that isolation is partial:
   - the chat steps run with your config dir, with user settings and user
     plugins off, and load the installed plugin copy directly. They do not
     prove that Claude Code finds the plugin through the workspace's project
     settings;
   - the coach sees your account, for example its email;
   - the session transcripts go to your config dir;
   - Claude Code writes the run folders to `~/.claude.json` (project
     history and trust state). The unchanged-config check does not cover
     that file.

With 1 or 2, the chat steps run in the isolated config dir, as on a new
machine.

If your own Claude Code logs in through `ANTHROPIC_API_KEY`, set
`ZATO_E2E_ANTHROPIC_API_KEY` instead; option 3 does not see that variable.
Amazon Bedrock and Google Vertex logins are not supported.

The report gives the SDK's cost as "API-price estimate". With a
subscription login, that is not what you pay.

## Connector step

`connector-intervals` needs an Intervals.icu test account. Set its
credentials before the run:

```bash
export ZATO_E2E_INTERVALS_API_KEY="..."
export ZATO_E2E_INTERVALS_ATHLETE_ID="i12345"
```

Without both, the step reports SKIP and the other steps run as usual. The
driver never reads `INTERVALS_API_KEY` or `INTERVALS_ATHLETE_ID` from your
environment, so a key of your own account stays out of the test. Do not
use a real athlete's account: the coach reads its data.

The simulated user keeps the key out of the chat. After onboarding, the
driver appends two `NAME=value` lines without `export` to the workspace
`.env`, as the user would. The next session starts without the variables
in its environment, as plain `claude` does, so the server must load `.env`
itself. The key is then in the run dir; delete the run dir or keep it
private. On macOS the onboarding can open `.env` in TextEdit
(`/coach:add-connector` runs `open -e .env`); close it. Before its first
message, that session waits until the `intervals-icu` server has started,
and the report gives the server's status and error. intervals-kit starts
without keys and returns an error as a normal tool result, so the step
counts a tool call only when it returns data without an `"error"` key.

## Isolation

- The workspace is an empty folder in the run dir.
- `CLAUDE_CONFIG_DIR` is a new folder in the run dir. The install steps
  always use it.
- The nested sessions get a new environment. Only the variables in
  `KEEP_ENV` in `run.py` come from yours: `USER`, `LOGNAME`, `PATH`,
  locale, `TERM`, temp dir, and the proxy and CA settings. Your platform
  keys, such as `INTERVALS_API_KEY`, and all tokens stay out.
  `connector-intervals` writes the test account's `ZATO_E2E_*` values to the
  workspace `.env` only.
- A `missing-*` step sets `PATH` to a folder of symlinks to the executables
  on your `PATH`, without the tool under test.
- `HOME` is a new folder in the run dir. The nested shells do not read your
  shell files, such as `~/.zshenv` and `~/.bashrc`, and tools that find
  their credentials through `HOME`, such as `gh` with `~/.config/gh`, do not
  find yours. ssh finds the home through the user account, not `HOME`, so
  it still reads your `~/.ssh` and finds your keys. The coach can still
  read your home folder by its full path; the steps do not do that.
- uv uses your uv cache and your managed Pythons (`UV_CACHE_DIR`,
  `UV_PYTHON_INSTALL_DIR`). Other caches, such as the npm cache, start
  empty in the run home.
- With the parent login and no `CLAUDE_CONFIG_DIR`, the run home links to
  your `~/.claude` and `~/.claude.json`, so Claude Code finds your login.
- git reads an empty global config and no system config, so git has no
  identity, as on a new machine.
- The account's claude.ai connectors are switched off
  (`ENABLE_CLAUDEAI_MCP_SERVERS=false`).
- The sessions run in permission mode `default`, whatever mode the account
  sets. Permission prompts are allowed with the rule Claude Code suggests, as
  a user who picks "Yes, and don't ask again" does. With the parent login,
  only rules for the workspace and the session are kept; a rule for your user
  settings is not. The report counts the prompts that such a user sees.

## Simulated user

`persona.md` holds the simulated user: scripted answers to `AskUserQuestion`
by question header in the frontmatter, and the facts the user knows in the
body. A question with a header that is not in the list goes to the simulated
user, and the report lists it. Free-text turns come from a separate model
call that sees the persona and the conversation of the step.

A chat step stops when its goal is reached (onboard, missing-node and the
onboarding of connector-intervals: an onboarding session is active;
setup-profile: the onboarding session is concluded; first-session: a new
coaching-session doc is concluded; the second session of connector-intervals:
after one turn), when the simulated user replies `<done>`, or at the turn cap.
The report notes a turn cap.

## Output

```
<run dir>/
  report.md               result per step, checks, prompts, notes, cost
  run.json                plugin source and commit, Claude Code version, install path
  gitconfig               the global git config (no identity, no ignore rules)
  bin-without-<tool>/     the PATH of missing-python3 and missing-uv
  workspace/              the user's workspace
  config/                 the isolated Claude config dir
  home/                   HOME of all nested sessions, also of the missing-git,
                          missing-node and connector-intervals users
  missing-git/, missing-node/, connector-intervals/
                          one new user each: workspace, config dir and, for a
                          missing tool, bin-without-<tool>/
  steps/<step>/
    transcript.md         the conversation as the user sees it, plus hook context
    events.jsonl          every SDK message
    result.json           checks and counters of the step
```

## Procedure

For a Claude Code session that runs the test:

1. Run `uv run tests/e2e/run.py all` from the repository root. It runs for
   5 to 10 minutes; run it in the background.
2. Read `report.md`. A step passes when all its checks pass. For each FAIL,
   read the check detail and the transcript of the step. A SKIP step could
   not run here; its note gives the reason.
3. Read each `transcript.md`, also for steps that pass. Look for:
   - wrong or outdated instructions to the user (commands, file names, steps);
   - questions the coach asks twice, or answers it ignores;
   - errors in tool calls, and how the coach recovered;
   - hook context or hook messages that are missing, repeated or wrong;
   - permission prompts that a new user would not understand;
   - edits outside the workspace, or changes the user did not ask for.
4. Report per step: PASS, FAIL or SKIP with its reason, then the rough edges with the step, the
   transcript line and a proposed fix. File each rough edge as an issue or
   fix it. Decide each fix by [Fix the Plugin or Trust the Model](../../docs/design-rules.md#fix-the-plugin-or-trust-the-model).
