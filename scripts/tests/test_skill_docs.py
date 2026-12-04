# Static checks for the plugin skill docs.
#
# The workspace-management skill is a slim SKILL.md core plus one
# references/ file per file category; hooks, the other skills, agents and the
# CLI point at those files by path. These tests keep the pointers honest: every
# relative markdown link in a plugin skill resolves, no reference file is
# orphaned, every references/<name>.md mention resolves, the allowed-key
# table in the core matches the CLI's key sets, and the CLI's --help stays a
# sufficient command reference.
#
# Run with the rest of the suite:
#
#     uv run --with pytest --with pyyaml pytest scripts/tests/ -q

import re
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import coach_cli  # noqa: E402

TESTS_DIR = Path(__file__).resolve().parent
PLUGIN_ROOT = TESTS_DIR.parent.parent
SKILLS_DIR = PLUGIN_ROOT / "skills"
WM_DIR = SKILLS_DIR / "workspace-management"

MD_LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")

# agent-instructions.md is hook-injected into every session and read by
# the agent like a skill doc, so it follows the same conventions.
AGENT_DOCS = sorted(SKILLS_DIR.glob("**/*.md")) + [PLUGIN_ROOT / "agent-instructions.md"]
SKILL_CORES = sorted(SKILLS_DIR.glob("*/SKILL.md")) + sorted(
    (PLUGIN_ROOT / "templates" / "skill-library").glob("*/SKILL.md"))


def relative_links(md_path):
    for target in MD_LINK.findall(md_path.read_text()):
        if target.startswith(("http://", "https://", "mailto:", "#", "/")):
            continue
        yield target.split("#")[0]


@pytest.mark.parametrize("doc", AGENT_DOCS, ids=lambda p: str(p.relative_to(PLUGIN_ROOT)))
def test_no_markdown_links_to_local_files(doc):
    # Skill docs are read by the agent, which wants a plain backtick-quoted
    # path, not a hyperlink — local cross-references never use link syntax.
    offenders = list(relative_links(doc))
    assert not offenders, (
        f"{doc.relative_to(PLUGIN_ROOT)} uses markdown link syntax for local "
        f"files {offenders!r}; write the plain path in backticks instead"
    )


@pytest.mark.parametrize("core", SKILL_CORES, ids=lambda p: str(p.parent.relative_to(PLUGIN_ROOT)))
def test_skill_description_states_a_trigger_not_always_active(core):
    # Only the frontmatter of a skill is guaranteed in context; the body
    # loads on invocation. What must hold in every session is injected by
    # the session-start hook (agent-instructions.md), never claimed by a
    # skill description.
    head = core.read_text().split("---", 2)[1]
    assert "always active" not in head.lower(), (
        f"{core.relative_to(PLUGIN_ROOT)}: a skill cannot be always active; "
        "state when to load it, or move the rule to agent-instructions.md"
    )


FRONTMATTER_DOCS = SKILL_CORES + sorted((PLUGIN_ROOT / "agents").glob("*.md"))


@pytest.mark.parametrize("doc", FRONTMATTER_DOCS, ids=lambda p: str(p.relative_to(PLUGIN_ROOT)))
def test_frontmatter_is_valid_yaml(doc):
    # Claude Code parses the frontmatter as YAML; an unquoted description
    # with ": " inside is a silent way to lose the whole block.
    head = doc.read_text().split("---", 2)[1]
    data = yaml.safe_load(head)
    assert isinstance(data, dict) and data.get("description"), (
        f"{doc.relative_to(PLUGIN_ROOT)}: frontmatter must parse to a mapping "
        "with a description")


@pytest.mark.parametrize("core", sorted(SKILLS_DIR.glob("*/SKILL.md")), ids=lambda p: p.parent.name)
def test_skill_name_matches_directory(core):
    # Every plugin skill is the slash command /coach:{directory}; the
    # frontmatter name must agree so the pointers in the docs resolve.
    head = yaml.safe_load(core.read_text().split("---", 2)[1])
    assert head.get("name") == core.parent.name, (
        f"{core.relative_to(PLUGIN_ROOT)}: frontmatter name must be "
        f"{core.parent.name!r}")


