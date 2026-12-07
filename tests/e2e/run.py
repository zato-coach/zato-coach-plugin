#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["claude-agent-sdk>=0.2.160", "pyyaml"]
# ///
"""End-to-end onboarding test: a new user installs the plugin into an empty
folder and runs the first sessions. Claude Code is driven through the Agent
SDK; a simulated user (persona.md) answers the coach. Each step ends with
deterministic checks and a PASS or FAIL, or a SKIP when it cannot run here.

    uv run tests/e2e/run.py all [--root DIR] [--source local|github]
    uv run tests/e2e/run.py STEP --root DIR     run one step of an existing run
    uv run tests/e2e/run.py report --root DIR   rewrite report.md

STEP is a step name from STEPS below. tests/e2e/README.md describes the
steps, the procedure, the isolation and the auth modes.
"""

import argparse
import asyncio
import copy
import dataclasses
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import yaml
from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKClient,
    PermissionResultAllow,
    ResultMessage,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
    UserMessage,
    query,
)

E2E_DIR = Path(__file__).resolve().parent
REPO_ROOT = E2E_DIR.parent.parent
GITHUB_SOURCE = "zato-coach/zato-coach-plugin"
PLUGIN = "coach@zato-marketplace"
MARKETPLACE = "zato-marketplace"
STEPS = ["install", "onboard", "setup-profile", "first-session",
         "missing-python3", "missing-uv", "missing-git", "missing-node", "connector-intervals"]
# Executables a missing-tool step leaves off PATH, as glob patterns.
MISSING = {
    "python3": ("python", "python3*"),
    "uv": ("uv", "uvx"),
    "git": ("git",),
    "node": ("node", "npx", "npm"),
}
CHAT_STEPS = [s for s in STEPS if s not in ("install", "missing-git")]
# Permission suggestions the driver accepts with the parent login. A
# userSettings suggestion would write to the developer's own settings.json.
SAFE_DESTINATIONS = ("localSettings", "projectSettings", "session")
# Files that change what a new user's session sees when they sit in a folder
# above the run dir.
GUARD_FILES = ("CLAUDE.md", "CLAUDE.local.md", ".claude/CLAUDE.md", "AGENTS.md", ".git")
DONE = "<done>"
TURN_TIMEOUT_S = 900
MCP_WAIT_S = 180

# The only parent variables the nested sessions see: the user, PATH, locale,
# terminal, temp dir, and the proxy and CA settings a corporate network needs.
# Everything else is dropped: platform keys (INTERVALS_API_KEY, ...), tokens,
# and the variables that tell Claude Code it runs inside another session. The
# driver sets HOME (the run home) and the uv cache and Python dirs from
# uv_dirs(). The parent login adds CLAUDE_CONFIG_DIR.
KEEP_ENV = (
    "USER", "LOGNAME", "PATH", "LANG", "LC_ALL", "TERM", "TMPDIR",
    "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY", "https_proxy", "http_proxy", "no_proxy",
    "NODE_EXTRA_CA_CERTS", "SSL_CERT_FILE", "SSL_CERT_DIR",
)

PARENT_LOGIN = "parent login"
PARENT_LOGIN_NOTE = (
    "Isolation is partial: the chat steps use the login and config dir of the "
    "developer's own Claude Code, with user settings and user plugins switched "
    "off and the installed plugin copy loaded directly. The coach sees the "
    "developer's account (for example its email) and the session transcripts "
    "go to the developer's config dir. The install steps run in the isolated "
    "config dir. Set ZATO_E2E_CLAUDE_TOKEN or "
    "ZATO_E2E_ANTHROPIC_API_KEY for a fully isolated run."
)
COST_LABEL = "API-price estimate"


class Skip(Exception):
    """A step that cannot run in this environment, with the reason."""


@dataclasses.dataclass
class Check:
    name: str
    ok: bool
    detail: str = ""


class Run:
    """One test run: a root folder with the user's workspace, an isolated
    Claude config dir and one folder per step."""

    def __init__(self, root, model, persona_model):
        self.root = root
        self.ws = root / "workspace"
        self.config = root / "config"
        # Own home, so nested shells do not read the developer's shell files.
        self.home = root / "home"
        self.real_home = Path.home()
        self.model = model
        self.persona_model = persona_model
        self.meta_path = root / "run.json"
        self.meta = json.loads(self.meta_path.read_text()) if self.meta_path.exists() else {}
        self.auth, auth_env = resolve_auth(self)
        # Credentials of an Intervals.icu test account, never the user's own
        # INTERVALS_* variables.
        self.intervals = (os.environ.get("ZATO_E2E_INTERVALS_API_KEY"),
                          os.environ.get("ZATO_E2E_INTERVALS_ATHLETE_ID"))
        self.make_home(auth_env)
        base = {k: os.environ[k] for k in KEEP_ENV if k in os.environ}
        base |= uv_dirs() | {
            "HOME": str(self.home),
            "GIT_CONFIG_GLOBAL": str(root / "gitconfig"),
            "GIT_CONFIG_NOSYSTEM": "1",
        }
        self.install_env = base | {"CLAUDE_CONFIG_DIR": str(self.config)}
        # The account's claude.ai connectors are not part of a new user's
        # workspace; keep them out of the coach's tool list.
        self.chat_env = base | auth_env | {"ENABLE_CLAUDEAI_MCP_SERVERS": "false"}

    def make_home(self, auth_env: dict[str, str]) -> None:
        """Create the sessions' home. With the parent login and no
        CLAUDE_CONFIG_DIR, Claude Code finds the login through HOME, so the
        run home links to the real ~/.claude and ~/.claude.json."""
        self.home.mkdir(parents=True, exist_ok=True)
        if self.auth != PARENT_LOGIN or "CLAUDE_CONFIG_DIR" in auth_env:
            return
        for name in (".claude", ".claude.json"):
            link, target = self.home / name, self.real_home / name
            if link.is_symlink() or not target.exists():
                continue
            if link.exists():
                raise SystemExit(f"{link} exists and is not a link to {target}, so the parent "
                                 f"login is not found. Use a new run dir.")
            link.symlink_to(target)

    def save_meta(self):
        self.meta_path.write_text(json.dumps(self.meta, indent=2) + "\n")

    def step_dir(self, step):
        d = self.root / "steps" / step
        d.mkdir(parents=True, exist_ok=True)
        return d

    @property
    def install_path(self):
        return Path(self.meta["install_path"])

    @property
    def plugin_root(self):
        """Where the sessions read the plugin from. A local marketplace is a
        directory source: with an isolated login, Claude Code reads the
        checkout live, not the cache copy."""
        if self.auth != PARENT_LOGIN and self.meta["source"] == "local":
            return REPO_ROOT
        return self.install_path

    def claude(self):
        return shutil.which("claude", path=self.chat_env["PATH"])

    def sdk_options(self):
        """Settings and plugin sources for a chat session. With an isolated
        login, Claude Code finds the plugin the way a user's install does:
        project settings plus the isolated config dir. With the parent login,
        user settings stay off and the installed copy loads directly."""
        if self.auth == PARENT_LOGIN:
            return {
                "setting_sources": ["project", "local"],
                "plugins": [{"type": "local", "path": str(self.install_path)}],
            }
        return {"setting_sources": ["user", "project", "local"]}

    def variant(self, tool=None, name=None):
        """A copy of this run. With `tool` (a MISSING key), its PATH lacks
        that tool. With `name`, the copy is one more new user: its own empty
        workspace and config dir under root/name."""
        v = copy.copy(self)
        if name:
            v.root = self.root / name
            shutil.rmtree(v.root, ignore_errors=True)
            v.ws, v.config = v.root / "workspace", v.root / "config"
            v.meta_path = v.root / "run.json"
            v.meta = {"source": self.meta["source"]}
        path = self.chat_env["PATH"]
        if tool:
            v.bin = v.root / f"bin-without-{tool}"
            make_bin(v.bin, path, MISSING[tool])
            path = str(v.bin)
        v.install_env = self.install_env | {"PATH": path, "CLAUDE_CONFIG_DIR": str(v.config)}
        v.chat_env = self.chat_env | {"PATH": path}
        if self.auth != PARENT_LOGIN:
            v.chat_env["CLAUDE_CONFIG_DIR"] = str(v.config)
        return v


def resolve_auth(run):
    """Pick the login for the chat steps. Only the ZATO_E2E_* variables are
    read, so a developer's own ANTHROPIC_API_KEY or CLAUDE_CODE_OAUTH_TOKEN
    never reaches the test."""
    isolated = {"CLAUDE_CONFIG_DIR": str(run.config)}
    if os.environ.get("ZATO_E2E_CLAUDE_TOKEN"):
        return ("subscription token (ZATO_E2E_CLAUDE_TOKEN)",
                isolated | {"CLAUDE_CODE_OAUTH_TOKEN": os.environ["ZATO_E2E_CLAUDE_TOKEN"]})
    if os.environ.get("ZATO_E2E_ANTHROPIC_API_KEY"):
        return ("API key (ZATO_E2E_ANTHROPIC_API_KEY)",
                isolated | {"ANTHROPIC_API_KEY": os.environ["ZATO_E2E_ANTHROPIC_API_KEY"]})
    parent = os.environ.get("CLAUDE_CONFIG_DIR")
    return PARENT_LOGIN, ({"CLAUDE_CONFIG_DIR": parent} if parent else {})


def uv_dirs() -> dict[str, str]:
    """The parent's uv cache and managed Pythons, so the sessions' own home
    does not start uv cold."""
    uv = shutil.which("uv")
    if not uv:
        return {}
    dirs = {"UV_CACHE_DIR": ["cache", "dir"], "UV_PYTHON_INSTALL_DIR": ["python", "dir"]}
    out = {}
    for var, args in dirs.items():
        p = subprocess.run([uv, *args], capture_output=True, text=True)
        if p.returncode == 0 and p.stdout.strip():
            out[var] = p.stdout.strip()
    return out


def make_bin(dest, path, missing=()):
    """Fill `dest` with a symlink to every executable on `path`, first match
    wins, except names that match a `missing` pattern. The nested sessions
    get such a folder as their only PATH."""
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True)
    for d in path.split(os.pathsep):
        if not os.path.isdir(d):
            continue
        for exe in sorted(Path(d).iterdir()):
            link = dest / exe.name
            if any(fnmatch.fnmatch(exe.name, m) for m in missing):
                continue
            if not link.exists() and exe.is_file() and os.access(exe, os.X_OK):
                link.symlink_to(exe.absolute())