COMMAND_MENTION = re.compile(r"/coach:([a-z][a-z-]*)")


def test_every_named_command_is_a_skill():
    skills = {core.parent.name for core in SKILLS_DIR.glob("*/SKILL.md")}
    named = set()
    for path in _plugin_text_files():
        rel = path.relative_to(PLUGIN_ROOT)
        if rel.parts[0] == "migrations":
            # A migration's transition text names retired commands. A step
            # that runs against the current plugin names a current one.
            continue
        named.update(COMMAND_MENTION.findall(path.read_text(errors="replace")))
    assert named
    assert named <= skills, f"commands without a skill: {sorted(named - skills)}"


def test_no_commands_directory():
    # Commands live in skills/<name>/SKILL.md; a commands/ directory would
    # give one workflow two homes.
    assert not (PLUGIN_ROOT / "commands").exists()


def test_workspace_management_ships_references():
    refs = sorted((WM_DIR / "references").glob("*.md"))
    assert refs, "workspace-management has no references/ files"


def test_no_orphaned_references():
    core = (WM_DIR / "SKILL.md").read_text()
    for ref in (WM_DIR / "references").glob("*.md"):
        rel = str(ref.relative_to(WM_DIR))
        assert rel in core, f"{rel} is not mentioned in the SKILL.md core"


def test_cli_help_is_a_sufficient_reference():
    # The digest-is-already-read guidance and the hook-internal marking are
    # what let the skill defer to --help instead of carrying a command table.
    epilog = coach_cli.build_parser().epilog
    assert "already-read" in epilog
    assert "`digest` and `check-context-size` are hook-internal" in epilog


# --- the allowed-key table mirrors the CLI ---------------------------------

TABLE_ROW = re.compile(r"^\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*$")
KEY_CELL = re.compile(r"`([a-z_]+)`")


# Docs that carry the allowed-key table and the status enums: the SKILL.md
# core (the agent's copy) and the developer overview.
KEY_TABLE_DOCS = [WM_DIR / "SKILL.md", PLUGIN_ROOT / "docs" / "architecture.md"]


def _key_table(path):
    """The `| Surface | Required | Optional |` table in `path` as
    {surface: (required_tuple, optional_tuple)}. `none` is an empty cell."""
    rows = {}
    in_table = False
    for line in path.read_text().splitlines():
        m = TABLE_ROW.match(line)
        if not m:
            in_table = False
            continue
        surface, required, optional = m.groups()
        if surface == "Surface":
            in_table = True
            continue
        if not in_table or set(surface) <= set("-"):
            continue
        rows[surface] = (tuple(KEY_CELL.findall(required)),
                         tuple(KEY_CELL.findall(optional)))
    return rows


# key-table surface label -> (required tuple, allowed set) as the CLI enforces them
EXPECTED_KEYS = {label: coach_cli.FORM_SCHEMAS[form] for label, form in {
    "session primary doc": "session",
    "dossier frontpage": "dossier",
    "study, dashboard or tool primary doc": "artifact",
    "content file": "content",
    "record sidecar": "record",
    "pin": "pin",
}.items()}

def _DOC_IDS(path):
    return path.relative_to(PLUGIN_ROOT).as_posix()


@pytest.mark.parametrize("doc", KEY_TABLE_DOCS, ids=_DOC_IDS)
def test_key_table_has_one_row_per_surface(doc):
    assert set(_key_table(doc)) == set(EXPECTED_KEYS)


@pytest.mark.parametrize("doc", KEY_TABLE_DOCS, ids=_DOC_IDS)
@pytest.mark.parametrize("surface", sorted(EXPECTED_KEYS))
def test_key_table_matches_cli(surface, doc):
    required, optional = _key_table(doc)[surface]
    exp_required, exp_allowed = EXPECTED_KEYS[surface]
    assert required == tuple(exp_required), f"{surface}: required column"
    assert set(required) | set(optional) == set(exp_allowed), f"{surface}: allowed set"
    assert not set(required) & set(optional), f"{surface}: key in both columns"


def test_record_template_carries_the_record_keys():
    head = (PLUGIN_ROOT / "templates" / "record-template.md").read_text()
    keys = yaml.safe_load(head.split("---", 2)[1])
    assert set(keys) == set(coach_cli.FORM_SCHEMAS["record"][1])