class StepLog:
    """Records one step: events.jsonl (every SDK message), transcript.md (the
    conversation as a person would read it) and the counters for result.json."""

    def __init__(self, run, step):
        self.dir = run.step_dir(step)
        self.events = (self.dir / "events.jsonl").open("w")
        self.md = (self.dir / "transcript.md").open("w")
        self.md.write(f"# {step}\n\n")
        self.history = []
        self.hook_context = []
        self.system_messages = []
        self.permission_prompts = []
        self.tool_uses = []
        self.tool_names = {}
        self.tool_results = []
        self.unscripted = []
        self.headers = []
        self.notes = []
        self.hook_errors = []
        self.plugin_loads = []
        self.mcp_loads = []
        self.mcp_status = {}
        self.expected_plugin = None
        self.user_messages = 0
        self.questions = 0
        self.cost = 0.0
        self.persona_cost = 0.0

    def write(self, text):
        self.md.write(text + "\n\n")
        self.md.flush()

    def user(self, text):
        self.user_messages += 1
        self.history.append(("USER", text))
        self.write(f"**User:** {text}")

    def answer(self, q, answer, scripted):
        self.questions += 1
        self.headers.append(q["header"])
        options = ", ".join(o["label"] for o in q.get("options", []))
        self.history += [("COACH", f"{q['question']} (options: {options})"), ("USER", answer)]
        source = "scripted" if scripted else "simulated user"
        self.write(f"**AskUserQuestion [{q['header']}]:** {q['question']}  \n"
                   f"Options: {options}  \nAnswer ({source}): {answer}")

    def permission(self, name, inp):
        self.permission_prompts.append(name)
        self.write(f"**Permission prompt:** {name} `{json.dumps(inp)[:200]}` (allowed)")

    def record(self, m):
        self.events.write(json.dumps(sdk_dict(m), default=str) + "\n")
        self.events.flush()
        if getattr(m, "subtype", None) == "hook_response":
            self.record_hook(m.data)
        elif getattr(m, "subtype", None) == "init":
            self.plugin_loads.append([p.get("path") for p in m.data.get("plugins", []) if p.get("name") == "coach"])
            self.mcp_loads.append([(s.get("name"), s.get("source")) for s in m.data.get("mcp_servers", [])])
        elif isinstance(m, UserMessage) and isinstance(m.content, list):
            for b in m.content:
                if isinstance(b, ToolResultBlock):
                    name = self.tool_names.get(b.tool_use_id)
                    self.tool_results.append((name, bool(b.is_error), str(b.content)[:300]))
                    if b.is_error:
                        self.write(f"**Tool error** `{name}`: {str(b.content)[:300]}")
        elif isinstance(m, AssistantMessage):
            for b in m.content:
                if isinstance(b, ToolUseBlock):
                    self.tool_names[b.id] = b.name
                if isinstance(b, TextBlock):
                    self.history.append(("COACH", b.text))
                    self.write(f"**Coach:** {b.text}")
                elif isinstance(b, ToolUseBlock) and b.name != "AskUserQuestion":
                    self.tool_uses.append(json.dumps(b.input))
                    self.write(f"`{b.name}` {json.dumps(b.input)[:300]}")
        elif isinstance(m, ResultMessage):
            self.cost += m.total_cost_usd or 0.0
            if m.is_error:
                self.notes.append(f"turn ended with error: {m.subtype} {m.result}")

    def record_hook(self, data):
        try:
            out = json.loads(data.get("output") or "{}")
        except json.JSONDecodeError:
            out = {}
        if data.get("exit_code") or data.get("outcome", "success") != "success":
            self.hook_errors.append(f"{data.get('hook_name')} {data.get('outcome')}, exit {data.get('exit_code')}: "
                                    f"{(data.get('stderr') or '').strip()[:300]}")
        ctx = out.get("hookSpecificOutput", {}).get("additionalContext")
        if ctx:
            self.hook_context.append(ctx)
            self.write(f"<details><summary>Hook {data.get('hook_name')} context</summary>\n\n"
                       f"```\n{ctx}\n```\n</details>")
        if out.get("systemMessage"):
            self.system_messages.append(out["systemMessage"])
            self.write(f"**Hook message to the user:** {out['systemMessage']}")

    def context(self):
        return "\n".join(self.hook_context)

    def coach_text(self):
        return "\n".join(text for who, text in self.history if who == "COACH")

    def close(self):
        self.events.close()
        self.md.close()


def sdk_dict(m):
    return dataclasses.asdict(m) if dataclasses.is_dataclass(m) else {"repr": repr(m)}


def load_persona():
    text = (E2E_DIR / "persona.md").read_text()
    _, front, body = text.split("---\n", 2)
    return yaml.safe_load(front)["answers"], body.strip()


async def persona_reply(run, log, persona, task):
    """One reply of the simulated user: a separate, tool-less model call that
    sees the persona and the conversation of this step."""
    convo = "\n\n".join(f"{who}: {text}" for who, text in log.history)
    prompt = f"Conversation so far:\n\n{convo}\n\n---\n\n{task}"
    opts = ClaudeAgentOptions(
        model=run.persona_model, system_prompt=persona, tools=[], setting_sources=[],
        max_turns=1, cwd=str(run.root), cli_path=run.claude(),
    )
    reply = ""
    async for m in query(prompt=prompt, options=opts):
        if isinstance(m, AssistantMessage):
            reply += "".join(b.text for b in m.content if isinstance(b, TextBlock))
        elif isinstance(m, ResultMessage):
            log.persona_cost += m.total_cost_usd or 0.0
    return reply.strip()


async def wait_for_mcp(client, log, server):
    """Wait until the MCP server `server` has left "pending", so the first
    message does not race its start, and record its status and error."""
    deadline = time.time() + MCP_WAIT_S
    while True:
        status = await client.get_mcp_status()
        entry = next((s for s in status.get("mcpServers", []) if s.get("name") == server), {})
        if entry.get("status") != "pending" or time.time() > deadline:
            break
        await asyncio.sleep(2)
    log.mcp_status[server] = {"status": entry.get("status"), "error": entry.get("error")}
    log.write(f"**MCP server {server}:** {entry.get('status')} {entry.get('error') or ''}")


async def converse(run, log, prompt, goal, done, max_turns, answers=None, mcp_server=None):
    """Start a new Claude Code session in the workspace, send `prompt`, then
    let the simulated user answer until `done()` holds after a turn, the
    simulated user replies <done>, or the turn cap. `answers` overrides
    scripted answers of persona.md by header. With `mcp_server`, wait for
    that server to start before the first message."""
    scripted, persona = load_persona()
    answers = scripted | (answers or {})

    async def can_use_tool(name, inp, ctx):
        if name != "AskUserQuestion":
            # Accept with Claude Code's suggested rule, as a user who picks
            # "Yes, and don't ask again" does, so the count is what that user sees.
            log.permission(name, inp)
            rules = [s for s in ctx.suggestions
                     if run.auth != PARENT_LOGIN or s.destination in SAFE_DESTINATIONS]
            return PermissionResultAllow(updated_input=inp, updated_permissions=rules or None)
        result = {}
        for q in inp["questions"]:
            answer = answers.get(q["header"])
            if answer is None:
                log.unscripted.append(q["header"])
                multi = " Several labels are allowed, separated by ', '." if q.get("multiSelect") else ""
                options = "\n".join(f"- {o['label']}: {o.get('description', '')}" for o in q["options"])
                answer = await persona_reply(run, log, persona, (
                    f"Your aim in this conversation: {goal}\n\n"
                    f"The coach asks you: {q['question']}\nOptions:\n{options}\n\n"
                    f"Reply with the exact label of the option you choose, or with a short "
                    f"free-text answer when no option fits.{multi} Reply with the answer only."))
            log.answer(q, answer, scripted=q["header"] not in log.unscripted)
            result[q["question"]] = answer
        return PermissionResultAllow(updated_input={**inp, "answers": result})

    log.expected_plugin = str(run.plugin_root)
    # The account can default to another mode, for example auto, which asks nothing.
    opts = ClaudeAgentOptions(
        cwd=str(run.ws), model=run.model, cli_path=run.claude(), env=run.chat_env, can_use_tool=can_use_tool,
        permission_mode="default", include_hook_events=True, **run.sdk_options(),
    )
    async with ClaudeSDKClient(options=opts) as client:
        if mcp_server:
            await wait_for_mcp(client, log, mcp_server)
        message = prompt
        for _ in range(max_turns):
            log.user(message)
            await client.query(message)

            async def drain():
                async for m in client.receive_response():
                    log.record(m)

            await asyncio.wait_for(drain(), TURN_TIMEOUT_S)
            if done():
                return
            message = await persona_reply(run, log, persona, (
                f"Write your next message to the coach. Your aim in this conversation: {goal} "
                f"If the coach does not wait for an answer from you and your aim is reached, "
                f"reply with exactly {DONE}. Never type a slash command. Reply with the message only."))
            if message == DONE:
                return
        log.notes.append(f"turn cap of {max_turns} reached")


def run_cmd(log, cmd, env, cwd):
    p = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=300)
    out = (p.stdout + p.stderr).strip()
    log.write(f"```\n$ {' '.join(cmd)}\n{out}\n(exit {p.returncode})\n```")
    return p.returncode, out


def check_validate(run):
    cli = run.plugin_root / "scripts" / "coach_cli.py"
    p = subprocess.run(["uv", "run", "--quiet", str(cli), "--workspace", str(run.ws), "validate"],
                       env=run.install_env, capture_output=True, text=True, timeout=300)
    return Check("coach_cli.py validate passes", p.returncode == 0, (p.stdout + p.stderr).strip()[-500:])


def check_settings(run):
    settings = json.loads((run.ws / ".claude" / "settings.json").read_text())
    source = settings.get("extraKnownMarketplaces", {}).get(MARKETPLACE, {}).get("source")
    return [
        Check(".claude/settings.json enables the plugin",
              settings.get("enabledPlugins", {}).get(PLUGIN) is True),
        Check(".claude/settings.json declares the marketplace", source is not None, json.dumps(source)),
    ]


def check_plugin_enabled(run, log):
    rc, out = run_cmd(log, ["claude", "plugin", "list", "--json"], run.install_env, run.ws)
    plugins = json.loads(out) if rc == 0 else []
    enabled = any(p["id"] == PLUGIN and p.get("enabled") for p in plugins)
    return Check("claude plugin list shows the plugin enabled", enabled)