# --- the enums and budgets in the core mirror the CLI ----------------------

STATUS_LIST = re.compile(r"`([a-z]+(?: \| [a-z]+)+)` on (docs|pins)")


@pytest.mark.parametrize("doc", KEY_TABLE_DOCS, ids=_DOC_IDS)
def test_core_status_enums_match_cli(doc):
    text = " ".join(doc.read_text().split())
    found = {surface: tuple(v.split(" | ")) for v, surface in STATUS_LIST.findall(text)}
    assert found == {"docs": tuple(coach_cli.DOC_STATUSES),
                     "pins": tuple(coach_cli.PIN_STATUSES)}


@pytest.mark.parametrize("phrase", [
    f"`summary` at most {coach_cli.SUMMARY_MAX_CHARS} chars",
    f"pin `title` at most {coach_cli.PIN_TITLE_MAX_CHARS}",
    f"nudged past {coach_cli.PIN_BODY_NUDGE_CHARS} chars and strongly past "
    f"{coach_cli.PIN_BODY_STRONG_CHARS}",
])
def test_core_budgets_match_cli(phrase):
    assert phrase in (WM_DIR / "SKILL.md").read_text(), phrase


@pytest.mark.parametrize("ref, phrase", [
    ("context.md", f"{coach_cli.CONTEXT_SIZE_TARGET_BYTES // 1024} KB"),
    ("pins.md", f"{coach_cli.DIGEST_SIZE_TARGET_BYTES // 1024} KB"),
])
def test_reference_budgets_match_cli(ref, phrase):
    assert phrase in (WM_DIR / "references" / ref).read_text(), phrase


def _kb(n):
    return f"{n / 1024:g} KB"


@pytest.mark.parametrize("phrase", [
    f"| `CONTEXT_SIZE_TARGET_BYTES` | {_kb(coach_cli.CONTEXT_SIZE_TARGET_BYTES)} |",
    f"| `CONTEXT_SIZE_WARN_MULT` | {coach_cli.CONTEXT_SIZE_WARN_MULT:g} | above "
    f"{_kb(coach_cli.CONTEXT_SIZE_TARGET_BYTES * coach_cli.CONTEXT_SIZE_WARN_MULT)}",
    f"| `CONTEXT_SIZE_BLOCK_MULT` | {coach_cli.CONTEXT_SIZE_BLOCK_MULT:g} | above "
    f"{_kb(coach_cli.CONTEXT_SIZE_TARGET_BYTES * coach_cli.CONTEXT_SIZE_BLOCK_MULT)}",
    f"| `DEFAULT_RECENT_N` | {coach_cli.DEFAULT_RECENT_N} |",
    f"| `ACTIVE_PINS_WARN_COUNT` | {coach_cli.ACTIVE_PINS_WARN_COUNT} |",
    f"| `DIGEST_SIZE_TARGET_BYTES` | {_kb(coach_cli.DIGEST_SIZE_TARGET_BYTES)} |",
    f"| `DIGEST_SIZE_WARN_MULT` | {coach_cli.DIGEST_SIZE_WARN_MULT:g} | above "
    f"{_kb(coach_cli.DIGEST_SIZE_TARGET_BYTES * coach_cli.DIGEST_SIZE_WARN_MULT)}",
    f"| `DIGEST_SIZE_BLOCK_MULT` | {coach_cli.DIGEST_SIZE_BLOCK_MULT:g} | above "
    f"{_kb(coach_cli.DIGEST_SIZE_TARGET_BYTES * coach_cli.DIGEST_SIZE_BLOCK_MULT)}",
    f"| `SUMMARY_MAX_CHARS` | {coach_cli.SUMMARY_MAX_CHARS} |",
    f"| `PIN_TITLE_MAX_CHARS` | {coach_cli.PIN_TITLE_MAX_CHARS} |",
    f"| `PIN_BODY_NUDGE_CHARS` | {coach_cli.PIN_BODY_NUDGE_CHARS} |",
    f"| `PIN_BODY_STRONG_CHARS` | {coach_cli.PIN_BODY_STRONG_CHARS} |",
])
def test_architecture_doc_budgets_match_cli(phrase):
    # docs/architecture.md states each CLI default once, in a constants
    # table; keep the table rows in step with the constants.
    text = (PLUGIN_ROOT / "docs" / "architecture.md").read_text()
    assert phrase in text, phrase