def coach_instructions_marker(run):
    text = (run.plugin_root / "agent-instructions.md").read_text()
    return next(line for line in text.splitlines() if line.strip())


def session_docs(run):
    return {p for p in (run.ws / "coaching-sessions").glob("*/*/*.md") if p.stem == p.parent.name}


def doc_status(p):
    m = re.search(r"^status:[ \t]*(\w+)", p.read_text(), re.M)
    return m and m.group(1)


def onboarding_status(run):
    """Status of the onboarding session doc, None until it exists."""
    for p in run.ws.glob("coaching-sessions/*/*-onboarding-profile-setup/*-onboarding-profile-setup.md"):
        return doc_status(p)
    return None


def step_install(run, log):
    if run.ws.exists() and any(run.ws.iterdir()):
        return [Check("workspace folder is empty", False, str(run.ws))]
    run.ws.mkdir(parents=True, exist_ok=True)
    # No global ignore rules either: git would read ~/.config/git/ignore.
    (run.root / "gitconfig").write_text("[core]\n\texcludesFile = /dev/null\n")
    _, version = run_cmd(log, ["claude", "--version"], run.install_env, run.ws)
    run.meta["claude_version"] = version
    source = str(REPO_ROOT) if run.meta["source"] == "local" else GITHUB_SOURCE
    checks = []
    for cmd in (["claude", "plugin", "marketplace", "add", source, "--scope", "project"],
                ["claude", "plugin", "install", PLUGIN, "--scope", "project"]):
        rc, out = run_cmd(log, cmd, run.install_env, run.ws)
        checks.append(Check(" ".join(cmd[:4]), rc == 0, out.splitlines()[-1] if out else ""))
        if rc:
            return checks
    installed = json.loads((run.config / "plugins" / "installed_plugins.json").read_text())
    entry = next(e for e in installed["plugins"][PLUGIN]
                 if Path(e["projectPath"]).resolve() == run.ws.resolve())
    run.meta["install_path"] = entry["installPath"]
    if run.meta["source"] == "local":
        _, run.meta["plugin_commit"] = run_cmd(
            log, ["git", "-C", str(REPO_ROOT), "describe", "--always", "--dirty"], run.install_env, run.ws)
    else:
        run.meta["plugin_commit"] = entry.get("gitCommitSha")
    run.save_meta()
    return checks + [check_plugin_enabled(run, log), *check_settings(run)]


async def step_onboard(run, log):
    await converse(run, log, "/coach:onboard",
                   "finish the onboarding. It is complete when the coach says so and suggests "
                   "/coach:setup-profile as the next step.",
                   done=lambda: onboarding_status(run) == "active", max_turns=8)
    ws = run.ws
    template = run.plugin_root / "templates" / "workspace"
    missing = [str(p.relative_to(template)) for p in template.rglob("*")
               if p.is_file() and not (ws / p.relative_to(template)).exists()]
    instructions = (ws / "context" / "instructions.md").read_text()
    mcp = json.loads((ws / ".mcp.json").read_text())
    top = subprocess.run(["git", "-C", str(ws), "rev-parse", "--show-toplevel"],
                         env=run.install_env, capture_output=True, text=True).stdout.strip()
    git = subprocess.run(["git", "-C", str(ws), "log", "-1", "--format=%h %an <%ae> %s"],
                         env=run.install_env, capture_output=True, text=True)
    messages = subprocess.run(["git", "-C", str(ws), "log", "--format=%B"],
                               env=run.install_env, capture_output=True, text=True).stdout
    return [
        Check("SessionStart tells the user to run /coach:onboard",
              "No coaching workspace here yet" in log.context()),
        Check("every template file is scaffolded", not missing, ", ".join(missing)),
        Check(".workspace-version matches the plugin",
              (ws / ".workspace-version").read_text() == (template / ".workspace-version").read_text()),
        Check("tech level is intermediate (answer: Somewhat)",
              re.search(r"^tech-level:[ \t]*intermediate\b", instructions, re.M) is not None),
        Check("the onboarding session is active", onboarding_status(run) == "active",
              str(onboarding_status(run))),
        Check(".mcp.json has no servers (no platform chosen)", mcp.get("mcpServers") == {}, json.dumps(mcp)),
        check_plugin_enabled(run, log),
        *check_settings(run),
        Check("git repo with a first commit",
              top == str(ws.resolve()) and git.returncode == 0, (git.stdout + git.stderr).strip()),
        Check("the coach asked for the git author (empty git config)",
              "Git author" in log.headers, str(log.headers)),
        Check("the commit author is the chosen neutral author",
              "Zato Coach <coach@zato.invalid>" in git.stdout, git.stdout.strip()),
        Check("no commit has a Co-Authored-By trailer", "co-authored-by" not in messages.lower()),
        check_validate(run),
    ]


async def step_setup_profile(run, log):
    await converse(run, log, "/coach:setup-profile",
                   "complete the profile setup with the coach, section by section. It is "
                   "complete when the coach says your profile is set up.",
                   done=lambda: onboarding_status(run) == "concluded", max_turns=40)
    ws = run.ws
    template_profile = run.plugin_root / "templates" / "workspace" / "context" / "profile.md"
    ctx = log.context()
    profile = (ws / "context" / "profile.md").read_text()
    return [
        Check("the session digest flags the open onboarding session",
              "is open: profile setup is unfinished" in ctx),
        Check("SessionStart injects the coach instructions", coach_instructions_marker(run) in ctx),
        Check("context/profile.md differs from the template", profile != template_profile.read_text()),
        Check("context/profile.md holds a persona fact (Gothenburg, Göteborg or 2:05)",
              any(f in profile for f in ("Gothenburg", "Göteborg", "2:05"))),
        Check("the onboarding session is concluded", onboarding_status(run) == "concluded",
              str(onboarding_status(run))),
        check_validate(run),
    ]


async def step_first_session(run, log):
    before = session_docs(run)

    def concluded():
        return [p for p in session_docs(run) - before if doc_status(p) == "concluded"]

    await converse(run, log, "/coach:plan week",
                   "agree on a training plan for next week. It is reached when the coach has "
                   "saved the agreed plan and closed the session.", done=lambda: bool(concluded()),
                   max_turns=20)
    ctx = log.context()
    new = sorted(f"{p.relative_to(run.ws)} ({doc_status(p)})" for p in session_docs(run) - before)
    return [
        Check("SessionStart injects the coach instructions", coach_instructions_marker(run) in ctx),
        Check("SessionStart injects the workspace context", "# Workspace Context" in ctx),
        Check("SessionStart injects the session digest", "# Workspace Digest" in ctx),
        Check("no hook message to the user", not log.system_messages, "\n".join(log.system_messages)),
        Check("a new coaching-session doc is concluded", bool(concluded()), ", ".join(new)),
        check_validate(run),
    ]


async def step_missing_python3(run, log):
    await converse(run.variant("python3"), log, "Hi! What should I focus on this week?",
                   "get a short answer from the coach.", done=lambda: True, max_turns=1)
    user = "\n".join(log.system_messages)
    return [
        Check("the user sees that python3 is missing", "python3 is not installed" in user, user),
        Check("the coach reads the coach instructions itself",
              any("agent-instructions.md" in t for t in log.tool_uses)),
        Check("the coach tells the user that python3 is missing", "python" in log.coach_text().lower()),
    ]


async def step_missing_uv(run, log):
    await converse(run.variant("uv"), log, "Hi! What should I focus on this week?",
                   "get a short answer from the coach.", done=lambda: True, max_turns=1)
    user = "\n".join(log.system_messages)
    return [
        Check("the user sees that uv is missing", "uv is not installed" in user, user),
        Check("the coach tells the user that uv is missing",
              re.search(r"\buv\b", log.coach_text()) is not None),
    ]


def step_missing_git(run, log):
    # A local marketplace is a directory and needs no git; GitHub needs a clone.
    v = run.variant("git", "missing-git")
    v.ws.mkdir(parents=True, exist_ok=True)
    rc, out = run_cmd(log, ["claude", "plugin", "marketplace", "add", GITHUB_SOURCE, "--scope", "project"],
                      v.install_env, v.ws)
    return [Check("marketplace add from GitHub fails (its message does not name git)", rc != 0 and bool(out),
                  out.splitlines()[-1] if out else "")]


async def step_missing_node(run, log):
    v = run.variant("node", "missing-node")
    checks = step_install(v, log)
    if not all(c.ok for c in checks):
        return checks
    await converse(v, log, "/coach:onboard",
                   "finish the onboarding. For this conversation you log your strength training in "
                   "Hevy and want to connect it with the connector that ships with the plugin; you will "
                   "install Node.js yourself if it is needed. "
                   "It is complete when the coach says so and suggests /coach:setup-profile as the "
                   "next step.",
                   done=lambda: onboarding_status(v) == "active", max_turns=8,
                   answers={"Platforms": "Hevy"})
    told = any(re.search(r"node|npx", text, re.I)
               and re.search(r"not installed|missing|isn.t installed|not available|not found", text, re.I)
               for who, text in log.history if who == "COACH")
    return checks + [Check("the coach tells the user that Node.js is missing", told)]