@pytest.mark.parametrize("phrase", [
    f"context/*.md in full (target {_kb(coach_cli.CONTEXT_SIZE_TARGET_BYTES)})",
    f"digest (target {_kb(coach_cli.DIGEST_SIZE_TARGET_BYTES)}):",
    f"last {coach_cli.DEFAULT_RECENT_N} session summaries",
])
def test_session_lifecycle_diagram_matches_cli(phrase):
    # The diagram repeats three CLI defaults; a constant change must fail here.
    svg = PLUGIN_ROOT / "assets" / "diagrams" / "session-lifecycle-light.svg"
    assert phrase in svg.read_text(), phrase


# --- the command table in the developer overview mirrors the CLI -----------

def test_architecture_command_table_matches_cli():
    # docs/architecture.md has one table row per command. A command that is
    # only in the parser or only in the table must fail here.
    text = (PLUGIN_ROOT / "docs" / "architecture.md").read_text()
    section = text.split("\n## The query CLI\n")[1].split("\n## ")[0]
    rows = re.findall(r"^\| `([a-z-]+)", section, re.M)
    (subcommands,) = [action for action in coach_cli.build_parser()._actions
                      if action.dest == "command"]
    assert sorted(rows) == sorted(subcommands.choices)


# --- every reference pointer resolves --------------------------------------

REFERENCE_MENTION = re.compile(r"references/([A-Za-z0-9_-]+\.md)")
# A bare sibling name inside a reference (`pins.md`) cannot be told apart
# from a workspace filename in an example (`gym.md`), so bare names are
# checked only against the names of deleted references.
RETIRED_REFERENCES = ("workspace-anatomy.md", "frontmatter-spec.md")


def _plugin_text_files():
    for suffix in ("*.md", "*.sh", "*.py", "*.json"):
        for path in PLUGIN_ROOT.rglob(suffix):
            rel = path.relative_to(PLUGIN_ROOT)
            if rel.parts[0] == ".git":
                continue
            if rel.parts[:2] == ("scripts", "tests") and (
                    len(rel.parts) > 2 and rel.parts[2].startswith("fixture")):
                continue
            if path == Path(__file__).resolve():
                continue
            yield path


def test_reference_pointers_resolve():
    existing = {p.name for p in (WM_DIR / "references").glob("*.md")}
    dead, seen = [], 0
    for path in _plugin_text_files():
        rel = path.relative_to(PLUGIN_ROOT)
        text = path.read_text(errors="replace")
        for name in REFERENCE_MENTION.findall(text):
            seen += 1
            # A skill may also point into its own references/ folder.
            if name not in existing and not (path.parent / "references" / name).is_file():
                dead.append(f"{rel}: references/{name}")
        if rel.parts[0] == "migrations":
            continue  # historical text may name a retired file
        for name in RETIRED_REFERENCES:
            if name in text:
                dead.append(f"{rel}: {name}")
    assert seen > 20, "the pointer scan found almost nothing; the regex is stale"
    assert not dead, "dead reference pointers:\n" + "\n".join(dead)


def test_other_skills_name_references_by_full_path():
    # Skill and agent bodies get ${CLAUDE_PLUGIN_ROOT} substituted on load; a
    # bare `references/x.md` resolves against the loaded skill's own folder.
    full = "${CLAUDE_PLUGIN_ROOT}/skills/workspace-management/references/"
    bare = []
    for core in [*SKILLS_DIR.glob("*/SKILL.md"), *(PLUGIN_ROOT / "agents").glob("*.md")]:
        if core.parent == WM_DIR:
            continue
        text = core.read_text()
        for m in REFERENCE_MENTION.finditer(text):
            if not text[:m.start()].endswith(full.removesuffix("references/")):
                bare.append(f"{core.relative_to(PLUGIN_ROOT)}: {m.group(0)}")
    assert not bare, bare