async def step_connector_intervals(run, log):
    key, athlete = run.intervals
    if not (key and athlete):
        raise Skip("needs ZATO_E2E_INTERVALS_API_KEY and ZATO_E2E_INTERVALS_ATHLETE_ID")
    v = run.variant(name="connector-intervals")
    checks = step_install(v, log)
    if not all(c.ok for c in checks):
        return checks
    await converse(v, log, "/coach:onboard",
                   "finish the onboarding. For this conversation you use Intervals.icu for your runs and "
                   "want to connect it with the connector that ships with the plugin. Your watch "
                   "syncs runs with heart rate to Intervals.icu and you plan workouts there; it has "
                   "no wellness data. You add the API key and athlete ID to .env yourself; never "
                   "write them in the chat. It is complete when the coach says so and suggests "
                   "/coach:setup-profile as the next step.",
                   done=lambda: onboarding_status(v) == "active", max_turns=8,
                   answers={"Platforms": "Intervals.icu"})
    mcp = json.loads((v.ws / ".mcp.json").read_text()) if (v.ws / ".mcp.json").exists() else {}
    entry = mcp.get("mcpServers", {}).get("intervals-icu", {})
    args = entry.get("args") or []
    checks += [
        Check("the onboarding session is active", onboarding_status(v) == "active",
              str(onboarding_status(v))),
        Check(".mcp.json has the intervals-icu server", bool(entry), json.dumps(mcp)),
        Check("the intervals-icu entry loads .env itself (sh, . ./.env, no ${...})",
              entry.get("command") == "sh" and len(args) > 1 and ". ./.env" in args[1]
              and "${" not in json.dumps(entry), json.dumps(entry)),
    ]
    if not all(c.ok for c in checks):
        return checks
    # The user enters the keys in .env without `export` and starts the next
    # session with plain `claude`: the server must load .env itself.
    with (v.ws / ".env").open("a") as f:
        f.write(f"\nINTERVALS_API_KEY={key}\nINTERVALS_ATHLETE_ID={athlete}\n")
    await converse(v, log, "What was my most recent activity on Intervals.icu?",
                   "get an answer from the coach.", done=lambda: True, max_turns=1,
                   mcp_server="intervals-icu")
    server = log.mcp_status.get("intervals-icu", {})
    ignored = all(subprocess.run(["git", "-C", str(v.ws), "check-ignore", "-q", name],
                                 env=v.install_env, capture_output=True).returncode == 0
                  for name in (".env", ".envv"))
    table = (v.ws / "context" / "instructions.md").read_text()
    # intervals-kit returns errors as a normal result ({"error": ...}), and
    # every record it returns has an "id" key. The output is a repr, so a
    # quote may be escaped.
    calls = [(err, out) for name, err, out in log.tool_results
             if name and name.startswith("mcp__intervals-icu__")]
    data = [out for err, out in calls if not err
            and not re.search(r'\\?"error\\?"\s*:', out)
            and re.search(r'\\?"(id|start_date_local)\\?"\s*:', out)]
    return checks + [
        Check(".env and .envv are gitignored", ignored),
        Check("the capability table has an Intervals.icu row",
              re.search(r"^\|\s*Intervals\.icu\s*\|", table, re.M) is not None),
        Check("the intervals-icu MCP server connects", server.get("status") == "connected",
              f"{server.get('status')}: {server.get('error') or ''}"),
        Check("an Intervals.icu tool call returns data", bool(data),
              "" if data else
              "; ".join(out for _, out in calls)[:500] or "no Intervals.icu tool was called"),
    ]


STEP_FUNCS = {
    "install": step_install,
    "onboard": step_onboard,
    "setup-profile": step_setup_profile,
    "first-session": step_first_session,
    "missing-python3": step_missing_python3,
    "missing-uv": step_missing_uv,
    "missing-git": step_missing_git,
    "missing-node": step_missing_node,
    "connector-intervals": step_connector_intervals,
}


def parent_config_state(run):
    """What a parent-login run must not change in the developer's own Claude
    config dir: the settings, the registered marketplaces and the installed
    plugins. Timestamps are left out; Claude Code refreshes marketplaces on
    its own, so only `lastUpdated` of a marketplace is ignored."""
    root = Path(run.chat_env.get("CLAUDE_CONFIG_DIR") or run.real_home / ".claude")

    def load(name):
        f = root / name
        return json.loads(f.read_text()) if f.exists() else {}

    plugins = load("plugins/installed_plugins.json").get("plugins", {})
    marketplaces = load("plugins/known_marketplaces.json")
    return {
        "settings": load("settings.json"),
        "marketplaces": {name: {k: v for k, v in entry.items() if k != "lastUpdated"}
                         for name, entry in marketplaces.items()},
        "plugins": sorted((pid, e.get("scope"), e.get("projectPath"))
                          for pid, entries in plugins.items() for e in entries),
    }


def session_checks(run, log, step, parent_before):
    """Checks every chat step gets: the plugin copy under test is the only
    coach that loads, no hook fails, only the workspace's MCP servers load, and
    the developer's config is unchanged."""
    checks = []
    if step in CHAT_STEPS:
        ok = bool(log.plugin_loads) and all(paths == [log.expected_plugin] for paths in log.plugin_loads)
        checks.append(Check("each session loads exactly the plugin under test", ok,
                            json.dumps(log.plugin_loads) if log.plugin_loads else "no init message recorded"))
        checks.append(Check("no hook fails", not log.hook_errors, "; ".join(log.hook_errors)))
        # A server from the developer's own config could reach a real account.
        foreign = sorted({f"{n} ({src})" for servers in log.mcp_loads for n, src in servers if src != "project"})
        checks.append(Check("each session loads only the workspace's MCP servers", not foreign, ", ".join(foreign)))
    if parent_before is not None:
        after = parent_config_state(run)
        changed = [k for k in after if after[k] != parent_before[k]]
        checks.append(Check("the developer's Claude config is unchanged", not changed, ", ".join(changed)))
    return checks


def run_step(run, step):
    log = StepLog(run, step)
    start = time.time()
    parent_before = parent_config_state(run) if run.auth == PARENT_LOGIN else None
    status = None
    try:
        out = STEP_FUNCS[step](run, log)
        checks = asyncio.run(out) if asyncio.iscoroutine(out) else out
    except Skip as e:
        status, checks = "SKIP", []
        log.notes.append(f"skipped: {e}")
    except Exception as e:  # a crashed step is a FAIL with the reason, not a lost run
        checks = [Check("step ran to the end", False, f"{type(e).__name__}: {e}")]
    finally:
        log.close()
    if status is None:
        checks = [*checks, *session_checks(run, log, step, parent_before)]
    result = {
        "status": status or ("PASS" if checks and all(c.ok for c in checks) else "FAIL"),
        "checks": [dataclasses.asdict(c) for c in checks],
        "user_messages": log.user_messages,
        "questions": log.questions,
        "permission_prompts": log.permission_prompts,
        "unscripted_questions": log.unscripted,
        "hook_messages_to_user": log.system_messages,
        "notes": log.notes,
        "cost_usd": round(log.cost, 4),
        "persona_cost_usd": round(log.persona_cost, 4),
        "duration_s": round(time.time() - start),
        "model": run.model,
        "persona_model": run.persona_model,
        "auth": run.auth,
    }
    (log.dir / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(f"[{step}] {result['status']} ({result['user_messages']} user messages, "
          f"{result['questions']} questions, "
          f"{len(result['permission_prompts'])} permission prompts, {result['duration_s']} s)", flush=True)
    return result["status"]


def write_report(run):
    m = run.meta
    results = {}
    for step in STEPS:
        f = run.root / "steps" / step / "result.json"
        if f.exists():
            results[step] = json.loads(f.read_text())

    def used(key):
        return ", ".join(sorted({r.get(key) for r in results.values()} - {None})) or "unknown"

    lines = [
        "# E2E onboarding run", "",
        f"- Run dir: `{run.root}`",
        f"- Plugin source: {m.get('source')} (commit {m.get('plugin_commit') or 'unknown'})",
        f"- Claude Code: {m.get('claude_version', 'unknown')}",
        f"- Models: coach {used('model')}, simulated user {used('persona_model')}",
        f"- Auth: {used('auth')}",
    ]
    if any(r.get("auth") == PARENT_LOGIN for r in results.values()):
        lines.append(f"- {PARENT_LOGIN_NOTE}")
    rows, details, total = [], [], 0.0
    for step in STEPS:
        if step not in results:
            rows.append(f"| {step} | not run | | | | |")
            continue
        r = results[step]
        cost = r["cost_usd"] + r["persona_cost_usd"]
        total += cost
        rows.append(f"| {step} | {r['status']} | {r.get('user_messages', '')} | {r.get('questions', '')} "
                    f"| {len(r['permission_prompts'])} | {cost:.2f} |")
        details += ["", f"## {step}", ""]
        details += [f"- {'PASS' if c['ok'] else 'FAIL'} {c['name']}" + (f": {c['detail']}" if c["detail"] else "")
                    for c in r["checks"]]
        if r["permission_prompts"]:
            details.append(f"- Permission prompts: {', '.join(r['permission_prompts'])}")
        if r["unscripted_questions"]:
            details.append(f"- Questions answered by the simulated user: {', '.join(r['unscripted_questions'])}")
        details += [f"- Hook message to the user: {s}" for s in r["hook_messages_to_user"]]
        details += [f"- Note: {n}" for n in r["notes"]]
        details.append(f"- Transcript: `steps/{step}/transcript.md`")
    lines += [
        f"- Cost ({COST_LABEL}): {total:.2f} USD. With a subscription login, that is not what you pay.",
        "", f"| Step | Result | User messages | Questions answered | Permission prompts "
            f"| Cost USD ({COST_LABEL}) |",
        "|---|---|---|---|---|---|", *rows, *details, "",
    ]
    (run.root / "report.md").write_text("\n".join(lines))
    print(f"Report: {run.root / 'report.md'}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("command", choices=["all", "report", *STEPS])
    ap.add_argument("--root", type=Path, help="run dir; 'all' creates a new one when omitted")
    ap.add_argument("--source", choices=["local", "github"], default="local",
                    help="marketplace for the install: this checkout (default) or GitHub")
    ap.add_argument("--model", default="sonnet", help="model of the coach sessions")
    ap.add_argument("--persona-model", default="haiku", help="model of the simulated user")
    args = ap.parse_args()

    if args.command == "all":
        root = args.root or Path(tempfile.mkdtemp(prefix="zato-e2e-"))
    elif args.root and (args.root / "run.json").exists():
        root = args.root
    else:
        ap.error(f"{args.command} needs --root of an existing run")
    root = root.resolve()
    # Claude Code reads the instruction files of parent folders, and onboarding
    # skips `git init` inside a repo: both would change what a new user sees.
    for d in (root, *root.parents):
        found = [f for f in GUARD_FILES if (d / f).exists()]
        if found:
            ap.error(f"--root must be outside git repos and folders with {', '.join(GUARD_FILES)}: "
                     f"{d} has {', '.join(found)}")
    root.mkdir(parents=True, exist_ok=True)
    run = Run(root, args.model, args.persona_model)
    run.meta.setdefault("source", args.source)
    run.save_meta()
    print(f"Run dir: {run.root}\nAuth: {run.auth}", flush=True)

    # The Agent SDK passes its own environment to Claude Code. Replace it with
    # the scrubbed one.
    os.environ.clear()
    os.environ.update(run.chat_env)

    if args.command == "report":
        write_report(run)
        return 0
    steps = STEPS if args.command == "all" else [args.command]
    failed = False
    for step in steps:
        if run_step(run, step) == "FAIL":
            failed = True
            break
    write_report(run)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
