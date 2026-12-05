# Tests for scripts/coach_cli.py.
#
# Run the whole suite with one command (from the plugin root):
#
#     uv run --with pytest --with pyyaml pytest scripts/tests/ -q
#
# CLI-level tests invoke coach_cli.py as a subprocess using the current
# interpreter (which has pyyaml available via the command above) for
# end-to-end fidelity without re-resolving a uv environment per test.
# Unit-level tests import the module directly.

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
SCRIPT = TESTS_DIR.parent / "coach_cli.py"
CLEAN = TESTS_DIR / "fixture-clean"
VIOLATIONS = TESTS_DIR / "fixture-violations"

sys.path.insert(0, str(TESTS_DIR.parent))
import coach_cli  # noqa: E402

# The fixed dossier frontpage body (with the trailing newline a file carries)
# — synthetic dossiers must ship it verbatim to stay validate-clean.
FRONTPAGE = coach_cli.FRONTPAGE_BODY + "\n"


def run_cli(workspace, *args, stdin=None):
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--workspace", str(workspace), *args],
        capture_output=True,
        text=True,
        input=stdin,
    )


# --- read_doc_meta normalization --------------------------------------------

def test_read_doc_meta_normalizes_both_forms():
    session = coach_cli.read_doc_meta(
        CLEAN, CLEAN / "coaching-sessions" / "2026" / "260610-review-swim"
    )
    artifact = coach_cli.read_doc_meta(
        CLEAN, CLEAN / "dossiers" / "active" / "260330-race-starnberger-see"
    )
    # identical key set — downstream never branches on the form
    assert set(session.keys()) == set(artifact.keys())

    assert session["form"] == "session"
    assert session["category"] == "coaching-sessions"
    assert session["path"] == "coaching-sessions/2026/260610-review-swim/"
    assert session["date"].isoformat() == "2026-06-10"
    assert session["type"] == "review"
    assert session["status"] == "concluded"
    assert "swim data fixed" in session["summary"]
    assert session["supersedes"] == "[[260605-review-week1]]"
    assert session["errors"] == []

    assert artifact["form"] == "dossier"
    assert artifact["category"] == "dossiers"
    assert artifact["path"] == "dossiers/active/260330-race-starnberger-see/"
    assert artifact["date"] is None  # the fixture frontpage carries no date:
    assert artifact["period"] == "260330"  # period: is its temporal anchor
    assert artifact["type"] == "race"
    assert artifact["status"] == "active"
    assert "contents" not in artifact["fields"]  # field removed from the dialect
    assert {"period", "type", "status", "summary"} <= artifact["fields"].keys()
    assert artifact["last_updated"].isoformat() == "2026-06-10"
    assert artifact["errors"] == []


def test_read_doc_meta_captures_fields_for_closed_schema_check():
    meta = coach_cli.read_doc_meta(
        VIOLATIONS, VIOLATIONS / "dossiers" / "active" / "260525-reference-deprecated-contents"
    )
    # fields carries the on-disk keys so validate can reject non-schema
    # keys; the read itself is not an error.
    assert "contents" in meta["fields"]
    assert "priority" in meta["fields"]
    assert meta["errors"] == []


# --- read_content_files ------------------------------------------------------

def test_read_content_files_parses_frontmatter():
    entries = coach_cli.read_content_files(
        CLEAN / "dossiers" / "active" / "260330-race-starnberger-see"
    )
    # dossier content lives in docs/ — entries name the doc-relative path
    by_file = {e["file"]: e for e in entries}
    assert set(by_file) == {"docs/strategy-260330.md", "docs/strategy-v1-260330.md"}

    current = by_file["docs/strategy-260330.md"]
    assert current["summary"] == "pacing plan, feed-zone logistics, plan B for chop"
    assert current["tags"] == ["swim", "race-prep"]
    assert current["status"] is None
    assert current["related"] == ["[[medical-blutbilder]]"]  # doc-level link
    assert current["errors"] == []

    old = by_file["docs/strategy-v1-260330.md"]
    assert old["status"] == "superseded"
    assert old["date"].isoformat() == "2026-03-30"
    assert old["summary"].startswith("first-draft strategy")
    assert old["related"] == []
    assert old["errors"] == []


def test_read_content_files_reads_docs_only(tmp_path):
    # docs/ is the one content home; a root .md is not a content file
    # (validate flags it as a stray).
    doc = tmp_path / "dossiers" / "active" / "x"
    (doc / "docs").mkdir(parents=True)
    (doc / "x.md").write_text("---\ntype: t\nstatus: active\nsummary: s.\n---\n")
    (doc / "docs" / "new.md").write_text(
        '---\nsummary: s.\nup: "[[x]]"\n---\nbody\n')
    (doc / "stray.md").write_text(
        '---\nsummary: s.\nup: "[[x]]"\n---\nbody\n')
    files = [e["file"] for e in coach_cli.read_content_files(doc)]
    assert files == ["docs/new.md"]


def test_read_content_files_no_frontmatter_is_error_not_crash(tmp_path):
    doc = tmp_path / "dossiers" / "active" / "260601-reference-x"
    (doc / "docs").mkdir(parents=True)
    (doc / "docs" / "bare.md").write_text("# No frontmatter here\n")
    (doc / "docs" / "broken.md").write_text("---\nstatus: [unclosed\n---\nbody\n")
    entries = coach_cli.read_content_files(doc)
    by_file = {e["file"]: e for e in entries}
    assert any("no leading frontmatter block" in e
               for e in by_file["docs/bare.md"]["errors"])
    assert any("unparseable YAML" in e for e in by_file["docs/broken.md"]["errors"])


def test_read_doc_meta_empty_folder(tmp_path):
    doc = tmp_path / "coaching-sessions" / "2026" / "260101-review-empty"
    doc.mkdir(parents=True)
    meta = coach_cli.read_doc_meta(tmp_path, doc)
    assert meta["form"] == "session"  # the form follows the category
    assert any("no primary doc" in e for e in meta["errors"])


# --- recent-sessions ---------------------------------------------------------

def test_recent_sessions_ordering_and_bound():
    out = run_cli(CLEAN, "recent-sessions", "--n", "2").stdout
    assert "## Recent coaching sessions (last 2)" in out
    i_newest = out.index("260610-review-swim")
    i_older = out.index("260605-review-week1")
    assert i_newest < i_older
    assert "260415-planning-spring" not in out  # beyond N
    assert "251110-review-base-block" not in out
    assert "main volume executed clean" in out  # summary printed


def test_recent_sessions_full_corpus_order():
    out = run_cli(CLEAN, "recent-sessions").stdout
    order = [
        "260610-review-swim",
        "260605-review-week1",
        "260415-planning-spring",
        "251110-review-base-block",
    ]
    positions = [out.index(name) for name in order]
    assert positions == sorted(positions)


# --- pins --------------------------------------------------------------------

def test_read_pin_parses_the_closed_dialect_and_body():
    pin = coach_cli.read_pin(CLEAN / "pins" / "open-questions" / "2026" /
                             "260610-kick-set-rpe.md")
    assert pin["path"] == "pins/open-questions/2026/260610-kick-set-rpe.md"
    assert pin["category"] == "open-questions"
    assert pin["category_key"] == "open-questions"
    assert pin["stem"] == "260610-kick-set-rpe"
    assert pin["title"].startswith("Is the kick-set RPE")
    assert pin["date"].isoformat() == "2026-06-10"
    assert pin["status"] == "active"
    assert pin["up"] == "[[260610-review-swim]]"
    assert pin["body"] == "Confirm on the next kick-focused session."
    assert pin["errors"] == []


def test_read_pin_broken_yaml_is_error_not_crash(tmp_path):
    f = tmp_path / "pins" / "directives" / "2026" / "260601-broken.md"
    f.parent.mkdir(parents=True)
    f.write_text("---\nstatus: [unclosed\n---\nbody\n")
    pin = coach_cli.read_pin(f)
    assert any("unparseable YAML" in e for e in pin["errors"])


def test_load_pins_spans_categories_and_years():
    pins, issues = coach_cli.load_pins(CLEAN)
    assert issues == []
    cats = {p["category"] for p in pins}
    assert cats == set(coach_cli.PIN_CATEGORIES)
    years = {p["path"].split("/")[2] for p in pins}
    assert years == {"2025", "2026"}


def test_pins_active_default_with_bodies():
    out = run_cli(CLEAN, "pins").stdout
    assert "status: active" in out
    # grouped by category
    assert "### Open questions" in out
    assert "### Directives" in out
    assert "### Learnings" in out
    # active pins present, WITH bodies (the digest's pinboard is titles-only)
    assert "Two open-water sessions per week until race" in out
    assert "Wetsuit familiarity is the limiter." in out
    assert "Fins blocks get captured as freestyle" in out
    # provenance rendered
    assert "up: [[260610-review-swim]]" in out
    # every non-active status excluded from the default view
    assert "Recheck ferritin" not in out             # parked
    assert "Pool-only swim constraint" not in out    # superseded
    assert "Cap weekly run volume" not in out        # promoted
    assert "low-HR long-run tolerance" not in out    # resolved
    assert "Early-season heat exposure" not in out   # retired


def test_pins_status_and_category_filters():
    parked = run_cli(CLEAN, "pins", "--status", "parked").stdout
    assert "Recheck ferritin after the iron block" in parked
    assert "Altitude-camp load cap" in parked
    assert "Two open-water sessions per week" not in parked
    all_oq = run_cli(CLEAN, "pins", "--category", "open-questions",
                     "--status", "all").stdout
    assert "(4)" in all_oq.splitlines()[0]  # 2 active + 1 parked + 1 resolved
    assert "Will June pool availability" in all_oq
    assert "Does low-HR long-run tolerance hold" in all_oq  # resolved rides in 'all'
    assert "HR demoted to secondary" not in all_oq          # other category


def test_pins_newest_first_within_category():
    out = run_cli(CLEAN, "pins", "--category", "open-questions").stdout
    i_kick = out.index("Is the kick-set RPE genuinely lower")
    i_pool = out.index("Will June pool availability")
    assert i_kick < i_pool  # 2026-06-10 before 2026-04-15


@pytest.mark.parametrize("date_line,shown", [
    ("", "undated"),
    ("date: 2026-06-11T10:00:00\n", "2026-06-11 10:00:00"),
])
def test_pins_and_show_on_pin_without_valid_date(tmp_path, date_line, shown):
    rel = "pins/open-questions/2026/260611-odd-date.md"
    pin = tmp_path / rel
    pin.parent.mkdir(parents=True)
    pin.write_text(
        f"---\ntitle: \"Odd date\"\n{date_line}category: open-questions\n"
        "status: active\n---\nBody.\n", encoding="utf-8")
    result = run_cli(tmp_path, "pins")
    assert result.returncode == 0, result.stderr
    assert f"{rel} · {shown}" in result.stdout
    result = run_cli(tmp_path, "show", rel)
    assert result.returncode == 0, result.stderr
    assert f"date: {shown}" in result.stdout


def test_pin_statuses_one_flat_enum():
    # One flat status enum, globally valid across every category — no
    # per-category subsets (semantics are guidance, not checks).
    assert coach_cli.PIN_STATUSES == (
        "active", "parked", "promoted", "superseded", "resolved", "retired")
    # parked pins validate clean (fixture carries two) — dormant, not dead
    assert run_cli(CLEAN, "validate").stdout.strip() == coach_cli.VALIDATE_CLEAN


# --- create-pin ----------------------------------------------------------------

def test_create_pin_scaffolds_and_validates_clean(tmp_path):
    doc = tmp_path / "coaching-sessions" / "2026" / "260601-review-week"
    doc.mkdir(parents=True)
    (doc / f"{doc.name}.md").write_text(
        "---\ndate: 2026-06-01\ntype: review\nstatus: concluded\n"
        "summary: s.\n---\nB\n")
    r = run_cli(tmp_path, "create-pin", "open-questions", "foot-niggle",
                "--title", "Does the foot niggle recur on long runs?",
                "--up", "[[260601-review-week]]",
                "--body", "Watch the next two long runs.",
                "--on", "2026-06-01",
                "--tag", "run", "--tag", "medical")
    assert r.returncode == 0, r.stderr
    f = tmp_path / "pins" / "open-questions" / "2026" / "260601-foot-niggle.md"
    assert f.is_file()
    pin = coach_cli.read_pin(f)
    assert pin["title"] == "Does the foot niggle recur on long runs?"
    assert pin["category_key"] == "open-questions"
    assert pin["status"] == "active"
    assert pin["up"] == "[[260601-review-week]]"
    assert pin["body"] == "Watch the next two long runs."
    assert pin["tags"] == ["run", "medical"]
    assert coach_cli.pin_violations(tmp_path, pin) == []
    assert "validate: clean" in run_cli(tmp_path, "validate").stdout


def test_create_pin_writes_non_ascii_as_is(tmp_path):
    doc = tmp_path / "coaching-sessions" / "2026" / "260601-review-week"
    doc.mkdir(parents=True)
    (doc / f"{doc.name}.md").write_text(
        "---\ndate: 2026-06-01\ntype: review\nstatus: concluded\n"
        "summary: s.\n---\nB\n")
    title = "Rückenschmerz nach Läufen über 20 km: Ödem?"
    r = run_cli(tmp_path, "create-pin", "open-questions", "ruecken",
                "--title", title, "--up", "[[260601-review-week]]",
                "--on", "2026-06-01", "--tag", "rücken")
    assert r.returncode == 0, r.stderr
    f = tmp_path / "pins" / "open-questions" / "2026" / "260601-ruecken.md"
    text = f.read_text(encoding="utf-8")
    assert f'title: "{title}"' in text
    assert "\\u" not in text
    pin = coach_cli.read_pin(f)
    assert pin["title"] == title
    assert pin["tags"] == ["rücken"]


def test_create_pin_accepts_yaml_quoted_wikilink(tmp_path):
    doc = tmp_path / "coaching-sessions" / "2026" / "260601-review-week"
    doc.mkdir(parents=True)
    (doc / f"{doc.name}.md").write_text(
        "---\ndate: 2026-06-01\ntype: review\nstatus: concluded\n"
        "summary: s.\n---\nB\n")
    r = run_cli(tmp_path, "create-pin", "directives", "quoted-up",
                "--title", "T", "--up", '"[[260601-review-week]]"')
    assert r.returncode == 0, r.stderr


def test_create_pin_guards(tmp_path):
    doc = tmp_path / "coaching-sessions" / "2026" / "260601-review-week"
    doc.mkdir(parents=True)
    (doc / f"{doc.name}.md").write_text(
        "---\ndate: 2026-06-01\ntype: review\nstatus: concluded\n"
        "summary: s.\n---\nB\n")
    ok = ["--title", "T", "--up", "[[260601-review-week]]"]
    # bad slug grammar
    r = run_cli(tmp_path, "create-pin", "directives", "Bad_Slug", *ok)
    assert r.returncode == 1 and "kebab-case" in r.stderr
    # slug already carrying a date prefix
    r = run_cli(tmp_path, "create-pin", "directives", "260601-x", *ok)
    assert r.returncode == 1 and "date prefix" in r.stderr
    # oversized title
    r = run_cli(tmp_path, "create-pin", "directives", "x",
                "--title", "t" * 101, "--up", "[[260601-review-week]]")
    assert r.returncode == 1 and "title exceeds budget" in r.stderr
    # empty title
    r = run_cli(tmp_path, "create-pin", "directives", "x",
                "--title", " ", "--up", "[[260601-review-week]]")
    assert r.returncode == 1 and "missing required field 'title'" in r.stderr
    # oversized body — a pin is born inside the soft tier
    r = run_cli(tmp_path, "create-pin", "directives", "x", *ok,
                "--body", "b" * 601)
    assert r.returncode == 1 and "body is getting long (601 > 600" in r.stderr
    # dangling up
    r = run_cli(tmp_path, "create-pin", "directives", "x",
                "--title", "T", "--up", "[[nowhere]]")
    assert r.returncode == 1 and "does not resolve" in r.stderr
    # empty up
    r = run_cli(tmp_path, "create-pin", "directives", "x",
                "--title", "T", "--up", "")
    assert r.returncode == 1 and "missing required field 'up'" in r.stderr
    # related: not a wikilink, dangling, or the pin itself
    r = run_cli(tmp_path, "create-pin", "directives", "x", *ok,
                "--related", "plain text")
    assert r.returncode == 1 and "related entry is not a wikilink" in r.stderr
    r = run_cli(tmp_path, "create-pin", "directives", "x", *ok,
                "--related", "[[nowhere]]")
    assert (r.returncode == 1
            and "related wikilink does not resolve: [[nowhere]]" in r.stderr)
    r = run_cli(tmp_path, "create-pin", "directives", "x", *ok,
                "--on", "2026-06-01", "--related", "[[260601-x]]")
    assert (r.returncode == 1
            and "related wikilink points at itself ([[260601-x]])" in r.stderr)
    # invalid --on
    r = run_cli(tmp_path, "create-pin", "directives", "x", *ok,
                "--on", "2026-13-99")
    assert r.returncode == 1 and r.stderr == (
        "create-pin: invalid --on date '2026-13-99' (expected ISO YYYY-MM-DD)\n")
    # unknown category is rejected by argparse itself
    r = run_cli(tmp_path, "create-pin", "notes", "x", *ok)
    assert r.returncode == 2
    # a refused pin leaves no file on disk
    assert not (tmp_path / "pins").exists()


def test_create_pin_up_must_be_a_doc_not_a_pin(tmp_path):
    doc = tmp_path / "coaching-sessions" / "2026" / "260601-review-week"
    doc.mkdir(parents=True)
    (doc / f"{doc.name}.md").write_text(
        "---\ndate: 2026-06-01\ntype: review\nstatus: concluded\n"
        "summary: s.\n---\nB\n")
    assert run_cli(tmp_path, "create-pin", "open-questions", "first",
                   "--title", "T", "--up", "[[260601-review-week]]",
                   "--on", "2026-06-01").returncode == 0
    r = run_cli(tmp_path, "create-pin", "learnings", "second",
                "--title", "T", "--up", "[[260601-first]]")
    assert r.returncode == 1 and "points at another pin" in r.stderr
    # but related: may target a pin; the YAML-quoted form is written as one
    # quoted wikilink
    r = run_cli(tmp_path, "create-pin", "learnings", "second",
                "--title", "T", "--up", "[[260601-review-week]]",
                "--on", "2026-06-02", "--related", '"[[260601-first]]"')
    assert r.returncode == 0, r.stderr
    written = (tmp_path / "pins" / "learnings" / "2026" /
               "260602-second.md").read_text(encoding="utf-8")
    assert '\n  - "[[260601-first]]"\n' in written


def test_create_pin_guards_the_shared_slug_namespace(tmp_path):
    doc = tmp_path / "coaching-sessions" / "2026" / "260601-review-week"
    doc.mkdir(parents=True)
    (doc / f"{doc.name}.md").write_text(
        "---\ndate: 2026-06-01\ntype: review\nstatus: concluded\n"
        "summary: s.\n---\nB\n")
    ok = ["--title", "T", "--up", "[[260601-review-week]]", "--on", "2026-06-01"]
    assert run_cli(tmp_path, "create-pin", "directives", "dup", *ok).returncode == 0
    # same stem again — even in ANOTHER category — is a collision
    r = run_cli(tmp_path, "create-pin", "learnings", "dup", *ok)
    assert r.returncode == 1 and "already taken" in r.stderr
    # a doc folder's slug is equally off-limits
    r = run_cli(tmp_path, "create-pin", "directives", "review-week", *ok)
    assert r.returncode == 1 and "already taken" in r.stderr


def test_classify_doc_file_session_and_dossier_content(tmp_path):
    c = lambda p: coach_cli._classify_doc_file(tmp_path, p)[0]  # noqa: E731
    # the doc row is the folder-named primary doc — name-match, not a literal
    assert c("coaching-sessions/2026/x/x.md") == "session"
    # docs/ is the content home; a non-primary root .md is not a doc file
    assert c("coaching-sessions/2026/x/docs/detail.md") == "content"
    assert c("coaching-sessions/2026/x/detail.md") is None
    # lifecycle layout: active/ is flat, archive/ adds a {YEAR} level
    assert c("dossiers/active/x/x.md") == "dossier"
    assert c("dossiers/active/x/notes.md") is None
    assert c("dossiers/active/x/manifest.yml") is None
    assert c("dossiers/archive/2026/x/x.md") == "dossier"
    assert c("dossiers/archive/x/x.md") is None  # missing the {YEAR} level
    assert c("dossiers/2026/x/x.md") is None     # not a lifecycle dir
    assert c("dossiers/active/x/docs/notes.md") == "content"
    assert c("dossiers/archive/2026/x/docs/notes.md") == "content"
    assert c("dossiers/active/x/docs/raw.txt") is None  # content is .md only
    assert c("coaching-sessions/2026/x/attachments/raw.md") is None
    assert c("context/profile.md") is None
    # studies/dashboards/toolbox are not year-nested: primary sits one level
    # shallower; any OTHER root .md there is project material, not a validated row
    assert c("studies/swim-pacing/swim-pacing.md") == "artifact"
    assert c("studies/swim-pacing/findings.md") is None
    assert c("dashboards/weekly-load/weekly-load.md") == "artifact"
    assert c("toolbox/ow-current-fit/ow-current-fit.md") == "artifact"
    assert c("toolbox/ow-current-fit/README.md") is None


def test_classify_doc_file_subfolders_are_not_auto_processed(tmp_path):
    # root-only: a .md nested in a custom subfolder is the user's space,
    # classified None so the write guards skip it (matches read_content_files,
    # which globs the folder root only). The corpus validator still surfaces the
    # stray subdir via _root_shape_violations.
    c = lambda p: coach_cli._classify_doc_file(tmp_path, p)[0]  # noqa: E731
    assert c("coaching-sessions/2026/x/sub/detail.md") is None
    assert c("dossiers/active/x/data/notes.md") is None
    assert c("dossiers/archive/2026/x/data/notes.md") is None
    # docs/ is exactly one level deep — nothing below it is auto-processed
    assert c("dossiers/active/x/docs/sub/notes.md") is None
    assert c("coaching-sessions/2026/x/docs/sub/notes.md") is None
    # a nested folder-named .md is likewise not a doc-folder root
    assert c("dossiers/active/x/sub/sub.md") is None
    assert c("coaching-sessions/2026/x/sub/x.md") is None
    # depth is category-aware: a year-nested layout one level too shallow is None
    assert c("dossiers/x/x.md") is None
    # ...but a non-year-nested study primary at that same depth is valid
    assert c("studies/x/x.md") == "artifact"
    # a .md inside a tool's code tree is never a doc row
    assert c("toolbox/x/src/x.md") is None
    # a study run doc is project material, not a doc row
    assert c("studies/2606_x/runs/run_260924-143012/"
             "2606_x_run_260924-143012.md") is None


# --- active-dossiers ----------------------------------------------------------

def test_active_dossiers_excludes_concluded():
    out = run_cli(CLEAN, "active-dossiers").stdout
    assert "dossiers/active/260330-race-starnberger-see/" in out
    assert "updated 2026-06-10" in out
    assert "251201-medical-knee" not in out  # concluded
    assert "coaching-sessions" not in out
    # dossiers only — studies/dashboards/toolbox are separate substrates,
    # not digested
    assert "studies/2604_swim-pacing/" not in out
    assert "dashboards/weekly-load/" not in out
    assert "toolbox/ow-current-fit/" not in out


def test_active_dossiers_computed_file_listing():
    out = run_cli(CLEAN, "active-dossiers").stdout
    # the folder is the list: docs/ content files, no stored descriptors
    assert "    - docs/strategy-260330.md\n" in out
    assert "    - docs/strategy-v1-260330.md (superseded)\n" in out
    assert "strategy-260330.md —" not in out  # no descriptor suffix anymore
    # attachments and the folder-named primary doc are not listed
    assert "pacing-plan.csv" not in out
    assert "260330-race-starnberger-see.md" not in out
    # studies/dashboards keep only their manifest row — no file listing
    assert "_run_260422-093000" not in out


# --- by-tag / by-type ----------------------------------------------------------

def test_by_tag_cross_category():
    out = run_cli(CLEAN, "by-tag", "swim").stdout
    # 6 docs + 1 dossier content file (strategy-260330.md) + 1 pin — one tag vocabulary
    assert "## Docs tagged 'swim' (8)" in out
    assert "coaching-sessions/2026/260610-review-swim/" in out
    assert "dossiers/active/260330-race-starnberger-see/" in out
    assert "studies/2604_swim-pacing/" in out
    assert "251110-review-base-block" not in out  # not tagged swim
    # the matching content file is listed under its own path, with summary
    assert "content files:" in out
    assert "- dossiers/active/260330-race-starnberger-see/docs/strategy-260330.md" in out
    assert "pacing plan, feed-zone logistics" in out
    # tagged pins ride along, title + path
    assert "pins:" in out
    assert "pins/learnings/2026/260610-fins-as-freestyle.md" in out


def test_by_type_cross_category():
    out = run_cli(CLEAN, "by-type", "review").stdout
    assert "## Docs of type 'review' (3)" in out
    assert "260610-review-swim" in out
    assert "251110-review-base-block" in out
    out = run_cli(CLEAN, "by-type", "race").stdout
    assert "dossiers/active/260330-race-starnberger-see/" in out
    assert "coaching-sessions" not in out
    # `by-type tool` is the deep-query path for the toolbox shelf — unlike
    # the digest's capability index, it also surfaces concluded tools
    out = run_cli(CLEAN, "by-type", "tool").stdout
    assert "## Docs of type 'tool' (2)" in out
    assert "toolbox/retired-splits/" in out
    assert "toolbox/ow-current-fit/" in out


# --- tags ----------------------------------------------------------------------

def test_tags_counts_and_order():
    out = run_cli(CLEAN, "tags").stdout
    lines = [l for l in out.splitlines() if l and not l.startswith("#")]
    # doc tags + dossier content-file tags (strategy-260330.md: swim, race-prep)
    # + pin tags (260610-fins-as-freestyle: swim) + record tags
    assert lines[0] == "swim (8)"
    assert "spine (2)" in lines
    assert "open-water (2)" in lines
    assert "load (2)" in lines
    assert "race-prep (2)" in lines
    # count desc, then name asc
    counts = [int(l.split("(")[1].rstrip(")")) for l in lines]
    assert counts == sorted(counts, reverse=True)


# --- validate --------------------------------------------------------------------

def test_validate_clean_fixture():
    result = run_cli(CLEAN, "validate")
    assert result.returncode == 0
    assert result.stdout.strip() == coach_cli.VALIDATE_CLEAN


def test_validate_catches_every_planted_violation():
    result = run_cli(VIOLATIONS, "validate")
    assert result.returncode == 1
    out = result.stdout
    expectations = [
        # missing required field
        ("260601-review-missing-summary", "missing required field 'summary'"),
        # invalid doc-level status
        ("260520-race-bad-status", "invalid status 'open'"),
        # legacy embedded lifecycle lists — caught by the generic allow-list
        ("260603-review-legacy-lists",
         "unknown frontmatter key 'open_questions' — not in the session "
         "frontmatter schema"),
        ("260603-review-legacy-lists",
         "unknown frontmatter key 'directives' — not in the session "
         "frontmatter schema"),
        # dangling related wikilink
        ("260607-review-dangling", "related wikilink does not resolve"),
        # a related entry in path form: must be a wikilink
        ("260607-review-dangling", "related entry is not a wikilink"),
        # dangling supersedes wikilink
        ("260607-review-dangling", "supersedes wikilink does not resolve"),
        # inventory-shaped key on a manifest (subsumes the old contents: check)
        ("260525-reference-deprecated-contents",
         "unknown frontmatter key 'contents' — the folder is the list"),
        # dialect key on the wrong surface — generic fallback on any surface
        ("260525-reference-deprecated-contents",
         "unknown frontmatter key 'open_questions' — not in the dossier "
         "frontmatter schema"),
        # arbitrary non-schema key — generic fallback names the schema
        ("260525-reference-deprecated-contents",
         "unknown frontmatter key 'priority' — not in the dossier frontmatter "
         "schema"),
        # stray non-md root file in a dossier
        ("260530-reference-bad-content-files",
         "stray root file 'scan.pdf' — a dossier root holds only the "
         "folder-named primary doc, docs/, and attachments/; content .md "
         "files go in docs/; " + coach_cli._ORIGIN_HINT),
        # frontpage body authored per-dossier (folder-name H1 + prose)
        ("260530-reference-bad-content-files",
         "frontpage body diverges from the fixed shape"),
        # content .md at the dossier root instead of docs/
        ("260530-reference-bad-content-files",
         "stray root file 'notes.md' — a dossier root holds only"),
        # content file with an out-of-enum status
        ("260530-reference-bad-content-files",
         "content file 'docs/protocol.md': invalid status 'wip'"),
        # dangling doc-level related: on a content file
        ("260530-reference-bad-content-files",
         "content file 'docs/protocol.md': related wikilink does not resolve: "
         "[[no-such-doc-anywhere]]"),
        # stray extra root file in a coaching-session folder
        ("260601-review-missing-summary",
         "stray root file 'extra.txt' — a session root holds only the "
         "folder-named primary doc, docs/, and attachments/"),
        # content .md at the session root instead of docs/
        ("260613-review-bad-sibling",
         "stray root file 'stray-root-note.md' — a session root holds only"),
        # malformed YAML
        ("260609-review-broken-yaml", "unparseable YAML"),
        # oversized doc summary
        ("260611-review-budget-blowout",
         "summary exceeds budget (345 > 300 chars) — frontmatter is an index, "
         "not the document; move detail to the body"),
        # --- planted pin violations ---
        # the retired 'open' status is out of the pin enum
        ("pins/open-questions/2026/260601-bad-status.md",
         "invalid status 'open' "
         "(expected active|parked|promoted|superseded|resolved|retired)"),
        # up is required — a pin's up: is not derivable
        ("pins/directives/2026/260604-missing-up.md",
         "missing required field 'up'"),
        # category is required — the folder's frontmatter mirror
        ("pins/directives/2026/260604-missing-up.md",
         "missing required field 'category'"),
        # category key contradicting the folder
        ("pins/directives/2026/260614-category-mismatch.md",
         "category 'learnings' does not match the folder (pins/directives/)"),
        # body budget, soft tier
        ("pins/learnings/2026/260605-oversized-body.md",
         "body is getting long (680 > 600 chars)"),
        # body budget, strong tier
        ("pins/learnings/2026/260615-oversized-body-strong.md",
         "body far exceeds the budget (1100 > 1000 chars)"),
        # dangling up and related
        ("pins/open-questions/2026/260607-dangling-up.md",
         "up wikilink does not resolve: [[999999-does-not-exist]]"),
        ("pins/open-questions/2026/260607-dangling-up.md",
         "related wikilink does not resolve: [[000000-ghost-pin]]"),
        # closed pin dialect — generic fallback names the schema
        ("pins/open-questions/2026/260608-unknown-key.md",
         "unknown frontmatter key 'priority' — not in the pin frontmatter "
         "schema"),
        # year folder disagrees with date:
        ("pins/learnings/2025/260609-wrong-year.md",
         "filed under pins/learnings/2025/ but date: 2026-06-09"),
        # stem without the {YYMMDD}- prefix
        ("pins/directives/2026/no-date-prefix.md",
         "pin filename must be {YYMMDD}-{slug}.md"),
        # malformed YAML in a pin
        ("pins/directives/2026/260611-broken-yaml.md", "unparseable YAML"),
        # up pointing at another pin instead of the originating doc
        ("pins/learnings/2026/260612-up-is-pin.md",
         "up points at another pin ([[260601-bad-status]])"),
        # unknown category folder under pins/
        ("pins/", "stray entry 'notes' — pins/ holds exactly the category "
                  "folders (open-questions, directives, learnings)"),
        # pin file at the wrong depth (directly in the category folder)
        ("pins/open-questions/", "stray entry 'loose.md' — pins are filed as "
                                 "{YYYY}/{YYMMDD}-{slug}.md"),
        # oversized dossier content-file summary
        ("260530-reference-bad-content-files",
         "content file 'docs/summary-bloat.md': summary exceeds budget "
         "(316 > 300 chars) — "
         "frontmatter is an index, not the document; move detail to the body"),
        # archived on a non-dossier artifact (toolbox) — tailored hint
        ("bad-tool",
         "unknown frontmatter key 'archived' — archived is a dossier lifecycle "
         "field — only dossier primary docs archive; studies/dashboards/toolbox "
         "and sessions end by status flip alone"),
        # README.md in a project root — docs live in the primary doc's body
        ("bad-tool",
         "stray README.md — project documentation lives in the primary "
         "doc's body"),
    ]
    for path_fragment, message_fragment in expectations:
        assert any(
            path_fragment in line and message_fragment in line
            for line in out.splitlines()
        ), f"missing violation: {path_fragment} / {message_fragment}"
    # content file carrying a key outside the closed schema
    assert any("260613-review-bad-sibling" in l
               and "content file 'docs/detail.md'" in l
               and "unknown frontmatter key 'priority'" in l
               for l in out.splitlines())
    # duplicate content-file basename across categories (warn-level nudge)
    assert any("duplicate content-file basename 'detail.md'" in l
               and "260530-reference-bad-content-files/" in l
               and "260613-review-bad-sibling/" in l
               for l in out.splitlines())
    # near-duplicate tags
    assert any("'Swim'" in l and "'swim'" in l for l in out.splitlines())
    assert any("'race-prep'" in l and "'race_prep'" in l for l in out.splitlines())
    assert any("'interval'" in l and "'intervals'" in l for l in out.splitlines())
    # oversized context/
    assert any("context/" in l and "exceeds" in l for l in out.splitlines())


def test_validate_invalid_date(tmp_path):
    doc = tmp_path / "coaching-sessions" / "2026" / "260101-review-bad-date"
    doc.mkdir(parents=True)
    (doc / f"{doc.name}.md").write_text(
        "---\n"
        "date: not-a-date\n"
        "type: review\n"
        "status: concluded\n"
        "summary: Bad date.\n"
        "---\n# Body\n"
    )
    result = run_cli(tmp_path, "validate")
    assert result.returncode == 1
    assert "invalid date 'not-a-date'" in result.stdout


def test_validate_invalid_last_updated(tmp_path):
    # a non-date last_updated is flagged by validate, not printed verbatim
    # as 'updated <garbage>'.
    doc = tmp_path / "dossiers" / "active" / "260101-reference-x"
    doc.mkdir(parents=True)
    (doc / f"{doc.name}.md").write_text(
        "---\n"
        "type: reference\n"
        "status: active\n"
        "summary: Valid artifact doc.\n"
        "last_updated: whenever\n"
        "---\n# Overview\n"
    )
    result = run_cli(tmp_path, "validate")
    assert result.returncode == 1
    assert "invalid last_updated 'whenever'" in result.stdout


def test_validate_content_file_missing_summary_and_bad_date(tmp_path):
    doc = _mk_dossier(tmp_path, "260601-reference-x",
                      "---\ndate: June first\nstatus: active\n---\n# No summary\n")
    result = run_cli(tmp_path, "validate")
    assert result.returncode == 1
    assert "content file 'docs/notes.md': missing required field 'summary'" in result.stdout
    assert "content file 'docs/notes.md': invalid date 'June first'" in result.stdout


def _mk_review_session(folder, *, status="concluded", related=None, supersedes=None,
                       extra=""):
    folder.mkdir(parents=True, exist_ok=True)
    body = (
        "---\n"
        "date: 2026-01-01\n"
        "type: review\n"
        f"status: {status}\n"
        "summary: A session.\n"
    )
    if related:
        body += "related:\n" + "".join(f'  - "{r}"\n' for r in related)
    if supersedes:
        body += f'supersedes: "{supersedes}"\n'
    body += extra + "---\n# Body\n"
    (folder / f"{folder.name}.md").write_text(body)


def test_validate_flags_related_inside_own_folder(tmp_path):
    # A related: link that resolves inside the doc's own folder is the
    # documented decomposition smell — it should be a docs/ content file or
    # inline, not a cross-doc pointer.
    doc = tmp_path / "coaching-sessions" / "2026" / "260101-review-self"
    _mk_review_session(
        doc,
        related=["[[260101-review-self]]"],
    )
    (doc / "docs").mkdir()
    (doc / "docs" / "detail.md").write_text(
        '---\nsummary: A deep-dive.\nup: "[[260101-review-self]]"\n---\n# Detail\n')
    result = run_cli(tmp_path, "validate")
    assert result.returncode == 1
    assert "related wikilink points at itself ([[260101-review-self]])" in result.stdout


def test_validate_allows_related_to_other_doc(tmp_path):
    a = tmp_path / "coaching-sessions" / "2026" / "260101-review-a"
    b = tmp_path / "coaching-sessions" / "2026" / "260102-review-b"
    _mk_review_session(b)
    _mk_review_session(a, related=["[[260102-review-b]]"])
    result = run_cli(tmp_path, "validate")
    assert result.returncode == 0
    assert "points at itself" not in result.stdout


def test_validate_flags_supersedes_target_not_superseded(tmp_path):
    old = tmp_path / "coaching-sessions" / "2026" / "260101-review-old"
    new = tmp_path / "coaching-sessions" / "2026" / "260102-review-new"
    _mk_review_session(old, status="active")  # not flipped to superseded
    _mk_review_session(new, supersedes="[[260101-review-old]]")
    result = run_cli(tmp_path, "validate")
    assert result.returncode == 1
    assert "expected superseded" in result.stdout


def test_validate_allows_supersedes_target_superseded(tmp_path):
    old = tmp_path / "coaching-sessions" / "2026" / "260101-review-old"
    new = tmp_path / "coaching-sessions" / "2026" / "260102-review-new"
    _mk_review_session(old, status="superseded")
    _mk_review_session(new, supersedes="[[260101-review-old]]")
    result = run_cli(tmp_path, "validate")
    assert result.returncode == 0
    assert "expected superseded" not in result.stdout
    assert "supersedes cycle" not in result.stdout


def test_validate_flags_supersedes_cycle(tmp_path):
    a = tmp_path / "coaching-sessions" / "2026" / "260101-review-a"
    b = tmp_path / "coaching-sessions" / "2026" / "260102-review-b"
    # both superseded so only the cycle (not the status check) fires
    _mk_review_session(a, status="superseded",
                   supersedes="[[260102-review-b]]")
    _mk_review_session(b, status="superseded",
                   supersedes="[[260101-review-a]]")
    result = run_cli(tmp_path, "validate")
    assert result.returncode == 1
    assert "supersedes cycle" in result.stdout


def test_summary_budget_measured_on_normalized_text(tmp_path):
    # A multi-line YAML block summary whose raw text (newlines + inner
    # indentation preserved by the literal block) exceeds the budget, but
    # whose whitespace-normalized length is just under it — must NOT fire.
    doc = tmp_path / "coaching-sessions" / "2026" / "260101-review-folded"
    doc.mkdir(parents=True)
    chunk = "x" * 50
    lines = [f"  {chunk}"] + [f"  {' ' * 12}{chunk}" for _ in range(4)]
    (doc / f"{doc.name}.md").write_text(
        "---\n"
        "date: 2026-01-01\n"
        "type: review\n"
        "status: concluded\n"
        "summary: |\n"
        + "\n".join(lines) + "\n"
        "---\n# Body\n"
    )
    meta = coach_cli.read_doc_meta(tmp_path, doc)
    # the raw value would (wrongly) exceed the budget; normalized does not
    assert len(meta["summary"]) > coach_cli.SUMMARY_MAX_CHARS
    assert len(coach_cli.one_line(meta["summary"])) <= coach_cli.SUMMARY_MAX_CHARS
    result = run_cli(tmp_path, "validate")
    assert result.returncode == 0
    assert "summary exceeds budget" not in result.stdout


def test_validate_ignores_dotfiles():
    # drop dotfiles into a clean dossier root and attachments/ — still clean
    dossier = CLEAN / "dossiers" / "active" / "260330-race-starnberger-see"
    session = CLEAN / "coaching-sessions" / "2026" / "260610-review-swim"
    planted = [dossier / ".gitkeep", dossier / ".DS_Store",
               dossier / "attachments" / ".gitkeep", session / ".DS_Store"]
    try:
        for f in planted:
            f.write_text("")
        result = run_cli(CLEAN, "validate")
        assert result.returncode == 0
        assert result.stdout.strip() == coach_cli.VALIDATE_CLEAN
        out = run_cli(CLEAN, "show", "dossiers/active/260330-race-starnberger-see").stdout
        assert ".gitkeep" not in out and ".DS_Store" not in out
    finally:
        for f in planted:
            f.unlink(missing_ok=True)


# --- validate --doc (single-doc scoped validation) ---------------------------

def test_validate_doc_path_forms_resolve_to_same_doc():
    dossier = "dossiers/active/260330-race-starnberger-see"
    results = [
        run_cli(CLEAN, "validate", "--doc", path)
        for path in (
            dossier,                                   # doc folder, relative
            str(CLEAN / dossier),                      # doc folder, absolute
            f"{dossier}/260330-race-starnberger-see.md",  # the primary doc itself
            f"{dossier}/strategy-260330.md",           # a content file
            f"{dossier}/attachments/pacing-plan.csv",  # an attachments file
        )
    ]
    for r in results:
        assert r.returncode == 0
        assert r.stdout == results[0].stdout  # identical output for every form
    assert results[0].stdout.strip() == coach_cli.VALIDATE_CLEAN


def test_validate_doc_primary_doc_resolves_like_folder():
    session = "coaching-sessions/2026/260610-review-swim"
    via_folder = run_cli(CLEAN, "validate", "--doc", session)
    via_file = run_cli(CLEAN, "validate", "--doc",
                       f"{session}/260610-review-swim.md")
    assert via_folder.returncode == via_file.returncode == 0
    assert via_folder.stdout == via_file.stdout


def test_validate_doc_reports_only_that_docs_violations():
    result = run_cli(
        VIOLATIONS, "validate",
        "--doc", "coaching-sessions/2026/260601-review-missing-summary/"
                 "260601-review-missing-summary.md",
    )
    assert result.returncode == 1
    out = result.stdout
    # this doc's own violations are present
    assert "260601-review-missing-summary" in out
    assert "missing required field 'summary'" in out
    assert "stray root file 'extra.txt'" in out
    # other docs' violations are absent
    assert "260520-race-bad-status" not in out
    assert "invalid status 'open'" not in out
    assert "260611-review-budget-blowout" not in out
    # corpus-wide checks are skipped
    assert "near-duplicate" not in out
    assert "context/" not in out


def test_validate_doc_clean_doc_in_violating_corpus():
    # the corpus has violations, but this one doc is clean -> exit 0
    full = run_cli(VIOLATIONS, "validate")
    assert full.returncode == 1
    result = run_cli(
        VIOLATIONS, "validate",
        "--doc", "coaching-sessions/2026/260612-review-clean",
    )
    assert result.returncode == 0
    assert result.stdout.strip() == coach_cli.VALIDATE_CLEAN


def test_validate_doc_non_doc_path_exits_2():
    for bad in ("context", "coaching-sessions/2026", "does/not/exist",
                "/tmp", ".."):
        result = run_cli(CLEAN, "validate", "--doc", bad)
        assert result.returncode == 2, f"expected exit 2 for {bad!r}"
        assert result.stdout == ""
        assert "not a doc path" in result.stderr
        assert len(result.stderr.strip().splitlines()) == 1


def test_validate_doc_folder_outside_categories_exits_2(tmp_path):
    # an Obsidian folder note has the {folder}/{folder}.md shape but no
    # doc category, so it is not a doc
    for folder in ("notes", "inbox/notes"):
        (tmp_path / folder).mkdir(parents=True)
        (tmp_path / folder / "notes.md").write_text("free text\n",
                                                    encoding="utf-8")
    for path in ("notes/notes.md", "notes", "inbox/notes/notes.md"):
        result = run_cli(tmp_path, "validate", "--doc", path)
        assert result.returncode == 2, f"expected exit 2 for {path!r}"
        assert result.stdout == ""
        assert "not a doc path" in result.stderr


def test_validate_doc_category_is_workspace_relative(tmp_path):
    # a parent folder named like a category does not make a doc
    ws = tmp_path / "toolbox" / "ws"
    (ws / "notes").mkdir(parents=True)
    (ws / "notes" / "notes.md").write_text("free text\n", encoding="utf-8")
    (ws / "ws.md").write_text("free text\n", encoding="utf-8")
    for path in ("notes/notes.md", "notes", "."):
        result = run_cli(ws, "validate", "--doc", path)
        assert result.returncode == 2, f"expected exit 2 for {path!r}"
        assert result.stdout == ""
        assert "not a doc path" in result.stderr


# --- show ----------------------------------------------------------------------

def test_show_dossier_meta_contents_attachments():
    result = run_cli(CLEAN, "show", "dossiers/active/260330-race-starnberger-see")
    assert result.returncode == 0
    out = result.stdout
    # meta row
    assert "## dossiers/active/260330-race-starnberger-see/" in out
    assert "period: 260330" in out
    assert "type: race" in out
    assert "status: active" in out
    assert "summary: Starnberger See open-water race dossier" in out
    assert "tags: swim, open-water, race-prep" in out
    assert "last_updated: 2026-06-10" in out
    # contents section: docs/-relative file, indented summary, tags, related;
    # status only when not active
    i_contents = out.index("### Contents")
    assert "- docs/strategy-260330.md\n  pacing plan, feed-zone logistics, plan B for chop" in out
    assert "  tags: swim, race-prep" in out
    assert "  related: [[medical-blutbilder]]" in out
    assert "- docs/strategy-v1-260330.md\n  status: superseded\n  first-draft strategy" in out
    # attachments section: names only
    i_attachments = out.index("### Attachments")
    assert i_contents < i_attachments
    assert "- pacing-plan.csv" in out[i_attachments:]


def test_show_renders_endless_anchor():
    # a dossier without period: renders as 'endless'
    r = run_cli(CLEAN, "show", "dossiers/active/medical-blutbilder")
    assert r.returncode == 0
    assert "period: endless" in r.stdout


def test_show_session_meta_and_attachments():
    result = run_cli(CLEAN, "show", "coaching-sessions/2026/260610-review-swim/")
    assert result.returncode == 0
    out = result.stdout
    assert "## coaching-sessions/2026/260610-review-swim/" in out
    assert "date: 2026-06-10" in out
    assert "type: review" in out
    assert "status: concluded" in out
    assert "supersedes: [[260605-review-week1]]" in out
    # sessions list their content files, then attachments
    i_contents = out.index("### Contents")
    i_attachments = out.index("### Attachments")
    assert i_contents < i_attachments
    assert "- docs/kick-set-detail-260610.md" in out
    assert "stroke-by-stroke kick-set breakdown" in out
    assert "260610-review-swim.md" not in out[i_contents:i_attachments]  # primary doc not listed


def test_show_lists_pins_that_link_the_doc():
    out = run_cli(CLEAN, "show", "coaching-sessions/2026/260610-review-swim").stdout
    pins = out[out.index("### Pins"):]
    assert out.index("### Attachments") < out.index("### Pins")
    up, related = pins.split("\nrelated:\n")
    # up: every status, closed ones included
    for stem in ("260610-two-ow-sessions", "260610-pool-only",
                 "260610-altitude-cap", "260610-kick-set-rpe",
                 "260610-ferritin-recheck", "260610-fins-as-freestyle"):
        assert f"/{stem}.md" in up
    assert "[superseded]\n  pins/directives/2026/260610-pool-only.md" in up
    assert "[parked]" in up
    # related: links the doc, up: points elsewhere; closed pins too
    assert related.strip().splitlines() == [
        "- Does low-HR long-run tolerance hold as volume climbs? [resolved]",
        "  pins/open-questions/2025/251110-low-hr-tolerance.md",
    ]
    assert "251110-low-hr-tolerance" not in up


def test_show_pins_newest_first(tmp_path):
    ws = tmp_path / "ws"
    shutil.copytree(CLEAN, ws)
    older = ws / "pins/learnings/2025/251201-old-link.md"
    older.parent.mkdir(parents=True, exist_ok=True)
    older.write_text(
        "---\ncategory: learnings\ntitle: Old link\ndate: 2025-12-01\n"
        "status: retired\nup: \"[[251110-review-base-block]]\"\n"
        "related:\n  - \"[[260610-review-swim]]\"\n---\nOld.\n")
    both = ws / "pins/learnings/2026/260611-both-links.md"
    both.parent.mkdir(parents=True, exist_ok=True)
    both.write_text(
        "---\ncategory: learnings\ntitle: Both links\ndate: 2026-06-11\n"
        "status: active\nup: \"[[260610-review-swim]]\"\n"
        "related:\n  - \"[[260610-review-swim]]\"\n---\nBoth.\n")
    out = run_cli(ws, "show", "coaching-sessions/2026/260610-review-swim").stdout
    up, related = out[out.index("### Pins"):].split("\nrelated:\n")
    assert related.index("251201-old-link") < related.index("251110-low-hr-tolerance")
    assert "260611-both-links" in up
    assert "260611-both-links" not in related


def test_show_pins_block_none_without_pins():
    out = run_cli(CLEAN, "show", "dossiers/active/medical-blutbilder").stdout
    assert out.rstrip().endswith("### Pins\n\nnone")


def test_show_not_a_doc_folder():
    result = run_cli(CLEAN, "show", "dossiers/active/does-not-exist")
    assert result.returncode == 1
    assert "not a doc" in result.stderr
    result = run_cli(CLEAN, "show", "context")  # exists but holds no doc
    assert result.returncode == 1
    assert "not a doc" in result.stderr


def test_show_resolves_like_validate_doc():
    # show shares validate --doc's resolution: a file inside the folder and an
    # absolute path both resolve to the owning doc folder.
    inside = run_cli(
        CLEAN, "show",
        "coaching-sessions/2026/260610-review-swim/260610-review-swim.md")
    assert inside.returncode == 0
    assert "## coaching-sessions/2026/260610-review-swim/" in inside.stdout
    content = run_cli(
        CLEAN, "show",
        "coaching-sessions/2026/260610-review-swim/docs/kick-set-detail-260610.md")
    assert content.returncode == 0
    assert "## coaching-sessions/2026/260610-review-swim/" in content.stdout
    absolute = run_cli(
        CLEAN, "show", str(CLEAN / "dossiers/active/260330-race-starnberger-see"))
    assert absolute.returncode == 0
    assert "## dossiers/active/260330-race-starnberger-see/" in absolute.stdout


# --- up: the primary doc a content file belongs under ------------------------

def _mk_dossier(root, slug, content=None):
    doc = root / "dossiers" / "active" / slug
    (doc / "docs").mkdir(parents=True)
    (doc / f"{slug}.md").write_text(
        "---\ntype: reference\nstatus: active\n"
        "summary: x.\nlast_updated: 2026-06-01\n---\n"
        + FRONTPAGE, encoding="utf-8")
    if content is not None:
        (doc / "docs" / "notes.md").write_text(content, encoding="utf-8")
    return doc


def _mk_content_owner(root, kind):
    """A dossier or a session doc folder and the path of one docs/ file in it."""
    if kind == "dossier":
        doc = _mk_dossier(root, "260601-reference-x")
        return doc, doc / "docs" / "notes.md"
    doc = root / "coaching-sessions" / "2026" / "260601-review-x"
    _mk_review_session(doc)
    (doc / "docs").mkdir()
    return doc, doc / "docs" / "detail-260101.md"


@pytest.mark.parametrize("kind", ["dossier", "session"])
@pytest.mark.parametrize("up", [None, "somewhere-else", "own"])
def test_validate_checks_content_file_up(tmp_path, kind, up):
    doc, content = _mk_content_owner(tmp_path, kind)
    target = doc.name if up == "own" else up
    content.write_text("---\nsummary: a note.\n"
                       + (f'up: "[[{target}]]"\n' if target else "")
                       + "---\nbody\n", encoding="utf-8")
    r = run_cli(tmp_path, "validate")
    if up == "own":
        assert r.returncode == 0, r.stdout
    else:
        assert r.returncode == 1
        assert (f"'docs/{content.name}': up: must name the owning doc folder; "
                f'the line is: up: "[[{doc.name}]]"') in r.stdout


# --- the fixed frontpage body -------------------------------------------------

def test_validate_flags_frontpage_orientation_prose(tmp_path):
    # the frontpage body is fixed: even well-meaning reading-order prose is
    # stored orientation that drifts from docs/ — it belongs in filename sort
    # order and per-doc summary: fields, both rendered by the view itself.
    doc = tmp_path / "dossiers" / "active" / "reference-x"
    (doc / "docs").mkdir(parents=True)
    (doc / "reference-x.md").write_text(
        "---\ntype: reference\nstatus: active\nsummary: x.\n---\n"
        + FRONTPAGE.replace("# Contents\n",
                            "# Contents\n\nStart with the framework doc.\n", 1),
        encoding="utf-8")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    line = next(l for l in r.stdout.splitlines()
                if "frontpage body diverges from the fixed shape" in l)
    assert "dossiers/active/reference-x/" in line
    assert "summary:" in line  # names where orientation belongs instead


def test_frontpage_body_whitespace_never_flags(tmp_path):
    # comparison is whitespace-normalized: trailing spaces and blank-line
    # padding (editor churn) never trip the check — only authored divergence.
    doc = tmp_path / "dossiers" / "active" / "reference-x"
    (doc / "docs").mkdir(parents=True)
    padded = "\n".join(l + "  " for l in coach_cli.FRONTPAGE_BODY.splitlines())
    (doc / "reference-x.md").write_text(
        "---\ntype: reference\nstatus: active\nsummary: x.\n"
        "last_updated: 2026-06-01\n---\n\n"
        + padded + "\n\n\n", encoding="utf-8")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 0, r.stdout


def test_frontpage_body_matches_artifact_template():
    # The fixed body necessarily lives twice: templates/frontpage-template.md
    # (what gets scaffolded) and FRONTPAGE_BODY (what validate compares
    # against). This assert is the sync guard — an edit to one without the
    # other fails here, not weeks later as validate noise on freshly
    # scaffolded dossiers.
    template = (TESTS_DIR.parent.parent / "templates"
                / "frontpage-template.md").read_text(encoding="utf-8")
    assert coach_cli.FRONTPAGE_BODY in template


def test_content_template_matches_content_schema():
    # templates/content-template.md documents the content-file key set; the
    # CLI enforces it. An edit to one without the other fails here.
    template = (TESTS_DIR.parent.parent / "templates"
                / "content-template.md").read_text(encoding="utf-8")
    fm = template.split("---", 2)[1]
    keys = [ln.split(":", 1)[0] for ln in fm.splitlines()
            if ln and not ln.startswith(("#", " "))]
    assert set(keys) == set(coach_cli.CONTENT_ALLOWED)
    status = next(ln for ln in fm.splitlines() if ln.startswith("status:"))
    assert status.split(":", 1)[1].split("#")[0].strip() in coach_cli.DOC_STATUSES


# --- doc-level related: on dossier content files -----------------------------

def test_validate_doc_level_related_resolves_clean(tmp_path):
    # links live at the level where the relation holds: a content file may
    # carry its own related: — clean when the wikilink resolves
    _mk_dossier(tmp_path, "260601-reference-x",
                '---\nsummary: a note.\nup: "[[260601-reference-x]]"\n'
                'related:\n  - "[[260601-reference-y]]"\n---\nbody\n')
    _mk_dossier(tmp_path, "260601-reference-y")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 0, r.stdout


def test_validate_flags_related_pointing_at_own_dossier(tmp_path):
    # pointing related: at the own dossier duplicates up:
    _mk_dossier(tmp_path, "260601-reference-x",
                '---\nsummary: a note.\nup: "[[260601-reference-x]]"\n'
                'related:\n  - "[[260601-reference-x]]"\n---\nbody\n')
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    assert ("content file 'docs/notes.md': related wikilink points at "
            "itself ([[260601-reference-x]])" in r.stdout)


def test_validate_flags_non_wikilink_content_related(tmp_path):
    _mk_dossier(tmp_path, "260601-reference-x",
                '---\nsummary: a note.\nup: "[[260601-reference-x]]"\n'
                'related:\n  - dossiers/2026/somewhere\n---\nbody\n')
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    assert "related entry is not a wikilink" in r.stdout


def test_validate_flags_root_content_and_does_not_index_it(tmp_path):
    # a root content .md is flagged toward docs/ and is not a content file
    doc = _mk_dossier(tmp_path, "260601-reference-x")
    (doc / "stray.md").write_text(
        '---\nsummary: root content.\nup: "[[260601-reference-x]]"\n'
        'tags: [straytag]\n---\nbody\n', encoding="utf-8")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    assert "stray root file 'stray.md' — a dossier root holds only" in r.stdout
    out = run_cli(tmp_path, "by-tag", "straytag").stdout
    assert "stray.md" not in out


def test_validate_flags_stray_entries_inside_docs(tmp_path):
    # the shape rule follows the content down into docs/: the readers glob
    # docs/*.md, so a raw file or a nested folder there would otherwise be
    # neither indexed nor flagged — exactly what the check caught at the root
    # before content moved a level down.
    doc = _mk_dossier(tmp_path, "260601-reference-x",
                      '---\nsummary: a note.\nup: "[[260601-reference-x]]"\n'
                      '---\nbody\n')
    (doc / "docs" / "scan.pdf").write_text("PDF", encoding="utf-8")
    (doc / "docs" / "sub").mkdir()
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    assert ("stray docs/ entry 'scan.pdf' — docs/ holds content .md files "
            f"only; {coach_cli._ORIGIN_HINT}") in r.stdout
    assert "stray docs/ entry 'sub'" in r.stdout
    # the legitimate content file next to them is untouched by the check
    assert "notes.md" not in r.stdout


def test_session_docs_holds_md_only(tmp_path):
    doc = tmp_path / "coaching-sessions" / "2026" / "260601-review-x"
    _mk_review_session(doc)
    (doc / "docs").mkdir()
    (doc / "docs" / "export.csv").write_text("a,b\n", encoding="utf-8")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    assert "stray docs/ entry 'export.csv'" in r.stdout


def test_session_root_content_is_flagged(tmp_path):
    # a session content .md at the folder root is flagged toward docs/
    doc = tmp_path / "coaching-sessions" / "2026" / "260601-review-x"
    _mk_review_session(doc)
    (doc / "detail.md").write_text(
        '---\nsummary: a deep-dive.\nup: "[[260601-review-x]]"\n---\nbody\n',
        encoding="utf-8")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    assert "stray root file 'detail.md' — a session root holds only" in r.stdout


CONTENT_PATHS = {"260617-review-x": "coaching-sessions/2026/260617-review-x/docs/detail.md",
                 "260617-plan-x": "dossiers/active/260617-plan-x/docs/notes.md"}


@pytest.mark.parametrize("owner", sorted(CONTENT_PATHS))
@pytest.mark.parametrize("up", [None, '"[[somewhere-else]]"', "260617-review-x"])
def test_pending_full_write_content_without_valid_up_blocks(tmp_path, owner, up):
    # a missing, wrong or unquoted-scalar up: blocks a full Write like every
    # other required key; the denial prints the line to add
    cf = "---\nsummary: a note.\n" + (f"up: {up}\n" if up else "") + "---\nbody\n"
    r = _pending(tmp_path, CONTENT_PATHS[owner], content=cf)
    assert r.returncode == 2, r.stdout
    assert f'the line is: up: "[[{owner}]]"' in r.stdout


def test_pending_edit_dropping_content_up_does_not_block(tmp_path):
    rel = CONTENT_PATHS["260617-review-x"]
    f = tmp_path / rel
    f.parent.mkdir(parents=True)
    f.write_text('---\nsummary: a note.\nup: "[[260617-review-x]]"\n---\nbody\n',
                 encoding="utf-8")
    r = _pending(tmp_path, rel, old='up: "[[260617-review-x]]"\n', new="")
    assert r.returncode == 0, r.stdout


def test_pending_up_is_an_allowed_key(tmp_path):
    # up passes the closed-schema guard on both content surfaces
    cf = ('---\nsummary: a note.\nup: "[[260617-plan-x]]"\n---\nbody\n')
    r = _pending(tmp_path, "dossiers/active/260617-plan-x/notes.md", content=cf)
    assert r.returncode == 0
    cf = ('---\nsummary: a sibling.\nup: "[[260617-review-x]]"\n---\nbody\n')
    r = _pending(tmp_path, "coaching-sessions/2026/260617-review-x/docs/detail.md",
                 content=cf)
    assert r.returncode == 0
    # ...but not on a primary doc (a doc's parent is its category, not a doc)
    r = _pending(tmp_path,
                 "coaching-sessions/2026/260617-review-x/260617-review-x.md",
                 content=SESSION_OK.replace("summary: a clean session\n",
                                            'summary: a clean session\nup: "[[x]]"\n'))
    assert r.returncode == 2
    assert "unknown frontmatter key 'up'" in r.stdout


def test_content_file_tags_policed_for_near_duplicates(tmp_path):
    # content-file tags join the one tag vocabulary — a drifted spelling
    # inside a dossier file is flagged like any doc-row tag
    doc = _mk_dossier(tmp_path, "260601-reference-x",
                      '---\nsummary: a note.\nup: "[[260601-reference-x]]"\n'
                      "tags: [race_prep]\n---\nbody\n")
    _write_session_tags(tmp_path, "260602-review-a", "race-prep")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    assert any("near-duplicate" in l and "race_prep" in l and "notes.md" in l
               for l in r.stdout.splitlines())


# --- wikilinks: the frontmatter link index (related:/supersedes:) ------------

def test_parse_wikilink_forms():
    pw = coach_cli.parse_wikilink
    assert pw("[[260613-review-month-phase1]]") == "260613-review-month-phase1"
    assert pw("  [[slug]]  ") == "slug"                      # whitespace-tolerant
    assert pw("[[slug|shown text]]") == "slug"               # alias
    assert pw("[[slug#section]]") == "slug"                  # heading anchor
    assert pw("[[dossiers/2026/slug]]") == "slug"            # path-qualified
    assert pw("coaching-sessions/2026/x/") is None           # plain path
    assert pw("[[]]") is None
    assert pw("[[a]] and [[b]]") is None                     # not a single link
    assert pw(None) is None


def test_resolve_wikilink_finds_doc_folders():
    matches = coach_cli.resolve_wikilink(CLEAN, "260330-race-starnberger-see")
    assert [m.name for m in matches] == ["260330-race-starnberger-see"]
    assert coach_cli.resolve_wikilink(CLEAN, "no-such-doc") == []
    # content files are not link targets — only doc folders resolve
    assert coach_cli.resolve_wikilink(CLEAN, "strategy") == []


def test_validate_accepts_alias_and_path_qualified_wikilinks(tmp_path):
    a = tmp_path / "coaching-sessions" / "2026" / "260101-review-a"
    b = tmp_path / "coaching-sessions" / "2026" / "260102-review-b"
    _mk_review_session(b)
    _mk_review_session(a, related=["[[260102-review-b|the corrected review]]",
                                   "[[coaching-sessions/2026/260102-review-b]]"])
    result = run_cli(tmp_path, "validate")
    assert result.returncode == 0, result.stdout


def test_validate_flags_path_form_related(tmp_path):
    a = tmp_path / "coaching-sessions" / "2026" / "260101-review-a"
    b = tmp_path / "coaching-sessions" / "2026" / "260102-review-b"
    _mk_review_session(b)
    _mk_review_session(a, related=["coaching-sessions/2026/260102-review-b/"])
    result = run_cli(tmp_path, "validate")
    assert result.returncode == 1
    assert "related entry is not a wikilink" in result.stdout
    assert ('write it as "[[name]]" with the doc or pin name'
            in result.stdout)


def test_validate_flags_duplicate_doc_slug(tmp_path):
    # the wikilink namespace is the set of doc-folder leaf names; a collision
    # (here: a study and a dashboard both named 'weekly-load') makes every
    # [[weekly-load]] ambiguous and is flagged at corpus level.
    for cat in ("studies", "dashboards"):
        doc = tmp_path / cat / "weekly-load"
        doc.mkdir(parents=True)
        (doc / "weekly-load.md").write_text(
            "---\ndate: 2026-06-01\ntype: dashboard\nstatus: active\n"
            "summary: x.\nlast_updated: 2026-06-01\n---\n# Overview\n",
            encoding="utf-8")
    result = run_cli(tmp_path, "validate")
    assert result.returncode == 1
    assert any("duplicate doc slug 'weekly-load'" in l
               for l in result.stdout.splitlines())
    assert "studies/weekly-load/" in result.stdout
    assert "dashboards/weekly-load/" in result.stdout


def test_validate_flags_duplicate_content_basename(tmp_path):
    # content-file basenames carry no uniqueness guarantee — a second gym.md
    # breaks nothing structural (the frontmatter link index only targets
    # primary docs) but makes bare [[gym]] prose links ambiguous in Obsidian,
    # so validate warns and names the housekeeping remedy.
    for slug in ("260601-plan-reha", "260701-plan-hypertrophy"):
        doc = tmp_path / "dossiers" / "active" / slug
        (doc / "docs").mkdir(parents=True)
        (doc / f"{slug}.md").write_text(
            "---\ndate: 2026-06-01\ntype: plan\nstatus: active\n"
            "summary: x.\n---\n" + FRONTPAGE, encoding="utf-8")
        (doc / "docs" / "gym.md").write_text(
            f'---\nsummary: gym plan.\nup: "[[{slug}]]"\n---\nbody\n',
            encoding="utf-8")
    result = run_cli(tmp_path, "validate")
    assert result.returncode == 1
    line = next(l for l in result.stdout.splitlines()
                if "duplicate content-file basename 'gym.md'" in l)
    assert "[[gym]]" in line                      # names the ambiguous link
    assert "more specific slug" in line           # names the remedy
    assert "dossiers/active/260601-plan-reha/" in line
    assert "dossiers/active/260701-plan-hypertrophy/" in line


def test_validate_flags_duplicate_content_basename_across_categories(tmp_path):
    # the namespace is workspace-wide: a session sibling and a dossier content
    # file sharing a basename collide too.
    session = tmp_path / "coaching-sessions" / "2026" / "260601-review-x"
    _mk_review_session(session)
    (session / "docs").mkdir()
    (session / "docs" / "swim.md").write_text(
        '---\nsummary: swim deep-dive.\nup: "[[260601-review-x]]"\n---\nbody\n',
        encoding="utf-8")
    _mk_dossier(tmp_path, "260601-reference-y")
    (tmp_path / "dossiers" / "active" / "260601-reference-y" / "docs" / "swim.md").write_text(
        '---\nsummary: swim notes.\nup: "[[260601-reference-y]]"\n---\nbody\n',
        encoding="utf-8")
    result = run_cli(tmp_path, "validate")
    assert result.returncode == 1
    assert any("duplicate content-file basename 'swim.md'" in l
               and "coaching-sessions/2026/260601-review-x/" in l
               and "dossiers/active/260601-reference-y/" in l
               for l in result.stdout.splitlines())


def test_validate_doc_reports_collision_involving_that_doc(tmp_path):
    # the scoped form (what the write-time nudge hook runs) includes the
    # corpus-level basename collision when the doc's own files are part of
    # it — so the second gym.md is flagged at creation time, when a rename
    # is cheapest, not first at the next session-start digest.
    for slug in ("260601-plan-reha", "260701-plan-hypertrophy"):
        doc = tmp_path / "dossiers" / "active" / slug
        (doc / "docs").mkdir(parents=True)
        (doc / f"{slug}.md").write_text(
            "---\ndate: 2026-06-01\ntype: plan\nstatus: active\n"
            "summary: x.\n---\n" + FRONTPAGE, encoding="utf-8")
        (doc / "docs" / "gym.md").write_text(
            f'---\nsummary: gym plan.\nup: "[[{slug}]]"\n---\nbody\n',
            encoding="utf-8")
    result = run_cli(tmp_path, "validate",
                     "--doc", "dossiers/active/260701-plan-hypertrophy")
    assert result.returncode == 1
    assert any("duplicate content-file basename 'gym.md'" in l
               for l in result.stdout.splitlines())


def test_validate_doc_skips_collision_not_involving_that_doc(tmp_path):
    # an uninvolved doc stays clean under the scoped form — the write-time
    # nudge never nags about other docs' collisions.
    for slug in ("260601-plan-reha", "260701-plan-hypertrophy"):
        doc = tmp_path / "dossiers" / "active" / slug
        (doc / "docs").mkdir(parents=True)
        (doc / f"{slug}.md").write_text(
            "---\ndate: 2026-06-01\ntype: plan\nstatus: active\n"
            "summary: x.\n---\n" + FRONTPAGE, encoding="utf-8")
        (doc / "docs" / "gym.md").write_text(
            f'---\nsummary: gym plan.\nup: "[[{slug}]]"\n---\nbody\n',
            encoding="utf-8")
    bystander = tmp_path / "dossiers" / "active" / "260801-plan-taper"
    (bystander / "docs").mkdir(parents=True)
    (bystander / "260801-plan-taper.md").write_text(
        "---\ntype: plan\nstatus: active\nsummary: x.\n"
        "last_updated: 2026-08-01\n---\n" + FRONTPAGE,
        encoding="utf-8")
    (bystander / "docs" / "swim.md").write_text(
        '---\nsummary: swim plan.\nup: "[[260801-plan-taper]]"\n---\nbody\n',
        encoding="utf-8")
    result = run_cli(tmp_path, "validate",
                     "--doc", "dossiers/active/260801-plan-taper")
    assert result.returncode == 0
    assert result.stdout.strip() == coach_cli.VALIDATE_CLEAN


def test_validate_doc_reports_slug_collision_involving_that_doc(tmp_path):
    # the scoped form also carries the duplicate-doc-slug corpus check when
    # this doc's own slug is the colliding one — creating a doc folder whose
    # name already exists anywhere in the corpus is nudged at write time.
    for cat in ("studies", "dashboards"):
        doc = tmp_path / cat / "weekly-load"
        doc.mkdir(parents=True)
        (doc / "weekly-load.md").write_text(
            "---\ndate: 2026-06-01\ntype: dashboard\nstatus: active\n"
            "summary: x.\nlast_updated: 2026-06-01\n---\n# Overview\n",
            encoding="utf-8")
    result = run_cli(tmp_path, "validate", "--doc", "dashboards/weekly-load")
    assert result.returncode == 1
    assert any("duplicate doc slug 'weekly-load'" in l
               for l in result.stdout.splitlines())
    # a doc with a unique slug stays clean
    bystander = tmp_path / "studies" / "monthly-report"
    bystander.mkdir(parents=True)
    (bystander / "monthly-report.md").write_text(
        "---\ndate: 2026-06-01\ntype: report\nstatus: active\n"
        "summary: x.\nlast_updated: 2026-06-01\n---\n# Overview\n",
        encoding="utf-8")
    result = run_cli(tmp_path, "validate", "--doc", "studies/monthly-report")
    assert result.returncode == 0
    assert result.stdout.strip() == coach_cli.VALIDATE_CLEAN


def test_validate_flags_generic_basename_in_period_dossier(tmp_path):
    # A dossier that declares a temporal component is one of a series; its
    # docs/ slugs carry the declared fragment so a sibling period's run.md
    # can't collide — the nudge fires at creation, before the second
    # occurrence exists.
    _mk_lifecycle_dossier(tmp_path, "2026-autumn-trainingsplan-run-focus",
                          "run.md", "swim-m.md", "run-2026-autumn.md",
                          "00-framework-2026-autumn.md", period="2026-autumn")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    lines = [l for l in r.stdout.splitlines() if "temporal fragment" in l]
    assert len(lines) == 2
    assert any(l.startswith("dossiers/active/2026-autumn-trainingsplan-run-"
                            "focus/docs/run.md:") and "'run-2026-autumn.md'" in l
               for l in lines)
    assert any("'swim-m.md'" in l and "'swim-m-2026-autumn.md'" in l
               for l in lines)


def test_declared_period_is_free_text_and_never_name_parsed(tmp_path):
    # the CLI reads the declaration verbatim: an internal time system
    # (2026-blocka) works like any battery value
    _mk_lifecycle_dossier(tmp_path, "2026-blocka-trainingsplan",
                          "base-2026.md", "base-2026-blocka.md",
                          period="2026-blocka")
    r = run_cli(tmp_path, "validate")
    lines = [l for l in r.stdout.splitlines() if "temporal fragment" in l]
    assert len(lines) == 1
    assert "'base-2026.md'" in lines[0] and "'2026-blocka'" in lines[0]


def test_fragment_check_skips_endless_and_covers_archive(tmp_path):
    # no period: means no check; archive/ is in scope, the same scope the
    # write guard blocks
    _mk_lifecycle_dossier(tmp_path, "medical-knee", "physio.md")
    _mk_lifecycle_dossier(tmp_path, "2026-summer-trainingsplan-functional",
                          "run-foot.md", group="archive/2026",
                          period="2026-summer")
    out = run_cli(tmp_path, "validate").stdout
    lines = [l for l in out.splitlines() if "temporal fragment" in l]
    assert len(lines) == 1 and "archive/2026/" in lines[0], out
    assert "physio.md" not in out


def test_legacy_null_period_passes_validate(tmp_path):
    _mk_lifecycle_dossier(tmp_path, "medical-hip", "physio-hip.md", period="null")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 0, r.stdout


def test_period_value_must_prefix_the_name(tmp_path):
    _mk_lifecycle_dossier(tmp_path, "trainingsplan-x", "plan.md",
                          period="2026-autumn")
    r = run_cli(tmp_path, "validate")
    assert "period: '2026-autumn' but the folder name doesn't lead" in r.stdout


def test_pending_write_allows_dossier_frontpage_without_period(tmp_path):
    content = ("---\ntype: reference\nstatus: active\nsummary: x.\n"
               "last_updated: 2026-06-01\n---\n# Contents\n")
    r = _pending(tmp_path, "dossiers/active/medical-knee/medical-knee.md",
                 content=content)
    assert r.returncode == 0, r.stdout


def test_period_dossier_basename_warn_rides_the_scoped_doc_check(tmp_path):
    doc = _mk_lifecycle_dossier(tmp_path, "2026-q3-trainingsplan", "run.md",
                                period="2026-q3")
    r = run_cli(tmp_path, "validate", "--doc",
                str(doc / "2026-q3-trainingsplan.md"))
    assert r.returncode == 1
    assert "temporal fragment" in r.stdout and "'run-2026-q3.md'" in r.stdout
    other = _mk_lifecycle_dossier(tmp_path, "medical-knee", "physio.md")
    r2 = run_cli(tmp_path, "validate", "--doc", str(other / "medical-knee.md"))
    assert "temporal fragment" not in r2.stdout


def test_validate_ignores_duplicate_project_file_basenames(tmp_path):
    # non-primary .md in studies/dashboards is unvalidated project material —
    # identical basenames across those folders (e.g. every scaffolded
    # dashboards/obsidian view, or a notes.md per project) never warn.
    for cat, slug in (("dashboards", "obsidian"), ("dashboards", "weekly-load"),
                      ("studies", "2606_pacing")):
        doc = tmp_path / cat / slug
        doc.mkdir(parents=True)
        (doc / f"{slug}.md").write_text(
            "---\ndate: 2026-06-01\ntype: dataview\nstatus: active\n"
            "summary: x.\nlast_updated: 2026-06-01\n---\n", encoding="utf-8")
        (doc / "notes.md").write_text("# Project notes, no frontmatter\n",
                                      encoding="utf-8")
    result = run_cli(tmp_path, "validate")
    assert result.returncode == 0, result.stdout


def test_primary_doc_discovery_is_name_match_not_literal(tmp_path):
    # a folder whose only .md is a legacy 'session.md' has NO primary doc —
    # discovery is by name-match to the folder, not by any constant filename.
    doc = tmp_path / "coaching-sessions" / "2026" / "260101-review-legacy"
    doc.mkdir(parents=True)
    (doc / "session.md").write_text(
        "---\ndate: 2026-01-01\ntype: review\nstatus: concluded\n"
        "summary: s.\n---\n# Body\n", encoding="utf-8")
    meta = coach_cli.read_doc_meta(tmp_path, doc)
    assert any("no primary doc" in e for e in meta["errors"])
    # and the CLI surfaces it as a corpus issue rather than silently skipping
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    assert "no primary doc" in r.stdout


def test_read_content_files_excludes_primary_doc():
    session = CLEAN / "coaching-sessions" / "2026" / "260610-review-swim"
    files = [e["file"] for e in coach_cli.read_content_files(session)]
    assert files == ["docs/kick-set-detail-260610.md"]  # primary doc excluded


def test_study_run_doc_is_unvalidated_project_material(tmp_path):
    # runs/run_{YYMMDD-HHMMSS}/{slug}_run_{...}.md carries no frontmatter;
    # validate never flags it (the classify test covers the write guard)
    run_doc = ("studies/2606_pacing/runs/run_260924-143012/"
               "2606_pacing_run_260924-143012.md")
    study = tmp_path / "studies" / "2606_pacing"
    (study / "runs" / "run_260924-143012").mkdir(parents=True)
    (study / "2606_pacing.md").write_text(
        "---\ndate: 2026-06-01\ntype: study\nstatus: active\nsummary: x.\n"
        "last_updated: 2026-06-01\n---\n## Runs\n"
        "- [[2606_pacing_run_260924-143012]]: first run.\n",
        encoding="utf-8")
    (tmp_path / run_doc).write_text("# Run\n\nResults.\n", encoding="utf-8")
    result = run_cli(tmp_path, "validate")
    assert result.returncode == 0, result.stdout


def test_pending_artifact_primary_doc_for_study_blocks_bad_key(tmp_path):
    # studies/dashboards primary docs carry the artifact schema at their
    # (non-year-nested) depth; a stray key blocks like any other doc row.
    doc = ("---\ndate: 2026-06-17\ntype: study\nstatus: active\n"
           "summary: a study.\npriority: high\n---\noverview\n")
    r = _pending(tmp_path, "studies/2606_pacing/2606_pacing.md", content=doc)
    assert r.returncode == 2
    assert "unknown frontmatter key 'priority'" in r.stdout
    # a non-primary .md in a study is project material — never a doc row
    r = _pending(tmp_path, "studies/2606_pacing/findings.md", content="anything")
    assert r.returncode == 0
    assert "not a doc frontmatter file" in r.stdout


def test_levenshtein():
    assert coach_cli.levenshtein("interval", "intervals") == 1
    assert coach_cli.levenshtein("pacing", "racing") == 1
    assert coach_cli.levenshtein("swim", "swim") == 0
    assert coach_cli.levenshtein("swim", "run") == 4


def test_is_adjacent_swap():
    assert coach_cli.is_adjacent_swap("review", "reveiw")   # the canonical case
    assert coach_cli.is_adjacent_swap("protocol", "portocol")
    assert not coach_cli.is_adjacent_swap("review", "review")   # identical
    assert not coach_cli.is_adjacent_swap("squat", "squad")     # substitution
    assert not coach_cli.is_adjacent_swap("zone2", "zone3")     # not a swap
    assert not coach_cli.is_adjacent_swap("abcd", "badc")       # two non-adjacent swaps
    assert not coach_cli.is_adjacent_swap("ab", "abc")          # different length


# --- digest --------------------------------------------------------------------

def test_digest_sections_and_flags():
    out = run_cli(CLEAN, "digest", "--n", "2").stdout
    headers = [
        "## Recent coaching sessions (last 2)",
        "## Pinboard (active pins)",
        "## Active dossiers",
        "## Records",
        "## Dashboards & tools",
        "## Housekeeping flags",
    ]
    positions = [out.index(h) for h in headers]
    assert positions == sorted(positions)  # sections present, in order
    # records: a count, never a list
    assert "## Records\n\n3 records on file" in out
    assert "records/20" not in out
    # the pinboard is lifecycle-aggregated, NOT recency-windowed: the
    # planning question from 2026-04-15 (well beyond the N=2 recent window)
    # still surfaces, while closed pins never do.
    pb = out[out.index("## Pinboard"):out.index("## Active dossiers")]
    assert "### Open questions" in pb
    assert "### Directives" in pb
    assert "### Learnings" in pb
    assert "Is the kick-set RPE genuinely lower, or a sensor artifact?" in pb
    assert "Will June pool availability force a schedule change?" in pb
    assert "low-HR long-run tolerance" not in pb   # resolved
    assert "Recheck ferritin" not in pb            # parked stays out
    assert "Pool-only swim constraint" not in pb   # superseded
    assert "Cap weekly run volume" not in pb       # promoted
    assert "Early-season heat exposure" not in pb  # retired
    # titles + filename only — the body is opened on demand, never injected
    assert "pins/open-questions/2026/260610-kick-set-rpe.md" in pb
    assert "Confirm on the next kick-focused session." not in pb
    # no age flags — status is the only lifecycle signal; staleness judgment
    # lives in /coach:housekeeping
    assert "⚑" not in out
    # clean workspace: no validate flags in housekeeping
    assert "- validate:" not in out


def test_digest_pinboard_threshold_warning(tmp_path):
    doc = tmp_path / "coaching-sessions" / "2026" / "260601-review-week"
    doc.mkdir(parents=True)
    (doc / f"{doc.name}.md").write_text(
        "---\ndate: 2026-06-01\ntype: review\nstatus: concluded\n"
        "summary: s.\n---\nB\n")
    pin_dir = tmp_path / "pins" / "open-questions" / "2026"
    pin_dir.mkdir(parents=True)
    for i in range(coach_cli.ACTIVE_PINS_WARN_COUNT + 1):
        (pin_dir / f"260601-q{i:02d}.md").write_text(
            f'---\ntitle: "Q{i}"\ndate: 2026-06-01\n'
            f'category: open-questions\nstatus: active\n'
            f'up: "[[260601-review-week]]"\n---\n')
    out = run_cli(tmp_path, "digest").stdout
    n = coach_cli.ACTIVE_PINS_WARN_COUNT
    assert f"⚑ pinboard holds {n + 1} active pins (> {n})" in out
    assert "/coach:housekeeping" in out
    # one under the threshold: silent
    (pin_dir / f"260601-q{n:02d}.md").unlink()
    (pin_dir / "260601-q00.md").unlink()
    out = run_cli(tmp_path, "digest").stdout
    assert "⚑ pinboard" not in out


def test_digest_capability_index():
    # dashboards and tools ride into every session via their primary-doc
    # summary; studies never do, and only active capabilities appear
    # (status implied, not rendered)
    out = run_cli(CLEAN, "digest").stdout
    cap = out[out.index("## Dashboards & tools"):out.index("## Housekeeping flags")]
    assert "dashboards/weekly-load/ — dashboard · updated 2026-06-08" in cap
    assert "Weekly load dashboard across disciplines." in cap
    assert "toolbox/ow-current-fit/" in cap
    assert "Surface-current vector fit" in cap
    assert "studies/" not in cap
    assert "retired-splits" not in cap  # status: concluded


def test_digest_includes_validate_flags():
    out = run_cli(VIOLATIONS, "digest").stdout
    assert "## Housekeeping flags" in out
    assert "- validate:" in out
    assert "missing required field 'summary'" in out


def test_digest_empty_corpus(tmp_path):
    result = run_cli(tmp_path, "digest")
    assert result.returncode == 0
    assert "No coaching-sessions exist yet" in result.stdout


def test_digest_flags_open_onboarding_session(tmp_path):
    _mk_session(tmp_path, "260601-onboarding-a", "", type_="onboarding")
    _mk_session(tmp_path, "260602-onboarding-b", "", type_="onboarding", status="active")
    flags = run_cli(tmp_path, "digest").stdout.split("## Housekeeping flags", 1)[1]
    assert ("- ⚑ coaching-sessions/2026/260602-onboarding-b/260602-onboarding-b.md "
            "is open: profile setup is unfinished") in flags
    assert "/coach:setup-profile" in flags
    assert "260601-onboarding-a.md is open" not in flags


def test_unknown_non_string_key_is_reported(tmp_path):
    doc = tmp_path / "coaching-sessions" / "2026" / "260610-review-a"
    doc.mkdir(parents=True)
    (doc / "260610-review-a.md").write_text(
        "---\ndate: 2026-06-10\ntype: review\nstatus: concluded\n"
        "summary: x.\n1: 2\nfoo: 3\n---\nbody\n", encoding="utf-8")
    result = run_cli(tmp_path, "validate")
    assert result.returncode == 1, result.stderr
    assert "unknown frontmatter key '1'" in result.stdout
    assert "unknown frontmatter key 'foo'" in result.stdout


@pytest.mark.parametrize("stamp", ["2026-06-11T10:00:00",
                                   "2026-06-11 10:00:00", "20260611"])
def test_session_timestamp_date_is_invalid_and_digest_runs(tmp_path, stamp):
    # YAML parses a timestamp to datetime; it must not reach the date sort
    for slug, when in (("260610-review-a", "2026-06-10"),
                       ("260611-review-b", stamp)):
        doc = tmp_path / "coaching-sessions" / "2026" / slug
        doc.mkdir(parents=True)
        (doc / f"{slug}.md").write_text(
            f"---\ndate: {when}\ntype: review\nstatus: concluded\n"
            "summary: x.\n---\nbody\n", encoding="utf-8")
    result = run_cli(tmp_path, "validate")
    assert result.returncode == 1
    assert any("260611-review-b" in l and "invalid date" in l
               and "expected ISO YYYY-MM-DD" in l
               for l in result.stdout.splitlines())
    for cmd in ("digest", "recent-sessions"):
        result = run_cli(tmp_path, cmd)
        assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("stamp", ["2026-06-11T10:00:00",
                                   "2026-06-11 10:00:00"])
def test_last_updated_timestamp_is_invalid_and_listings_run(tmp_path, stamp):
    # two docs per category, so the recency sort compares a timestamp
    for folder, head in (
            ("dossiers/active/260601-race-a",
             "period: null\ntype: race\nstatus: active\n"),
            ("dossiers/active/260602-race-b",
             "period: null\ntype: race\nstatus: active\n"),
            ("toolbox/pace-calc", "type: calculator\nstatus: active\n"),
            ("toolbox/zone-calc", "type: calculator\nstatus: active\n")):
        doc = tmp_path / folder
        doc.mkdir(parents=True)
        lu = stamp if folder.endswith(("-b", "zone-calc")) else "2026-06-01"
        (doc / f"{doc.name}.md").write_text(
            f"---\n{head}summary: x.\ntags: [swim]\nlast_updated: {lu}\n"
            "---\nbody\n", encoding="utf-8")
    out = run_cli(tmp_path, "validate").stdout.splitlines()
    for name in ("260602-race-b", "zone-calc"):
        assert any(name in l and "invalid last_updated" in l for l in out)
    for args in (("digest",), ("active-dossiers",), ("by-tag", "swim"),
                 ("by-type", "race"), ("by-type", "calculator")):
        result = run_cli(tmp_path, *args)
        assert result.returncode == 0, result.stderr
    # an unparsed stamp shows as written
    out = run_cli(tmp_path, "active-dossiers").stdout
    assert "260602-race-b/ — race · active · updated 2026-06-11 10:00:00" in out


# --- inbox ---------------------------------------------------------------------
# inbox/ holds what the user drops in for /coach:add. The digest flags its
# top-level entries; nothing in it is indexed or validated.

def _inbox_flags(ws):
    flags = run_cli(ws, "digest").stdout.split("## Housekeeping flags", 1)[1]
    return [line for line in flags.splitlines() if "inbox/" in line]


def test_digest_flags_inbox_items(tmp_path):
    ws = tmp_path / "ws"
    shutil.copytree(CLEAN, ws)
    assert _inbox_flags(ws) == []  # no inbox/ folder
    inbox = ws / "inbox"
    (inbox / "medical-history").mkdir(parents=True)
    for name in ("medical-history/mri-2019.pdf", "medical-history/labs.pdf",
                 ".gitkeep", ".DS_Store"):
        (inbox / name).write_text("x")
    # a folder is one item; dotfiles do not count
    assert _inbox_flags(ws) == ["- ⚑ inbox/ holds 1 item: file with /coach:add"]
    # a dropped note with broken frontmatter is counted, never validated
    (inbox / "race-notes.md").write_text("---\nstatus: bogus\n---\nx\n")
    assert _inbox_flags(ws) == ["- ⚑ inbox/ holds 2 items: file with /coach:add"]
    assert run_cli(ws, "validate").stdout.strip() == coach_cli.VALIDATE_CLEAN


def test_digest_has_no_flag_for_an_empty_inbox(tmp_path):
    ws = tmp_path / "ws"
    shutil.copytree(PLUGIN_ROOT / "templates" / "workspace", ws)
    assert (ws / "inbox" / ".gitkeep").is_file()
    assert _inbox_flags(ws) == []


# --- digest size budget -----------------------------------------------------

def test_digest_size_status_tiers():
    target = coach_cli.DIGEST_SIZE_TARGET_BYTES
    assert coach_cli.digest_size_status(target)[0] == 0
    # boundaries are inclusive of "within budget" (strictly-greater triggers)
    assert coach_cli.digest_size_status(int(target * coach_cli.DIGEST_SIZE_WARN_MULT))[0] == 0
    assert coach_cli.digest_size_status(int(target * coach_cli.DIGEST_SIZE_WARN_MULT) + 1)[0] == 1
    assert coach_cli.digest_size_status(int(target * coach_cli.DIGEST_SIZE_BLOCK_MULT))[0] == 1
    assert coach_cli.digest_size_status(int(target * coach_cli.DIGEST_SIZE_BLOCK_MULT) + 1)[0] == 2


def test_digest_size_nudge_below_budget_is_silent():
    assert coach_cli.digest_size_nudge(1024, 3, 1) == []


def test_digest_size_nudge_warn_tier_is_actionable():
    target = coach_cli.DIGEST_SIZE_TARGET_BYTES
    nudge = coach_cli.digest_size_nudge(int(target * 1.4), 5, 2)
    assert len(nudge) == 1
    line = nudge[0]
    assert line.startswith("- ⚑ digest")  # soft tier, single chevron
    assert "/coach:housekeeping" in line
    assert "5 active pins" in line
    assert "2 active dossiers" in line


def test_digest_size_nudge_strong_tier_and_pluralization():
    target = coach_cli.DIGEST_SIZE_TARGET_BYTES
    nudge = coach_cli.digest_size_nudge(int(target * 2), 1, 0)
    assert len(nudge) == 1
    line = nudge[0]
    assert line.startswith("- ⚑⚑ digest")  # strong tier, double chevron
    assert "/coach:housekeeping" in line
    assert "1 active pin ·" in line     # singular
    assert "0 active dossiers" in line  # plural for zero


def test_digest_clean_corpus_has_no_size_nudge():
    out = run_cli(CLEAN, "digest").stdout
    assert "⚑ digest" not in out
    assert "/coach:housekeeping" not in out


# --- context/ size budget ---------------------------------------------------

import json  # noqa: E402

TARGET = coach_cli.CONTEXT_SIZE_TARGET_BYTES
WARN_AT = TARGET * coach_cli.CONTEXT_SIZE_WARN_MULT
BLOCK_AT = TARGET * coach_cli.CONTEXT_SIZE_BLOCK_MULT


def test_context_size_status_thresholds_are_strict():
    ws = Path("/unused")  # projected_bytes given → workspace never read
    assert coach_cli.context_size_status(ws, projected_bytes=int(WARN_AT))[0] == 0
    assert coach_cli.context_size_status(ws, projected_bytes=int(WARN_AT) + 1)[0] == 1
    assert coach_cli.context_size_status(ws, projected_bytes=int(BLOCK_AT))[0] == 1
    assert coach_cli.context_size_status(ws, projected_bytes=int(BLOCK_AT) + 1)[0] == 2


def _ws_with_context(tmp_path, **files):
    ctx = tmp_path / "context"
    ctx.mkdir()
    for name, body in files.items():
        (ctx / name).write_text(body, encoding="utf-8")
    return tmp_path


def test_projected_bytes_write_is_full_replacement(tmp_path):
    ws = _ws_with_context(tmp_path, **{
        "profile.md": "ab",            # 2 bytes, untouched
        "current-focus.md": "x" * 100,         # replaced wholesale
    })
    ti = {"file_path": "context/current-focus.md", "content": "y" * 500}
    assert coach_cli.projected_context_bytes(ws, ti) == 2 + 500


def test_projected_bytes_edit_applies_byte_delta(tmp_path):
    ws = _ws_with_context(tmp_path, **{
        "profile.md": "ab",            # 2 bytes
        "current-focus.md": "hello world",     # 11 bytes
    })
    ti = {"file_path": "context/current-focus.md",
          "old_string": "world", "new_string": "planet earth"}  # +7 bytes
    assert coach_cli.projected_context_bytes(ws, ti) == 2 + (11 + 7)


def test_projected_bytes_edit_replace_all_counts_occurrences(tmp_path):
    ws = _ws_with_context(tmp_path, **{"current-focus.md": "a a a"})  # 3×"a"
    ti = {"file_path": "context/current-focus.md",
          "old_string": "a", "new_string": "bb", "replace_all": True}  # +1 each ×3
    assert coach_cli.projected_context_bytes(ws, ti) == 5 + 3


def test_projected_bytes_edit_nonmatching_old_string_no_change(tmp_path):
    # An Edit whose old_string is absent projects ZERO delta. The byte
    # delta is applied per actual occurrence, matching the str.replace
    # projection in _projected_file_text (a no-op when old_string is absent),
    # not blindly applied once.
    ws = _ws_with_context(tmp_path, **{"current-focus.md": "hello world"})  # 11
    ti = {"file_path": "context/current-focus.md",
          "old_string": "absent", "new_string": "much longer replacement"}
    assert coach_cli.projected_context_bytes(ws, ti) == 11


def test_projected_file_text_empty_old_string_is_noop(tmp_path):
    # An empty old_string must project as a no-op in BOTH pending paths. Python's
    # str.replace("", new, 1) would prepend new at the front, diverging from
    # projected_context_bytes (which counts zero occurrences). The schema and
    # size guards must model the same pending write identically.
    f = tmp_path / "coaching-sessions" / "2026" / "260101-review-x"
    f.mkdir(parents=True)
    sess = f / "260101-review-x.md"
    sess.write_text("hello world")
    ti = {"file_path": str(sess), "old_string": "", "new_string": "INSERTED"}
    text, is_full_write, baseline = coach_cli._projected_file_text(tmp_path, ti)
    assert text == "hello world"      # unchanged, not "INSERTEDhello world"
    assert is_full_write is False
    assert baseline == "hello world"


def test_projected_bytes_skips_non_context_and_nested(tmp_path):
    ws = _ws_with_context(tmp_path, **{"profile.md": "x"})
    assert coach_cli.projected_context_bytes(
        ws, {"file_path": "coaching-sessions/x/y/session.md", "content": "z"}) is None
    assert coach_cli.projected_context_bytes(
        ws, {"file_path": "context/sub/deep.md", "content": "z"}) is None
    assert coach_cli.projected_context_bytes(
        ws, {"file_path": "context/notes.txt", "content": "z"}) is None
    assert coach_cli.projected_context_bytes(ws, {"content": "z"}) is None


def test_projected_bytes_new_context_file_adds_to_total(tmp_path):
    ws = _ws_with_context(tmp_path, **{"profile.md": "abcde"})  # 5 bytes
    ti = {"file_path": "context/new.md", "content": "z" * 40}  # didn't exist
    assert coach_cli.projected_context_bytes(ws, ti) == 5 + 40


def test_cli_check_context_size_current_within_budget(tmp_path):
    ws = _ws_with_context(tmp_path, **{"profile.md": "small"})
    result = run_cli(ws, "check-context-size")
    assert result.returncode == 0
    assert "within budget" in result.stdout


def test_cli_check_context_size_pending_block_exit_2(tmp_path):
    ws = _ws_with_context(tmp_path, **{"profile.md": "small"})
    payload = json.dumps({"tool_input": {
        "file_path": "context/profile.md", "content": "x" * (int(BLOCK_AT) + 50)}})
    result = run_cli(ws, "check-context-size", "--pending", stdin=payload)
    assert result.returncode == 2
    assert "hard limit" in result.stdout


def test_cli_check_context_size_pending_warn_exit_1(tmp_path):
    ws = _ws_with_context(tmp_path, **{"profile.md": "small"})
    payload = json.dumps({"tool_input": {
        "file_path": "context/profile.md", "content": "x" * (int(WARN_AT) + 50)}})
    result = run_cli(ws, "check-context-size", "--pending", stdin=payload)
    assert result.returncode == 1
    assert "warn threshold" in result.stdout


def test_cli_check_context_size_pending_non_context_skips(tmp_path):
    ws = _ws_with_context(tmp_path, **{"profile.md": "small"})
    payload = json.dumps({"tool_input": {
        "file_path": "coaching-sessions/x.md", "content": "x" * 99999}})
    result = run_cli(ws, "check-context-size", "--pending", stdin=payload)
    assert result.returncode == 0
    assert "not a context/*.md write" in result.stdout


# --- pending_context_size_level: the "trapped reducing edit" fix -------------

def test_pending_context_level_over_limit_and_increasing_blocks(tmp_path):
    # already small; a full write that pushes the total past the hard limit AND
    # increases it → block (level 2).
    ws = _ws_with_context(tmp_path, **{"profile.md": "small"})
    ti = {"file_path": "context/profile.md",
          "content": "x" * (int(BLOCK_AT) + 50)}
    level, msg = coach_cli.pending_context_size_level(ws, ti)
    assert level == 2
    assert "hard limit" in msg
    assert "does not make context/ larger" not in msg


def test_pending_context_level_already_over_reducing_is_allowed(tmp_path):
    # context/ is ALREADY over the hard limit; a corrective Edit reduces the
    # total but stays over → must NOT block. Downgraded to level 1 with the
    # explanatory message so the PreToolUse guard (denies only on 2) lets it
    # through.
    over = "x" * (int(BLOCK_AT) + 5000)
    ws = _ws_with_context(tmp_path, **{"current-focus.md": over})
    # Edit that strips a big chunk but stays over the hard limit.
    trim = "x" * 1000
    ti = {"file_path": "context/current-focus.md",
          "old_string": trim, "new_string": ""}  # removes 1000 bytes
    projected = coach_cli.projected_context_bytes(ws, ti)
    assert projected > BLOCK_AT  # still over the hard limit
    level, msg = coach_cli.pending_context_size_level(ws, ti)
    assert level == 1
    assert "does not make context/ larger, so it goes through" in msg


def test_pending_context_level_no_change_is_allowed(tmp_path):
    # a write that leaves the total exactly unchanged (projected == current)
    # while over the hard limit is also allowed (the boundary of "increases").
    over = "x" * (int(BLOCK_AT) + 5000)
    ws = _ws_with_context(tmp_path, **{"current-focus.md": over})
    ti = {"file_path": "context/current-focus.md",
          "old_string": "x", "new_string": "y"}  # byte-for-byte same size
    level, msg = coach_cli.pending_context_size_level(ws, ti)
    assert level == 1
    assert "does not make context/ larger" in msg


def test_pending_context_level_within_budget_is_zero(tmp_path):
    ws = _ws_with_context(tmp_path, **{"profile.md": "small"})
    ti = {"file_path": "context/profile.md", "content": "still small"}
    assert coach_cli.pending_context_size_level(ws, ti) == (0, "")


def test_pending_context_level_non_context_write_returns_none(tmp_path):
    ws = _ws_with_context(tmp_path, **{"profile.md": "small"})
    assert coach_cli.pending_context_size_level(
        ws, {"file_path": "coaching-sessions/x/y/session.md", "content": "z"}) is None


def test_cli_check_context_size_pending_reducing_edit_not_blocked(tmp_path):
    # end-to-end: an over-limit context/ + a reducing Edit must exit 1 (the
    # PreToolUse guard denies only on 2), so the corrective edit goes through.
    over = "x" * (int(BLOCK_AT) + 5000)
    ws = _ws_with_context(tmp_path, **{"current-focus.md": over})
    payload = json.dumps({"tool_input": {
        "file_path": "context/current-focus.md",
        "old_string": "x" * 1000, "new_string": ""}})
    result = run_cli(ws, "check-context-size", "--pending", stdin=payload)
    assert result.returncode == 1
    assert "does not make context/ larger" in result.stdout


# --- validate --pending (PreToolUse closed-schema guard) ---------------------

SESSION_OK = ("---\n"
              "date: 2026-06-17\n"
              "type: review\n"
              "status: active\n"
              "summary: a clean session\n"
              "---\n"
              "body\n")


def _pending(ws, file_path, *, content=None, old=None, new=None, replace_all=False):
    ti = {"file_path": file_path}
    if content is not None:
        ti["content"] = content
    else:
        ti.update(old_string=old, new_string=new, replace_all=replace_all)
    return run_cli(ws, "validate", "--pending", stdin=json.dumps({"tool_input": ti}))


def test_pending_write_unknown_key_blocks(tmp_path):
    r = _pending(tmp_path, "coaching-sessions/2026/260617-review-x/260617-review-x.md",
                 content=SESSION_OK.replace("summary: a clean session\n",
                                            "summary: a clean session\nlast_updated: 2026-06-17\n"))
    assert r.returncode == 2
    assert "unknown frontmatter key 'last_updated'" in r.stdout
    assert "sessions are write-once" in r.stdout  # tailored hint


def test_pending_write_inventory_key_on_artifact_blocks(tmp_path):
    artifact = ("---\ndate: 2026-06-17\ntype: plan\nstatus: active\n"
                "summary: a plan\nfiles:\n  - a.md\n---\noverview\n")
    r = _pending(tmp_path, "dossiers/active/260617-plan-x/260617-plan-x.md",
                 content=artifact)
    assert r.returncode == 2
    assert "unknown frontmatter key 'files' — the folder is the list" in r.stdout


def test_pending_write_clean_session_allows(tmp_path):
    r = _pending(tmp_path, "coaching-sessions/2026/260617-review-x/260617-review-x.md",
                 content=SESSION_OK)
    assert r.returncode == 0
    assert "clean" in r.stdout


def test_pending_full_write_missing_required_blocks(tmp_path):
    no_summary = ("---\ndate: 2026-06-17\ntype: review\nstatus: active\n---\nbody\n")
    r = _pending(tmp_path, "coaching-sessions/2026/260617-review-x/260617-review-x.md",
                 content=no_summary)
    assert r.returncode == 2
    assert "missing required field 'summary'" in r.stdout


def test_pending_full_write_bad_status_blocks(tmp_path):
    bad = SESSION_OK.replace("status: active", "status: open")
    r = _pending(tmp_path, "coaching-sessions/2026/260617-review-x/260617-review-x.md", content=bad)
    assert r.returncode == 2
    assert "invalid status 'open'" in r.stdout


def test_pending_edit_introducing_unknown_key_blocks(tmp_path):
    f = tmp_path / "coaching-sessions" / "2026" / "260617-review-x" / "260617-review-x.md"
    f.parent.mkdir(parents=True)
    f.write_text(SESSION_OK, encoding="utf-8")
    r = _pending(tmp_path, str(f),
                 old="status: active\n", new="status: active\nfiles: [a.md]\n")
    assert r.returncode == 2
    assert "unknown frontmatter key 'files'" in r.stdout


def test_pending_edit_missing_required_does_not_block(tmp_path):
    # an Edit that leaves the doc missing a required field is a transient
    # authoring state — completeness is a PostToolUse nudge, not a block.
    f = tmp_path / "coaching-sessions" / "2026" / "260617-review-x" / "260617-review-x.md"
    f.parent.mkdir(parents=True)
    f.write_text("---\ndate: 2026-06-17\ntype: review\nstatus: active\n---\nold\n",
                 encoding="utf-8")
    r = _pending(tmp_path, str(f), old="old\n", new="new body\n")
    assert r.returncode == 0  # no summary, but it's an Edit -> allowed


def test_pending_edit_preexisting_unknown_key_does_not_block(tmp_path):
    # a stray key already on disk (a hand-edit, a migration leftover) must not
    # trap an unrelated body Edit — the Edit didn't introduce it, so it falls to
    # the PostToolUse nudge / digest backstop (mirrors the size guard).
    f = tmp_path / "coaching-sessions" / "2026" / "260617-review-x" / "260617-review-x.md"
    f.parent.mkdir(parents=True)
    f.write_text(SESSION_OK.replace("---\nbody\n", "foo: bar\n---\nbody\n"),
                 encoding="utf-8")
    r = _pending(tmp_path, str(f), old="body\n", new="edited body\n")
    assert r.returncode == 0  # 'foo' predates the edit -> not blocked


def test_pending_edit_preexisting_bad_status_does_not_block(tmp_path):
    f = tmp_path / "coaching-sessions" / "2026" / "260617-review-x" / "260617-review-x.md"
    f.parent.mkdir(parents=True)
    f.write_text(SESSION_OK.replace("status: active", "status: bogus"),
                 encoding="utf-8")
    r = _pending(tmp_path, str(f), old="body\n", new="edited body\n")
    assert r.returncode == 0  # bad status predates the edit -> not blocked


def test_pending_edit_new_key_blocks_despite_preexisting_violation(tmp_path):
    # suppression is scoped to inherited violations only: an Edit that ADDS a new
    # stray key still blocks, even when the file already carried a different one.
    f = tmp_path / "coaching-sessions" / "2026" / "260617-review-x" / "260617-review-x.md"
    f.parent.mkdir(parents=True)
    f.write_text(SESSION_OK.replace("---\nbody\n", "foo: bar\n---\nbody\n"),
                 encoding="utf-8")
    r = _pending(tmp_path, str(f),
                 old="status: active\n", new="status: active\nfiles: [a.md]\n")
    assert r.returncode == 2
    assert "unknown frontmatter key 'files'" in r.stdout
    assert "'foo'" not in r.stdout  # the inherited key is not re-reported


def test_pending_edit_recovery_of_broken_yaml_does_not_block(tmp_path):
    # an Edit repairing on-disk frontmatter that does not parse (unterminated
    # flow value) must not be trapped behind a closed-schema violation we can't
    # attribute to it: the baseline is unparseable, so the projected unknown key
    # is left to the PostToolUse nudge / digest backstop rather than blocked.
    f = tmp_path / "coaching-sessions" / "2026" / "260617-review-x" / "260617-review-x.md"
    f.parent.mkdir(parents=True)
    f.write_text(SESSION_OK.replace("summary: a clean session\n",
                                    "summary: a clean session\nextra: {unclosed\n"),
                 encoding="utf-8")
    r = _pending(tmp_path, str(f), old="extra: {unclosed\n", new="extra: closed\n")
    assert r.returncode == 0  # repairing broken YAML isn't trapped by 'extra'


def test_pending_content_file_unknown_key_blocks(tmp_path):
    cf = ("---\nsummary: a content file\nstatus: active\nauthor: someone\n---\nbody\n")
    r = _pending(tmp_path, "dossiers/active/260617-plan-x/docs/notes.md", content=cf)
    assert r.returncode == 2
    assert "unknown frontmatter key 'author'" in r.stdout
    assert "content frontmatter schema" in r.stdout  # generic fallback


def test_pending_session_content_clean_allows(tmp_path):
    cf = '---\nsummary: a clean sibling\nup: "[[260617-review-x]]"\n---\nbody\n'
    r = _pending(tmp_path, "coaching-sessions/2026/260617-review-x/docs/detail.md", content=cf)
    assert r.returncode == 0
    assert "clean" in r.stdout


def test_pending_dossier_docs_content_unknown_key_blocks(tmp_path):
    # docs/ content files are guarded doc rows — the closed schema blocks there
    cf = ('---\nsummary: s.\nup: "[[260617-plan-x]]"\npriority: high\n---\nbody\n')
    r = _pending(tmp_path, "dossiers/active/260617-plan-x/docs/notes.md",
                 content=cf)
    assert r.returncode == 2
    assert "unknown frontmatter key 'priority'" in r.stdout


def test_pending_session_docs_content_unknown_key_blocks(tmp_path):
    # session docs/ content files are guarded doc rows too
    cf = ("---\nsummary: s.\npriority: high\n---\nbody\n")
    r = _pending(tmp_path,
                 "coaching-sessions/2026/260617-review-x/docs/detail.md",
                 content=cf)
    assert r.returncode == 2
    assert "unknown frontmatter key 'priority'" in r.stdout
    assert "content frontmatter schema" in r.stdout


def test_pending_dossier_docs_content_related_allows(tmp_path):
    # related: is an allowed content-file key; resolution is a nudge concern
    cf = ('---\nsummary: s.\nup: "[[260617-plan-x]]"\n'
          'related:\n  - "[[some-other-doc]]"\n---\nbody\n')
    r = _pending(tmp_path, "dossiers/active/260617-plan-x/docs/notes.md",
                 content=cf)
    assert r.returncode == 0
    assert "clean" in r.stdout


def test_pending_session_content_accepts_the_content_file_keys(tmp_path):
    # session and dossier content files share one key set
    cf = ('---\nsummary: s.\nup: "[[260617-review-x]]"\ndate: 2026-06-17\n'
          'status: active\ntags: [gym]\nrelated:\n  - "[[other]]"\n'
          '---\nbody\n')
    r = _pending(tmp_path,
                 "coaching-sessions/2026/260617-review-x/docs/detail-260617.md",
                 content=cf)
    assert r.returncode == 0, r.stdout
    assert "clean" in r.stdout


def test_validate_checks_session_content_status_and_related(tmp_path):
    doc = _mk_dated_session(tmp_path, "260819-review-x")
    (doc / "docs" / "gym-260819.md").write_text(
        '---\nsummary: s.\nup: "[[260819-review-x]]"\nstatus: open\n'
        'related:\n  - "[[260819-review-x]]"\n---\nbody\n', encoding="utf-8")
    out = run_cli(tmp_path, "validate").stdout
    assert "content file 'docs/gym-260819.md': invalid status 'open'" in out
    assert "content file 'docs/gym-260819.md': related wikilink points at itself" in out


def test_by_tag_lists_session_content_files(tmp_path):
    doc = _mk_dated_session(tmp_path, "260819-review-x")
    (doc / "docs" / "gym-260819.md").write_text(
        '---\nsummary: s.\nup: "[[260819-review-x]]"\ntags: [sesstag]\n'
        '---\nbody\n', encoding="utf-8")
    out = run_cli(tmp_path, "by-tag", "sesstag").stdout
    assert "gym-260819.md" in out


# --- validate --changed-since (the Stop hook's end-of-turn check) -----------

SESSION_PATH = "coaching-sessions/2026/260617-review-x/260617-review-x.md"
TURN_START_NS = 1_000_000_000_000_000_000


def _changed(ws, files, *, before=()):
    """Write FILES (rel path -> text) with an mtime after the stamp and the
    paths in BEFORE with an mtime before it, then run validate
    --changed-since on the stamp."""
    stamp = ws.parent / f"{ws.name}-stamp"
    stamp.touch()
    os.utime(stamp, ns=(TURN_START_NS, TURN_START_NS))
    for rel, text in files.items():
        f = ws / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8")
        t = TURN_START_NS - 1 if rel in before else TURN_START_NS + 1
        os.utime(f, ns=(t, t))
    return run_cli(ws, "validate", "--changed-since", str(stamp))


def test_changed_since_blocks_unknown_key_in_changed_doc(tmp_path):
    bad = SESSION_OK.replace("status: active\n", "status: active\nfoo: 1\n")
    r = _changed(tmp_path / "ws", {SESSION_PATH: bad})
    assert r.returncode == 2
    assert f"{SESSION_PATH}: unknown frontmatter key 'foo'" in r.stdout


def test_changed_since_blocks_missing_required_like_a_full_write(tmp_path):
    no_summary = SESSION_OK.replace("summary: a clean session\n", "")
    r = _changed(tmp_path / "ws", {SESSION_PATH: no_summary})
    assert r.returncode == 2
    assert "missing required field 'summary'" in r.stdout


def test_changed_since_blocks_content_file_without_owner_up(tmp_path):
    rel = "dossiers/active/260617-plan-x/docs/notes-260617.md"
    r = _changed(tmp_path / "ws", {rel: '---\nsummary: s.\nup: "[[other]]"\n---\n'})
    assert r.returncode == 2
    assert f'{rel}: up: must name the owning doc folder' in r.stdout


LONG_SUMMARY = "s" * (coach_cli.SUMMARY_MAX_CHARS + 1)
LONG_TITLE = "t" * (coach_cli.PIN_TITLE_MAX_CHARS + 1)
OVER_BUDGET = {
    "session": (SESSION_PATH,
                SESSION_OK.replace("a clean session", LONG_SUMMARY),
                "summary exceeds budget"),
    "content": ("dossiers/active/260617-plan-x/docs/notes-260617.md",
                f'---\nsummary: {LONG_SUMMARY}\nup: "[[260617-plan-x]]"\n---\n',
                "summary exceeds budget"),
    "pin": ("pins/open-questions/2026/260617-q.md",
            f'---\ntitle: "{LONG_TITLE}"\ndate: 2026-06-17\n'
            f'category: open-questions\nstatus: active\n'
            f'up: "[[260617-review-x]]"\n---\nWatch it.\n',
            "title exceeds budget"),
}


@pytest.mark.parametrize("form", OVER_BUDGET)
def test_changed_since_blocks_budget_in_changed_file(tmp_path, form):
    rel, text, message = OVER_BUDGET[form]
    r = _changed(tmp_path / "ws", {rel: text})
    assert r.returncode == 2
    assert f"{rel}: {message}" in r.stdout


@pytest.mark.parametrize("form", OVER_BUDGET)
def test_changed_since_ignores_budget_in_unchanged_file(tmp_path, form):
    # the turn changed only a clean session; the file over budget is older
    clean = "coaching-sessions/2026/260617-planning-y/260617-planning-y.md"
    rel, text, _ = OVER_BUDGET[form]
    r = _changed(tmp_path / "ws", {clean: SESSION_OK, rel: text},
                 before={rel})
    assert r.returncode == 0, r.stdout
    assert rel not in r.stdout


@pytest.mark.parametrize("form", OVER_BUDGET)
def test_pending_write_does_not_block_on_budget(tmp_path, form):
    rel, text, _ = OVER_BUDGET[form]
    r = _pending(tmp_path, str(tmp_path / rel), content=text)
    assert r.returncode == 0, r.stdout


def test_changed_since_ignores_files_older_than_the_stamp(tmp_path):
    bad = SESSION_OK.replace("status: active\n", "status: open\n")
    r = _changed(tmp_path / "ws", {SESSION_PATH: bad}, before={SESSION_PATH})
    assert r.returncode == 0, r.stdout
    assert "clean" in r.stdout


def test_changed_since_ignores_attachments_and_other_folders(tmp_path):
    r = _changed(tmp_path / "ws", {
        "coaching-sessions/2026/260617-review-x/attachments/raw.md": "no fm",
        "studies/2606_pacing/2606_pacing.md": "no fm",
        "inbox/note.md": "no fm",
        "inbox/x/x.md": "no fm",
    })
    assert r.returncode == 0, r.stdout


def test_changed_since_blocks_changed_context_past_hard_limit(tmp_path):
    big = "x" * (int(BLOCK_AT) + 1)
    r = _changed(tmp_path / "ws", {"context/profile.md": big})
    assert r.returncode == 2
    assert "hard limit" in r.stdout


def test_changed_since_counts_unchanged_context_toward_hard_limit(tmp_path):
    # the turn changed only profile.md; notes.md, unchanged, still counts
    # toward the context/ total that the size check judges
    ws = tmp_path / "ws"
    r = _changed(ws, {"context/profile.md": "x" * (int(BLOCK_AT) // 2),
                      "context/notes.md": "x" * (int(BLOCK_AT) // 2 + 10)},
                 before={"context/notes.md"})
    assert r.returncode == 2
    assert "hard limit" in r.stdout


def test_changed_since_allows_changed_context_at_hard_limit(tmp_path):
    r = _changed(tmp_path / "ws", {"context/profile.md": "x" * int(BLOCK_AT)})
    assert r.returncode == 0, r.stdout


def test_changed_since_skips_size_for_nested_context_file(tmp_path):
    big = "x" * (int(BLOCK_AT) + 1)
    r = _changed(tmp_path / "ws", {"context/profile.md": big,
                                   "context/sub/x.md": "x"},
                 before={"context/profile.md"})
    assert r.returncode == 0, r.stdout


def test_changed_since_skips_size_when_context_did_not_change(tmp_path):
    big = "x" * (int(BLOCK_AT) + 1)
    r = _changed(tmp_path / "ws", {"context/profile.md": big, SESSION_PATH: SESSION_OK},
                 before={"context/profile.md"})
    assert r.returncode == 0, r.stdout


def test_changed_since_missing_stamp_exits_2_without_violations(tmp_path):
    r = run_cli(tmp_path, "validate", "--changed-since", str(tmp_path / "nope"))
    assert r.returncode == 2
    assert r.stdout == ""
    assert "no stamp file" in r.stderr


@pytest.mark.parametrize("options", [
    ["--doc", "x", "--pending"],
    ["--doc", "x", "--changed-since", "stamp"],
    ["--pending", "--changed-since", "stamp"],
])
def test_validate_takes_one_of_doc_pending_changed_since(tmp_path, options):
    r = run_cli(tmp_path, "validate", *options)
    assert r.returncode == 2
    assert r.stdout == ""
    assert "not allowed with argument" in r.stderr


# --- origin hint on content-file denials ------------------------------------

def test_pending_session_content_no_frontmatter_has_origin_hint(tmp_path):
    # a frontmatter-less full Write of a session sibling is denied — and the
    # message names where such a file goes (attachments/ or a record).
    r = _pending(tmp_path, "coaching-sessions/2026/260617-review-x/docs/detail.md",
                 content="# just a raw note, no frontmatter\n")
    assert r.returncode == 2
    assert ("has no leading frontmatter block — only summary-fronted .md "
            "content files belong in the folder; "
            + coach_cli._ORIGIN_HINT) in r.stdout


def test_pending_dossier_content_no_frontmatter_has_origin_hint(tmp_path):
    r = _pending(tmp_path, "dossiers/active/260617-plan-x/docs/notes.md",
                 content="raw data pull, no frontmatter\n")
    assert r.returncode == 2
    assert "has no leading frontmatter block" in r.stdout
    assert coach_cli._ORIGIN_HINT in r.stdout


def test_pending_session_md_no_frontmatter_has_no_origin_hint(tmp_path):
    # the primary doc is a structural doc, not a content file — its denials
    # must NOT carry the origin hint.
    r = _pending(tmp_path, "coaching-sessions/2026/260617-review-x/260617-review-x.md",
                 content="# raw, no frontmatter\n")
    assert r.returncode == 2
    assert "has no leading frontmatter block" in r.stdout
    assert coach_cli._ORIGIN_HINT not in r.stdout


def test_pending_non_doc_file_skips(tmp_path):
    # the hooks pass every .md outside attachments/; the CLI classifies
    for path in ("context/profile.md", "scripts/x.py", "README.md",
                 ".claude/skills/x/SKILL.md", "studies/x/findings.md",
                 "dossiers/active/260617-plan-x/attachments/chart.png",
                 "inbox/note.md", "inbox/x/x.md", "inbox/x/docs/y.md"):
        r = _pending(tmp_path, path, content="whatever")
        assert r.returncode == 0, path
        assert "not a doc frontmatter file" in r.stdout


# --- open-question staleness flag (symmetric dual of directive_flag) ---------

def test_pin_write_paths_classify_and_guard(tmp_path):
    ws = tmp_path
    (ws / "pins" / "directives" / "2026").mkdir(parents=True)
    # a pin row classifies as 'pin'
    assert coach_cli._classify_doc_file(
        ws, "pins/directives/2026/260601-x.md")[0] == "pin"
    # wrong depth / unknown category / non-md never classify
    c = lambda p: coach_cli._classify_doc_file(ws, p)[0]  # noqa: E731
    assert c("pins/directives/260601-x.md") is None
    assert c("pins/notes/2026/260601-x.md") is None
    assert c("pins/directives/2026/260601-x.txt") is None


def test_pending_pin_write_blocks_on_schema_not_on_budget(tmp_path):
    doc = tmp_path / "coaching-sessions" / "2026" / "260601-review-week"
    doc.mkdir(parents=True)
    (doc / f"{doc.name}.md").write_text(
        "---\ndate: 2026-06-01\ntype: review\nstatus: concluded\n"
        "summary: s.\n---\nB\n")
    target = str(tmp_path / "pins" / "open-questions" / "2026" /
                 "260601-q.md")
    good = ('---\ntitle: "Q?"\ndate: 2026-06-01\ncategory: open-questions\n'
            'status: active\nup: "[[260601-review-week]]"\n---\nWatch it.\n')
    r = run_cli(tmp_path, "validate", "--pending",
                stdin=json.dumps({"tool_input": {
                    "file_path": target, "content": good}}))
    assert r.returncode == 0
    # unknown key and out-of-enum status block
    bad = good.replace("status: active", "status: open").replace(
        "---\nWatch", "priority: high\n---\nWatch")
    r = run_cli(tmp_path, "validate", "--pending",
                stdin=json.dumps({"tool_input": {
                    "file_path": target, "content": bad}}))
    assert r.returncode == 2
    assert "unknown frontmatter key 'priority'" in r.stdout
    assert "invalid status 'open'" in r.stdout
    # missing up blocks a full pin Write — a pin's up: is judgment
    # completeness, not derivable like a content file's
    no_up = ('---\ntitle: "Q?"\ndate: 2026-06-01\ncategory: open-questions\n'
             'status: active\n---\n')
    r = run_cli(tmp_path, "validate", "--pending",
                stdin=json.dumps({"tool_input": {
                    "file_path": target, "content": no_up}}))
    assert r.returncode == 2
    assert "missing required field 'up'" in r.stdout
    # an oversized body is a budget — nudge-level, never a block
    long_body = good.replace("Watch it.", "w" * 700)
    r = run_cli(tmp_path, "validate", "--pending",
                stdin=json.dumps({"tool_input": {
                    "file_path": target, "content": long_body}}))
    assert r.returncode == 0


def test_validate_doc_scopes_to_one_pin(tmp_path):
    doc = tmp_path / "coaching-sessions" / "2026" / "260601-review-week"
    doc.mkdir(parents=True)
    (doc / f"{doc.name}.md").write_text(
        "---\ndate: 2026-06-01\ntype: review\nstatus: concluded\n"
        "summary: s.\n---\nB\n")
    pin_dir = tmp_path / "pins" / "learnings" / "2026"
    pin_dir.mkdir(parents=True)
    clean = pin_dir / "260601-clean.md"
    clean.write_text('---\ntitle: "Fact"\ndate: 2026-06-01\n'
                     'category: learnings\nstatus: active\n'
                     'up: "[[260601-review-week]]"\n---\n')
    dirty = pin_dir / "260602-dirty.md"
    dirty.write_text('---\ntitle: "Fact"\ndate: 2026-06-02\n'
                     'category: learnings\nstatus: open\n'
                     'up: "[[260601-review-week]]"\n---\n')
    r = run_cli(tmp_path, "validate", "--doc", str(clean))
    assert r.returncode == 0 and "validate: clean" in r.stdout
    r = run_cli(tmp_path, "validate", "--doc",
                "pins/learnings/2026/260602-dirty.md")
    assert r.returncode == 1
    assert "invalid status 'open'" in r.stdout
    assert "260601-clean" not in r.stdout  # scoped to the one pin


def test_show_renders_a_pin():
    r = run_cli(CLEAN, "show", "pins/directives/2026/260610-two-ow-sessions.md")
    assert r.returncode == 0
    out = r.stdout
    assert "## pins/directives/2026/260610-two-ow-sessions.md" in out
    assert "title: Two open-water sessions per week until race" in out
    assert "category: directives" in out
    assert "status: active" in out
    assert "up: [[260610-review-swim]]" in out
    assert "Wetsuit familiarity is the limiter." in out


def test_pins_share_the_wikilink_namespace_with_docs(tmp_path):
    doc = tmp_path / "coaching-sessions" / "2026" / "260601-review-week"
    doc.mkdir(parents=True)
    (doc / f"{doc.name}.md").write_text(
        "---\ndate: 2026-06-01\ntype: review\nstatus: concluded\n"
        "summary: s.\n---\nB\n")
    pin_dir = tmp_path / "pins" / "open-questions" / "2026"
    pin_dir.mkdir(parents=True)
    (pin_dir / "260601-q.md").write_text(
        '---\ntitle: "Q?"\ndate: 2026-06-01\ncategory: open-questions\n'
        'status: active\nup: "[[260601-review-week]]"\n---\n')
    # a pin resolves as a wikilink target…
    hits = coach_cli.resolve_wikilink(tmp_path, "260601-q")
    assert len(hits) == 1 and hits[0].name == "260601-q.md"
    # …so a session may link it via related:, validate-clean
    (doc / f"{doc.name}.md").write_text(
        "---\ndate: 2026-06-01\ntype: review\nstatus: concluded\n"
        "summary: s.\nrelated:\n  - \"[[260601-q]]\"\n---\nB\n")
    assert "validate: clean" in run_cli(tmp_path, "validate").stdout
    # a colliding doc folder is flagged as a duplicate slug
    dup = tmp_path / "dossiers" / "active" / "260601-q"
    (dup / "docs").mkdir(parents=True)
    (dup / "260601-q.md").write_text(
        "---\ntype: reference\nstatus: active\nsummary: s.\n---\n" +
        coach_cli.FRONTPAGE_BODY + "\n")
    out = run_cli(tmp_path, "validate").stdout
    assert "duplicate doc slug '260601-q'" in out


# --- write-time hook routing (the shell path filter, not just the CLI) -------
# These exercise the .sh wrappers' case-statement routing with a stub `uv` so
# they stay deterministic and offline. The filter passes every .md outside
# attachments/ to the CLI, which classifies.

PLUGIN_ROOT = TESTS_DIR.parent.parent
HOOKS_DIR = PLUGIN_ROOT / "hooks"


def _hook_workspace(tmp_path):
    ws = tmp_path / "ws"
    (ws / "context").mkdir(parents=True)
    (ws / "context" / "profile.md").write_text("# profile\n")
    # stub `uv` that always reports a blocking violation (exit 2) — lets us
    # detect whether the hook routed the path to the CLI at all.
    bindir = tmp_path / "bin"
    bindir.mkdir()
    uv = bindir / "uv"
    uv.write_text("#!/usr/bin/env bash\ncat >/dev/null\n"
                  "echo 'STUB-BLOCK: simulated schema violation'\nexit 2\n")
    uv.chmod(0o755)
    return ws, bindir


def _run_hook(hook_name, ws, bindir, file_path, cwd=None):
    payload = json.dumps({"tool_input": {"file_path": file_path,
                                         "content": "---\nsummary: x\n---\n"}})
    # CLAUDE_PROJECT_DIR is the workspace; the hook runs in CWD, the Bash
    # tool's current folder. Bash keeps an inherited PWD on startup, so set
    # it to match cwd (real sessions do too).
    cwd = cwd or ws
    env = dict(os.environ, PATH=f"{bindir}{os.pathsep}{os.environ['PATH']}",
               PWD=str(cwd), CLAUDE_PROJECT_DIR=str(ws))
    return subprocess.run(["bash", str(HOOKS_DIR / hook_name)],
                          cwd=str(cwd), input=payload,
                          capture_output=True, text=True, env=env)


# Every Write|Edit hook, a file it checks, and the CLI exit code it acts on.
WRITE_HOOK_CASES = [
    ("enforce-doc-schema.sh", "coaching-sessions/2026/260610-x/260610-x.md", 2),
    ("enforce-context-size.sh", "context/profile.md", 2),
    ("check-doc-on-write.sh", "coaching-sessions/2026/260610-x/260610-x.md", 1),
    ("check-context-size.sh", "context/profile.md", 2),
]


@pytest.mark.parametrize("hook,rel,code", WRITE_HOOK_CASES)
def test_write_hooks_stay_silent_when_uv_fails_without_output(tmp_path, hook, rel, code):
    # uv exits 2 by itself when it cannot run the CLI (missing script, an
    # unresolvable dependency offline); an exit code without printed
    # violations never denies or nudges
    ws, bindir = _hook_workspace(tmp_path)
    (bindir / "uv").write_text(f"#!/usr/bin/env bash\ncat >/dev/null\nexit {code}\n")
    r = _run_hook(hook, ws, bindir, str(ws / rel))
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == {"continue": True}


@pytest.mark.parametrize("hook,rel,code", WRITE_HOOK_CASES)
def test_write_hooks_check_after_cd_into_a_subfolder(tmp_path, hook, rel, code):
    # Claude Code runs hooks in the Bash tool's current folder; the workspace
    # comes from CLAUDE_PROJECT_DIR
    ws, bindir = _hook_workspace(tmp_path)
    (bindir / "uv").write_text("#!/usr/bin/env bash\ncat >/dev/null\n"
                               f"echo 'STUB: a violation'\nexit {code}\n")
    sub = ws / "dossiers"
    sub.mkdir()
    r = _run_hook(hook, ws, bindir, str(ws / rel), cwd=sub)
    assert r.returncode == 0, r.stderr
    assert "STUB: a violation" in r.stdout


def test_enforce_doc_schema_routes_every_md_outside_attachments():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        ws, bindir = _hook_workspace(Path(d))
        # every .md outside attachments/ reaches the CLI → the stub denies
        for p in ("coaching-sessions/2026/260610-x/docs/kick-set-detail-260610.md",
                  "coaching-sessions/2026/260610-x/260610-x.md",
                  "dashboards/weekly-load/weekly-load.md",
                  "dossiers/active/x/docs/notes.md",
                  "dossiers/archive/2026/x/docs/notes.md",
                  "pins/open-questions/2026/260610-q.md",
                  "README.md"):
            out = _run_hook("enforce-doc-schema.sh", ws, bindir, str(ws / p)).stdout
            assert '"permissionDecision": "deny"' in out, p
        # attachments and non-.md files are filtered out before the CLI → allow
        for p in ("coaching-sessions/2026/260610-x/attachments/raw.md",
                  "dossiers/active/x/attachments/pull/activities.md",
                  "toolbox/x/src/tool.py"):
            out = _run_hook("enforce-doc-schema.sh", ws, bindir, str(ws / p)).stdout
            assert '"continue": true' in out, p


def test_check_doc_on_write_routes_session_sibling():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        ws, bindir = _hook_workspace(Path(d))
        sibling = str(ws / "coaching-sessions/2026/260610-x/docs/kick-set-detail.md")
        # PostToolUse stub exits 2 → check-doc-on-write only nudges on exit 1,
        # so it stays silent here; the point is it ROUTED (didn't skip on the
        # filter). Verify routing via a stub that exits 1 with a violation.
        bad_uv = bindir / "uv"
        bad_uv.write_text("#!/usr/bin/env bash\ncat >/dev/null\n"
                          "echo 'STUB: a violation'\nexit 1\n")
        bad_uv.chmod(0o755)
        out = _run_hook("check-doc-on-write.sh", ws, bindir, sibling).stdout
        assert "STUB: a violation" in out, out
        # attachment is filtered before the CLI → silent continue
        att = str(ws / "coaching-sessions/2026/260610-x/attachments/raw.md")
        assert "STUB: a violation" not in \
            _run_hook("check-doc-on-write.sh", ws, bindir, att).stdout


# --- end-of-turn hooks (record-turn-start.sh, enforce-changed-files.sh) -----
# The same stub `uv` as the write hooks. CLAUDE_PLUGIN_DATA points the stamp
# into the test folder.


def _run_turn_hook(hook_name, ws, bindir, payload, cwd=None):
    # CLAUDE_PROJECT_DIR is the workspace; the hook runs in CWD, the Bash
    # tool's current folder
    cwd = cwd or ws
    env = dict(os.environ, PATH=f"{bindir}{os.pathsep}{os.environ['PATH']}",
               PWD=str(cwd), CLAUDE_PROJECT_DIR=str(ws),
               CLAUDE_PLUGIN_DATA=str(ws.parent / "data"))
    return subprocess.run(["bash", str(HOOKS_DIR / hook_name)],
                          cwd=str(cwd), input=json.dumps(payload),
                          capture_output=True, text=True, env=env)


def _start_turn(ws, bindir, cwd=None):
    r = _run_turn_hook("record-turn-start.sh", ws, bindir,
                       {"session_id": "s-1"}, cwd)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == {"continue": True}
    stamp = ws.parent / "data" / "turn-start" / "s-1"
    assert stamp.is_file()
    return stamp


def _write_after(ws, stamp, rel):
    f = ws / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("x")
    t = stamp.stat().st_mtime_ns + 1
    os.utime(f, ns=(t, t))


def _stop(ws, bindir, *, payload=None, cwd=None):
    r = _run_turn_hook("enforce-changed-files.sh", ws, bindir,
                       {"session_id": "s-1", **(payload or {})}, cwd)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


@pytest.fixture
def turn_ws(tmp_path):
    ws, bindir = _hook_workspace(tmp_path)
    os.utime(ws / "context" / "profile.md", ns=(1, 1))
    return ws, bindir


def test_turn_start_refreshes_the_stamp_mtime(turn_ws):
    ws, bindir = turn_ws
    stamp = _start_turn(ws, bindir)
    os.utime(stamp, ns=(1, 1))
    assert _start_turn(ws, bindir).stat().st_mtime_ns > 1


def test_stop_hook_silent_without_changed_files(turn_ws):
    ws, bindir = turn_ws
    stamp = _start_turn(ws, bindir)
    _write_after(ws, stamp, "studies/x/x.md")
    assert _stop(ws, bindir) == {"continue": True}


def test_stop_hook_blocks_once_then_warns_the_user(turn_ws):
    ws, bindir = turn_ws
    stamp = _start_turn(ws, bindir)
    _write_after(ws, stamp, "coaching-sessions/2026/260610-x/260610-x.md")
    out = _stop(ws, bindir)
    assert out["decision"] == "block"
    assert "STUB-BLOCK: simulated schema violation" in out["reason"]
    out = _stop(ws, bindir)
    assert "decision" not in out
    assert "STUB-BLOCK" in out["systemMessage"]
    # the next turn starts with a fresh chance
    stamp = _start_turn(ws, bindir)
    _write_after(ws, stamp, "context/profile.md")
    assert _stop(ws, bindir)["decision"] == "block"


def test_stop_hook_blocks_after_another_hooks_block(turn_ws):
    # stop_hook_active is also set when another Stop hook blocked
    ws, bindir = turn_ws
    stamp = _start_turn(ws, bindir)
    _write_after(ws, stamp, "pins/learnings/2026/260610-x.md")
    assert _stop(ws, bindir, payload={"stop_hook_active": True})["decision"] == "block"


def test_stop_hook_uses_the_project_dir_from_a_subfolder(turn_ws):
    ws, bindir = turn_ws
    sub = ws / "coaching-sessions" / "2026" / "260610-x"
    sub.mkdir(parents=True)
    stamp = _start_turn(ws, bindir, cwd=sub)
    _write_after(ws, stamp, "coaching-sessions/2026/260610-x/260610-x.md")
    assert _stop(ws, bindir, cwd=sub)["decision"] == "block"


def test_onboarding_turn_gets_a_stamp_before_the_workspace_exists(turn_ws):
    # /coach:onboard runs in a folder bound to the plugin and creates
    # context/profile.md in the same turn
    ws, bindir = turn_ws
    (ws / "context" / "profile.md").unlink()
    (ws / ".claude").mkdir()
    (ws / ".claude" / "settings.json").write_text(
        '{"enabledPlugins": {"coach@zato-marketplace": true}}')
    stamp = _start_turn(ws, bindir)
    _write_after(ws, stamp, "context/profile.md")
    _write_after(ws, stamp, "coaching-sessions/2026/260610-x/260610-x.md")
    assert _stop(ws, bindir)["decision"] == "block"


def test_stop_hook_silent_without_a_turn_start(turn_ws):
    ws, bindir = turn_ws
    assert _stop(ws, bindir) == {"continue": True}


def test_stop_hook_prefilter_names_the_cli_folders():
    # the find pre-filter must cover TURN_CHECK_DIRS, or a turn that changed
    # only a missing folder never starts the CLI
    hook = (HOOKS_DIR / "enforce-changed-files.sh").read_text()
    find = hook[hook.index("changed=$(find"):hook.index("-name '*.md'")]
    assert re.findall(r'\$\{WORKSPACE\}/([\w-]+)', find) == list(
        coach_cli.TURN_CHECK_DIRS)


# --- check-prerequisites.sh (the SessionStart python3/uv warning) ------------
# The hook runs on a PATH of symlinks to the few tools it uses, so a missing
# python3 or uv is simulated without touching the developer's real install.
# It must work without python3, so the test parses its JSON, not the hook.

PREREQ_TOOLS = ("awk", "bash", "basename", "dirname", "grep", "sed", "tr")


def _prereq_path(tmp_path, *extra):
    bindir = tmp_path / "prereq-bin"
    bindir.mkdir(exist_ok=True)
    for tool in PREREQ_TOOLS + extra:
        target = shutil.which(tool)
        assert target, f"{tool} not on PATH"
        if not (bindir / tool).exists():
            (bindir / tool).symlink_to(target)
    return str(bindir)


def _failing_python3(tmp_path):
    # stock macOS: /usr/bin/python3 exists but fails until the Command Line
    # Tools are installed
    bindir = tmp_path / "stub-python3"
    bindir.mkdir(exist_ok=True)
    stub = bindir / "python3"
    stub.write_text("#!/bin/sh\necho 'xcode-select: note: No developer tools were found' >&2\nexit 1\n")
    stub.chmod(0o755)
    return str(bindir)


def _run_prereq_hook(ws, path):
    return _run_session_hook("check-prerequisites.sh", ws, path=path)


def test_check_prerequisites_warns_user_and_coach_when_uv_missing(tmp_path):
    ws, _ = _hook_workspace(tmp_path)
    out = _run_prereq_hook(ws, _prereq_path(tmp_path, "python3"))
    user = out["systemMessage"]
    ctx = out["hookSpecificOutput"]["additionalContext"]
    assert "uv is not installed" in user and "astral.sh/uv/install.sh" in user
    assert "python3" not in user
    # conveys the consequence (digest + guards degrade) without naming
    # individual scripts, so it is not another list to maintain
    assert "digest" in ctx and "guard" in ctx


def test_check_prerequisites_warns_without_python3(tmp_path):
    ws, bindir = _hook_workspace(tmp_path)  # bindir carries a stub `uv`
    out = _run_prereq_hook(ws, f"{bindir}{os.pathsep}{_prereq_path(tmp_path)}")
    user = out["systemMessage"]
    ctx = out["hookSpecificOutput"]["additionalContext"]
    assert "python3 is not installed" in user and "xcode-select --install" in user
    assert "uv" not in user
    # the coach learns where the instructions it did not get are
    assert str(PLUGIN_ROOT / "agent-instructions.md") in ctx
    assert f"${{CLAUDE_PLUGIN_ROOT}} stands for {PLUGIN_ROOT}." in ctx
    assert "context/*.md" in ctx


def test_check_prerequisites_warns_when_python3_is_a_failing_stub(tmp_path):
    ws, bindir = _hook_workspace(tmp_path)
    path = os.pathsep.join([_failing_python3(tmp_path), str(bindir), _prereq_path(tmp_path)])
    assert "python3 is not installed" in _run_prereq_hook(ws, path)["systemMessage"]


PYTHON3_HOOKS = sorted(p.name for p in HOOKS_DIR.glob("*.sh")
                       if p.name not in ("lib.sh", "check-prerequisites.sh"))


@pytest.mark.parametrize("hook", PYTHON3_HOOKS)
def test_other_hooks_stay_silent_when_python3_is_a_failing_stub(tmp_path, hook):
    ws, bindir = _hook_workspace(tmp_path)
    path = os.pathsep.join([_failing_python3(tmp_path), str(bindir), _prereq_path(tmp_path)])
    payload = json.dumps({"tool_input": {"file_path": str(ws / "context" / "profile.md")}})
    # silent; the guards allow
    assert _run_session_hook(hook, ws, path=path, payload=payload) == {"continue": True}


@pytest.mark.parametrize("settings,bound", [
    (None, False),
    ('{"enabledPlugins": {}}', False),
    ('{"enabledPlugins": {"coach@zato-marketplace": false}}', False),
    ('{"enabledPlugins": {"other@market": true}}', False),
    ('{"enabledPlugins": {"coach@zato-marketplace": true}}', True),
    (json.dumps({"enabledPlugins": {"coach@zato-marketplace": True, "x@y": False}}, indent=2), True),
    ('{"enabledPlugins": {"coach@zato-marketplace":\n    true}}', True),
    ('{"other": {"coach@zato-marketplace": true}, "enabledPlugins": {}}', False),
])
def test_prerequisite_hook_and_onboarding_nudge_agree_on_bound_folder(tmp_path, settings, bound):
    # check-prerequisites.sh must work without python3; it and the onboarding
    # nudge in load-workspace-context.sh share the binding test in lib.sh.
    ws = tmp_path / "fresh"
    (ws / ".claude").mkdir(parents=True)
    if settings is not None:
        (ws / ".claude" / "settings.json").write_text(settings)
    nudged = "hookSpecificOutput" in _run_session_hook("load-workspace-context.sh", ws)
    warned = "systemMessage" in _run_prereq_hook(ws, _prereq_path(tmp_path, "python3"))  # no uv
    assert nudged == warned == bound


def test_check_prerequisites_gives_no_workspace_advice_before_onboarding(tmp_path):
    ws = tmp_path / "fresh"
    ws.mkdir()
    _bind_plugin(ws)
    out = _run_prereq_hook(ws, _prereq_path(tmp_path, "python3"))  # no uv
    ctx = out["hookSpecificOutput"]["additionalContext"]
    assert "uv is not installed" in out["systemMessage"]
    assert "coaching-sessions/" not in ctx and "/coach:onboard" not in ctx


def test_check_prerequisites_names_both_when_both_missing(tmp_path):
    ws, _ = _hook_workspace(tmp_path)
    user = _run_prereq_hook(ws, _prereq_path(tmp_path))["systemMessage"]
    assert "python3 is not installed" in user and "uv is not installed" in user


def test_check_prerequisites_warns_in_bound_folder_before_onboarding(tmp_path):
    ws = tmp_path / "fresh"
    ws.mkdir()
    _bind_plugin(ws)
    out = _run_prereq_hook(ws, _prereq_path(tmp_path))
    assert "python3 is not installed" in out["systemMessage"]
    ctx = out["hookSpecificOutput"]["additionalContext"]
    # no workspace yet: nothing to read, only the way to onboarding
    assert "/coach:onboard" in ctx and "agent-instructions.md" not in ctx


def test_check_prerequisites_silent_when_all_present(tmp_path):
    ws, bindir = _hook_workspace(tmp_path)
    path = f"{bindir}{os.pathsep}{_prereq_path(tmp_path, 'python3')}"
    assert _run_prereq_hook(ws, path) == {"continue": True}


def test_check_prerequisites_silent_outside_workspace(tmp_path):
    plain = tmp_path / "plain"
    plain.mkdir()
    assert _run_prereq_hook(plain, _prereq_path(tmp_path)) == {"continue": True}
    other = tmp_path / "other-project"
    (other / ".claude").mkdir(parents=True)
    (other / ".claude" / "settings.json").write_text('{"enabledPlugins": {}}\n')
    assert _run_prereq_hook(other, _prereq_path(tmp_path)) == {"continue": True}


def test_check_prerequisites_respects_dev_mode(tmp_path):
    ws, _ = _hook_workspace(tmp_path)
    (ws / ".coach-dev-mode").write_text("check-prerequisites.sh=false\n")
    out = _run_prereq_hook(ws, _prereq_path(tmp_path))
    # like the other SessionStart hooks, the dev-mode notice goes to the coach only
    assert "systemMessage" not in out
    ctx = out["hookSpecificOutput"]["additionalContext"]
    assert "skipped via .coach-dev-mode" in ctx and "not installed" not in ctx


# --- free-form type (sessions AND manifests) + near-dup detection ------------
# `type` is a FREE-FORM label everywhere — sessions and manifests alike. It is
# NOT a closed enum: a new kind is never blocked. Typo / near-duplicate drift is
# caught by type_violations (the tag near-dup detector) and triaged in
# /coach:housekeeping, never enforced at write time. Only `status` is an
# enforced enum (a lifecycle state machine the digest depends on).

def _session_doc(type_):
    return ("---\n"
            "date: 2026-06-17\n"
            f"type: {type_}\n"
            "status: concluded\n"
            "summary: a session.\n"
            "---\n# Body\n")


def _write_session(root, slug, type_):
    doc = root / "coaching-sessions" / "2026" / slug
    doc.mkdir(parents=True)
    (doc / f"{doc.name}.md").write_text(_session_doc(type_), encoding="utf-8")


def test_validate_allows_free_form_session_type(tmp_path):
    # a session type outside the old enum is legal — type is free-form, like a
    # manifest type, with no per-session enum check.
    _write_session(tmp_path, "260617-debrief-x", "debrief")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 0
    assert r.stdout.strip() == coach_cli.VALIDATE_CLEAN


def test_validate_allows_any_session_type(tmp_path):
    for i, t in enumerate(("review", "planning", "note", "check-in", "debrief")):
        _write_session(tmp_path, f"26061{i}-{t}-x", t)
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 0
    assert r.stdout.strip() == coach_cli.VALIDATE_CLEAN


def test_type_near_duplicate_flagged_for_sessions(tmp_path):
    # sessions now participate in near-duplicate detection too: a typo'd type
    # ('planing' vs 'planning', edit distance 1) is surfaced as a type
    # near-duplicate (not blocked — type is free-form).
    _write_session(tmp_path, "260617-planning-a", "planning")
    _write_session(tmp_path, "260618-planing-b", "planing")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    assert any("types: near-duplicate" in l and "'planning'" in l and "'planing'" in l
               for l in r.stdout.splitlines())


def test_type_near_duplicate_flagged_for_transposition(tmp_path):
    # the detector's own canonical example: a transposition typo (review/reveiw,
    # Levenshtein 2 but Damerau 1) is surfaced, not silently missed.
    _write_session(tmp_path, "260617-review-a", "review")
    _write_session(tmp_path, "260618-reveiw-b", "reveiw")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    assert any("types: near-duplicate" in l and "'review'" in l and "'reveiw'" in l
               and "transposition" in l for l in r.stdout.splitlines())


def test_type_near_duplicate_flagged_for_session_underscore_hyphen(tmp_path):
    # case/underscore-hyphen drift on a session type is flagged too
    _write_session(tmp_path, "260617-checkin-a", "check-in")
    _write_session(tmp_path, "260618-checkin-b", "check_in")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    assert any("types: near-duplicate" in l
               and "'check-in'" in l and "'check_in'" in l
               for l in r.stdout.splitlines())


def test_artifact_type_is_free_form_not_enum(tmp_path):
    # a dossier type outside the session enum is legal — artifact type is open
    _mk_artifact(tmp_path, "dossiers/active", "260617-protocol-x", type_="protocol")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 0
    assert r.stdout.strip() == coach_cli.VALIDATE_CLEAN


def test_type_near_duplicate_flagged_for_artifacts(tmp_path):
    _mk_artifact(tmp_path, "dossiers/active", "260617-protocol-a", type_="protocol")
    _mk_artifact(tmp_path, "dossiers/active", "260618-protocols-b", type_="protocols")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    assert any("types: near-duplicate" in l and "'protocol'" in l and "'protocols'" in l
               for l in r.stdout.splitlines())


def test_pending_write_free_form_session_type_allows(tmp_path):
    # session type is free-form, not enum-checked at write time — a brand-new
    # kind is never blocked (drift is caught by validate's near-dup, not here).
    r = _pending(tmp_path, "coaching-sessions/2026/260617-debrief-x/260617-debrief-x.md",
                 content=_session_doc("debrief"))
    assert r.returncode == 0
    assert "clean" in r.stdout


def test_pending_artifact_free_form_type_allows(tmp_path):
    # artifact type is not enum-checked at write time
    artifact = ("---\ntype: protocol\nstatus: active\n"
                "summary: a protocol.\nperiod: 260617\n"
                "last_updated: 2026-06-17\n---\noverview\n")
    r = _pending(tmp_path, "dossiers/active/260617-protocol-x/260617-protocol-x.md",
                 content=artifact)
    assert r.returncode == 0
    assert "clean" in r.stdout


def test_digest_does_not_nudge_on_session_type(tmp_path):
    # the 'other' escape-hatch nudge only existed because of the enum; with
    # free-form types there is no per-type digest nudge.
    _write_session(tmp_path, "260610-review-a", "review")
    _write_session(tmp_path, "260611-note-b", "note")
    _write_session(tmp_path, "260612-other-c", "other")
    hk = run_cli(tmp_path, "digest").stdout
    hk = hk[hk.index("## Housekeeping flags"):]
    assert "typed 'other'" not in hk


# --- regression: calendar-invalid date must not crash the CLI ---------------

def _write_session_raw(root, slug, body):
    doc = root / "coaching-sessions" / "2026" / slug
    doc.mkdir(parents=True)
    (doc / f"{doc.name}.md").write_text(body, encoding="utf-8")


def test_calendar_invalid_date_is_recorded_not_crash(tmp_path):
    # `date: 2026-06-31` is date-shaped but calendar-invalid (June has 30 days).
    # PyYAML's timestamp constructor raises a bare ValueError (not a YAMLError);
    # it must be caught and recorded as a parse error, never crash the command.
    _write_session_raw(tmp_path, "260631-review-badday",
                       "---\ndate: 2026-06-31\ntype: review\n"
                       "status: concluded\nsummary: s.\n---\n# Body\n")
    r = run_cli(tmp_path, "validate")
    assert "Traceback" not in r.stderr           # did not crash
    assert r.returncode == 1                       # surfaced as a violation
    assert any("unparseable YAML" in l for l in r.stdout.splitlines())


def test_calendar_invalid_date_does_not_crash_digest(tmp_path):
    # digest backs the every-session SessionStart hook — one poison date file
    # must not brick it for the whole workspace.
    _write_session_raw(tmp_path, "260631-review-badday",
                       "---\ndate: 2026-06-31\ntype: review\n"
                       "status: concluded\nsummary: s.\n---\n# Body\n")
    _write_session(tmp_path, "260610-review-ok", "review")
    r = run_cli(tmp_path, "digest")
    assert "Traceback" not in r.stderr
    assert r.returncode == 0


def test_calendar_invalid_date_in_artifact_doc_is_recorded_not_crash(tmp_path):
    doc = tmp_path / "dossiers" / "active" / "260631-race-badday"
    doc.mkdir(parents=True)
    (doc / f"{doc.name}.md").write_text(
        "---\ndate: 2026-02-30\ntype: race\nstatus: active\nsummary: x.\n"
        "---\n# Overview\n",
        encoding="utf-8")
    r = run_cli(tmp_path, "validate")
    assert "Traceback" not in r.stderr
    assert r.returncode == 1
    assert any("unparseable YAML" in l for l in r.stdout.splitlines())


# --- regression: numbered series are not near-duplicate false positives -----

def _write_session_tags(root, slug, tag):
    doc = root / "coaching-sessions" / "2026" / slug
    doc.mkdir(parents=True)
    (doc / f"{doc.name}.md").write_text(
        "---\ndate: 2026-06-17\ntype: review\nstatus: concluded\n"
        f"summary: s.\ntags: [{tag}]\n---\n# Body\n", encoding="utf-8")


def test_numbered_series_tags_not_flagged_as_near_duplicate(tmp_path):
    # zone2/zone3, week1/week2 are deliberate numbered series, not typos —
    # edit-distance 1 but differing only by a trailing digit. Must stay clean
    # so the free-form vocabulary doesn't generate perpetual digest noise.
    _write_session_tags(tmp_path, "260617-review-z2", "zone2")
    _write_session_tags(tmp_path, "260618-review-z3", "zone3")
    _write_session_tags(tmp_path, "260619-review-w1", "week1")
    _write_session_tags(tmp_path, "260620-review-w2", "week2")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 0
    assert r.stdout.strip() == coach_cli.VALIDATE_CLEAN


def test_lettered_series_tags_not_flagged_as_near_duplicate(tmp_path):
    # gym-a/gym-b is a deliberate lettered series — a separator + single
    # trailing letter is a series marker, like a trailing digit. Stay clean.
    _write_session_tags(tmp_path, "260617-review-ga", "gym-a")
    _write_session_tags(tmp_path, "260618-review-gb", "gym-b")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 0
    assert r.stdout.strip() == coach_cli.VALIDATE_CLEAN


def test_real_edit_distance_typo_still_flagged_under_digit_guard(tmp_path):
    # the guard is narrow: a one-char difference outside the trailing-digit
    # region (zone2 vs zane2 — stems 'zone'/'zane' differ) is still flagged.
    _write_session_tags(tmp_path, "260617-review-a", "zone2")
    _write_session_tags(tmp_path, "260618-review-b", "zane2")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    assert any("near-duplicate" in l for l in r.stdout.splitlines())


def test_stem_typo_with_no_series_marker_still_flagged(tmp_path):
    # the letter guard requires a separator before the trailing letter, so a
    # bare one-char word typo (squat/squad — no separator) is still flagged.
    _write_session_tags(tmp_path, "260617-review-a", "squat")
    _write_session_tags(tmp_path, "260618-review-b", "squad")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    assert any("near-duplicate" in l for l in r.stdout.splitlines())


# --- dossier lifecycle: active/ + archive/{YEAR} ----------------------------

def _mk_lifecycle_dossier(root, slug, *basenames, group="active",
                          status="active", archived=None, period=None):
    """A dossier under dossiers/<group>/<slug> (group 'active' or
    'archive/2026') with content files `basenames` in docs/. period is the
    raw YAML value for the optional `period:` key (None omits it: an endless
    dossier)."""
    doc = root / "dossiers" / group / slug
    (doc / "docs").mkdir(parents=True)
    fm = f"---\ntype: reference\nstatus: {status}\nsummary: x.\n"
    if period is not None:
        fm += f"period: {period}\n"
    fm += "last_updated: 2026-06-01\n"
    if archived:
        fm += f"archived: {archived}\n"
    (doc / f"{slug}.md").write_text(fm + "---\n" + FRONTPAGE, encoding="utf-8")
    for name in basenames:
        (doc / "docs" / name).write_text(
            f'---\nsummary: a doc.\nup: "[[{slug}]]"\n---\nbody\n',
            encoding="utf-8")
    return doc


def test_iter_doc_folders_spans_active_and_archive(tmp_path):
    # the corpus namespace spans the lifecycle boundary: archived dossiers
    # stay inside the namespace, so slug/basename collision checks and
    # wikilink resolution keep working across active/archive.
    _mk_lifecycle_dossier(tmp_path, "260601-reference-hot")
    _mk_lifecycle_dossier(tmp_path, "medical-evergreen")
    _mk_lifecycle_dossier(tmp_path, "251201-reference-cold", group="archive/2025",
                          status="concluded", archived="2026-01-15")
    names = [d.name for d in coach_cli._iter_doc_folders(tmp_path)]
    assert names == ["260601-reference-hot", "medical-evergreen",
                     "251201-reference-cold"]


def test_clean_fixture_lifecycle_layout_validates_clean():
    # fixture-clean models the lifecycle layout: a dated record and an undated
    # living doc in active/, plus a stamped closed record in archive/2026/ —
    # filed by the year its thread closed, not the 2025 date in its own name.
    r = run_cli(CLEAN, "validate")
    assert r.returncode == 0, r.stdout
    # discovery sees all three
    out = run_cli(CLEAN, "by-type", "medical").stdout
    assert "dossiers/active/medical-blutbilder/" in out
    assert "dossiers/archive/2026/251201-medical-knee/" in out


def test_active_dossiers_is_the_hot_set():
    # archived dossiers (concluded/superseded by the location rule) never
    # surface in the digest's active-dossiers index — active/ IS what the
    # session digest surfaces.
    out = run_cli(CLEAN, "active-dossiers").stdout
    assert "medical-blutbilder" in out
    assert "251201-medical-knee" not in out


def test_cooled_dossier_in_active_is_flagged(tmp_path):
    _mk_lifecycle_dossier(tmp_path, "260601-reference-x",
                          status="concluded")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    assert any("sits in active/" in l and "archive" in l
               for l in r.stdout.splitlines())


@pytest.mark.parametrize("group", ["", "2025"])
def test_dossier_outside_lifecycle_dirs_gets_one_location_message(tmp_path,
                                                                  group):
    # dossiers/foo/ and the pre-lifecycle dossiers/{YEAR}/foo/ layout: one
    # location message, no traceback, no lifecycle checks that index further.
    doc = _mk_lifecycle_dossier(tmp_path, "260601-reference-x", group=group)
    r = run_cli(tmp_path, "validate", "--doc",
                str(doc / "260601-reference-x.md"))
    assert r.returncode == 1, r.stderr
    assert "Traceback" not in r.stderr
    lines = r.stdout.splitlines()
    assert sum("sits in active/ or archive/{YEAR}/" in l for l in lines) == 1
    assert not any("archive/ holds only" in l or "status must agree" in l
                   for l in lines), r.stdout


def test_archived_stamp_in_active_is_flagged(tmp_path):
    _mk_lifecycle_dossier(tmp_path, "260601-reference-x",
                          archived="2026-06-20")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    assert any("archived: stamp but sits in active/" in l
               for l in r.stdout.splitlines())


def test_live_status_in_archive_is_flagged(tmp_path):
    _mk_lifecycle_dossier(tmp_path, "260601-reference-x", group="archive/2026",
                          status="active", archived="2026-06-20")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    assert any("location and status must agree" in l
               for l in r.stdout.splitlines())


def test_archive_missing_archived_stamp_is_flagged(tmp_path):
    _mk_lifecycle_dossier(tmp_path, "260601-reference-x", group="archive/2026",
                          status="concluded")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    assert any("without an archived: date" in l for l in r.stdout.splitlines())


def test_archive_year_comes_from_archived_stamp_not_the_name(tmp_path):
    # the destination year is the year the thread CLOSED. A record named 2026
    # that closed in 2027 files under archive/2027 — filing it by its name is
    # the violation.
    _mk_lifecycle_dossier(tmp_path, "260601-reference-x", group="archive/2026",
                          status="concluded", archived="2027-02-01")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    assert any("archive/2027/" in l and "archived: 2027-02-01" in l
               for l in r.stdout.splitlines())


def test_undated_name_archives_normally(tmp_path):
    # undated is the DEFAULT name form, not a marker of permanence: a living
    # doc closes and archives like anything else.
    _mk_lifecycle_dossier(tmp_path, "supplement-protocol", group="archive/2026",
                          status="concluded", archived="2026-06-20")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 0, r.stdout


def test_date_is_optional_on_every_artifact_primary_doc(tmp_path):
    # one rule for dossiers, studies, dashboards and tools: date: may be
    # present or absent. Sessions and pins keep it required.
    d = _mk_lifecycle_dossier(tmp_path, "260601-reference-x",
                              period="260601")
    fp = d / "260601-reference-x.md"
    fp.write_text(fp.read_text(encoding="utf-8").replace(
        "type: reference\n", "date: 2026-06-01\ntype: reference\n"),
        encoding="utf-8")
    _mk_artifact(tmp_path, "studies", "swim-pacing", type_="study")
    _mk_artifact(tmp_path, "studies", "bike-pacing", with_date=False,
                 type_="study")
    _mk_artifact(tmp_path, "dashboards", "weekly-load", type_="dashboard")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 0, r.stdout


def test_pending_write_allows_date_on_dossier_frontpage(tmp_path):
    _mk_lifecycle_dossier(tmp_path, "260601-reference-x",
                          period="260601")
    fp = (tmp_path / "dossiers" / "active" / "260601-reference-x"
          / "260601-reference-x.md")
    r = _pending(tmp_path, str(fp), content=(
        "---\ndate: 2026-06-01\ntype: reference\nstatus: active\n"
        "summary: x.\nperiod: 260601\nlast_updated: 2026-06-01\n---\n"
        + FRONTPAGE))
    assert r.returncode == 0, r.stdout


def test_dossier_content_file_keeps_its_own_date(tmp_path):
    # period: is an anchor, not a validity interval: a docs/ content file may
    # carry its own date: — even one outside the period. The basename
    # fragment names the dossier the doc belongs to; the doc's date: states
    # its own fact.
    d = _mk_lifecycle_dossier(tmp_path, "2026-autumn-trainingsplan",
                              "planning-2026-autumn.md", period="2026-autumn")
    f = d / "docs" / "planning-2026-autumn.md"
    f.write_text(f.read_text(encoding="utf-8").replace(
        "summary: a doc.\n", "summary: a doc.\ndate: 2026-08-19\n"),
        encoding="utf-8")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 0, r.stdout


def test_pending_blocks_new_content_file_without_fragment(tmp_path):
    # creation is the cheap moment — no prose links target the name yet — so
    # a NEW docs/ file whose basename lacks the declared fragment is denied.
    _mk_lifecycle_dossier(tmp_path, "2026-autumn-trainingsplan",
                          period="2026-autumn")
    fp = (tmp_path / "dossiers" / "active" / "2026-autumn-trainingsplan"
          / "docs" / "run.md")
    r = _pending(tmp_path, str(fp), content=(
        '---\nsummary: a doc.\nup: "[[2026-autumn-trainingsplan]]"\n---\nx\n'))
    assert r.returncode == 2
    assert "carries no temporal fragment" in r.stdout
    assert "'run-2026-autumn.md'" in r.stdout


def test_pending_allows_new_content_file_with_fragment(tmp_path):
    _mk_lifecycle_dossier(tmp_path, "2026-autumn-trainingsplan",
                          period="2026-autumn")
    fp = (tmp_path / "dossiers" / "active" / "2026-autumn-trainingsplan"
          / "docs" / "run-2026-autumn.md")
    r = _pending(tmp_path, str(fp), content=(
        '---\nsummary: a doc.\nup: "[[2026-autumn-trainingsplan]]"\n---\nx\n'))
    assert r.returncode == 0, r.stdout


def test_pending_existing_noncompliant_basename_stays_warn_level(tmp_path):
    # an existing file without the fragment only warns (a rename has real
    # cost once links target it): rewriting it is not blocked.
    d = _mk_lifecycle_dossier(tmp_path, "2026-autumn-trainingsplan", "run.md",
                              period="2026-autumn")
    fp = d / "docs" / "run.md"
    r = _pending(tmp_path, str(fp), content=(
        '---\nsummary: a doc.\nup: "[[2026-autumn-trainingsplan]]"\n---\ny\n'))
    assert r.returncode == 0, r.stdout


def test_pending_endless_dossier_never_blocks_creation(tmp_path):
    # an endless dossier gets no basename check — any slug is fine.
    _mk_lifecycle_dossier(tmp_path, "medical-evergreen")
    fp = (tmp_path / "dossiers" / "active" / "medical-evergreen"
          / "docs" / "longitudinal.md")
    r = _pending(tmp_path, str(fp), content=(
        '---\nsummary: a doc.\nup: "[[medical-evergreen]]"\n---\nx\n'))
    assert r.returncode == 0, r.stdout


def test_pending_blocks_new_content_file_in_archived_period_dossier(tmp_path):
    # born-cold creation mints straight into archive/ (dossiers.md, Lifecycle);
    # a NEW file there is the same cheap moment, so the basename convention
    # blocks there too — only files already on disk are settled.
    _mk_lifecycle_dossier(tmp_path, "251201-medical-acute",
                          group="archive/2025", period="'251201'")
    fp = (tmp_path / "dossiers" / "archive" / "2025" / "251201-medical-acute"
          / "docs" / "report.md")
    r = _pending(tmp_path, str(fp), content=(
        '---\nsummary: a doc.\nup: "[[251201-medical-acute]]"\n---\nx\n'))
    assert r.returncode == 2
    assert "carries no temporal fragment" in r.stdout
    assert "'report-251201.md'" in r.stdout


def _mk_dated_session(root, name, *basenames, date="2026-08-19"):
    """A concluded coaching session with optional docs/ content files
    (date=None omits the line to exercise the no-fragment path)."""
    doc = root / "coaching-sessions" / "2026" / name
    (doc / "docs").mkdir(parents=True)
    fm = "---\n" + (f"date: {date}\n" if date is not None else "")
    fm += "type: review\nstatus: concluded\nsummary: s.\n"
    (doc / f"{name}.md").write_text(fm + "---\nB\n", encoding="utf-8")
    for n in basenames:
        (doc / "docs" / n).write_text(
            f'---\nsummary: a doc.\nup: "[[{name}]]"\n---\nbody\n',
            encoding="utf-8")
    return doc


def test_validate_flags_generic_basename_in_session_docs(tmp_path):
    # same-typed sessions recur, so a generic docs/ basename is exactly the
    # name the next review wants again — the fragment is the session's date
    # (YYMMDD), derived from the declared date:, never the folder name.
    _mk_dated_session(tmp_path, "260819-review-gym",
                "gym-deep-dive.md", "gym-deep-dive-260819.md")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    lines = [l for l in r.stdout.splitlines() if "temporal fragment" in l]
    assert len(lines) == 1
    assert lines[0].startswith(
        "coaching-sessions/2026/260819-review-gym/docs/gym-deep-dive.md:")
    assert "'gym-deep-dive-260819.md'" in lines[0]


def test_session_docs_with_fragment_validate_clean(tmp_path):
    _mk_dated_session(tmp_path, "260819-review-gym", "gym-deep-dive-260819.md")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 0, r.stdout


def test_pending_blocks_new_session_doc_without_fragment(tmp_path):
    _mk_dated_session(tmp_path, "260819-review-gym")
    fp = (tmp_path / "coaching-sessions" / "2026" / "260819-review-gym"
          / "docs" / "gym-deep-dive.md")
    r = _pending(tmp_path, str(fp), content=(
        '---\nsummary: a doc.\nup: "[[260819-review-gym]]"\n---\nx\n'))
    assert r.returncode == 2
    assert "carries no temporal fragment" in r.stdout
    assert "'gym-deep-dive-260819.md'" in r.stdout


def test_pending_allows_new_session_doc_with_fragment(tmp_path):
    _mk_dated_session(tmp_path, "260819-review-gym")
    fp = (tmp_path / "coaching-sessions" / "2026" / "260819-review-gym"
          / "docs" / "gym-deep-dive-260819.md")
    r = _pending(tmp_path, str(fp), content=(
        '---\nsummary: a doc.\nup: "[[260819-review-gym]]"\n---\nx\n'))
    assert r.returncode == 0, r.stdout


def test_pending_existing_session_doc_stays_warn_level(tmp_path):
    # an existing file without the fragment only warns: rewriting it is not
    # blocked.
    d = _mk_dated_session(tmp_path, "260819-review-gym", "gym-deep-dive.md")
    fp = d / "docs" / "gym-deep-dive.md"
    r = _pending(tmp_path, str(fp), content=(
        '---\nsummary: a doc.\nup: "[[260819-review-gym]]"\n---\ny\n'))
    assert r.returncode == 0, r.stdout


def test_pending_undated_session_never_blocks_creation(tmp_path):
    # no readable date: on the primary → no fragment → no block (the missing
    # required field is its own violation, owned by the session schema).
    _mk_dated_session(tmp_path, "260819-review-gym", date=None)
    fp = (tmp_path / "coaching-sessions" / "2026" / "260819-review-gym"
          / "docs" / "gym-deep-dive.md")
    r = _pending(tmp_path, str(fp), content=(
        '---\nsummary: a doc.\nup: "[[260819-review-gym]]"\n---\nx\n'))
    assert r.returncode == 0, r.stdout


def test_non_year_dir_under_archive_is_flagged(tmp_path):
    _mk_lifecycle_dossier(tmp_path, "260601-reference-x", group="archive/misc",
                          status="concluded", archived="2026-06-20")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    assert any("archive/ holds only {YEAR} folders" in l
               for l in r.stdout.splitlines())




def _mk_artifact(root, category, slug, *, with_date=True, type_="reference"):
    doc = root / category / slug
    doc.mkdir(parents=True)
    fm = "---\n" + ("date: 2026-06-01\n" if with_date else "")
    fm += f"type: {type_}\nstatus: active\nsummary: x.\n"
    fm += "last_updated: 2026-06-01\n"
    fm += "---\n"
    # dossier frontpages carry the fixed body; a project's body is its
    # documentation (free-form)
    body = FRONTPAGE if category.startswith("dossiers") else "# Overview\n"
    (doc / f"{slug}.md").write_text(fm + body, encoding="utf-8")
    return doc


def test_artifacts_need_no_date(tmp_path):
    _mk_artifact(tmp_path, "dossiers/active", "supplement-protocol",
                 with_date=False)
    _mk_artifact(tmp_path, "studies", "swim-pacing", with_date=False,
                 type_="study")
    _mk_artifact(tmp_path, "dashboards", "weekly-load", with_date=False,
                 type_="dashboard")
    _mk_artifact(tmp_path, "toolbox", "ow-current-fit", with_date=False,
                 type_="tool")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 0, r.stdout


@pytest.mark.parametrize("category,type_", [("studies", "study"),
                                            ("dashboards", "dashboard")])
def test_pending_write_does_not_block_undated_artifact(tmp_path, category,
                                                       type_):
    fp = tmp_path / category / "x-y" / "x-y.md"
    payload = {"tool_input": {"file_path": str(fp), "content":
               f"---\ntype: {type_}\nstatus: active\nsummary: x.\n"
               "last_updated: 2026-06-01\n---\n# x\n"}}
    r = run_cli(tmp_path, "validate", "--pending", stdin=json.dumps(payload))
    assert r.returncode == 0, r.stdout


def test_pending_write_blocks_undated_session(tmp_path):
    fp = (tmp_path / "coaching-sessions" / "2026" / "260601-review-x"
          / "260601-review-x.md")
    payload = {"tool_input": {"file_path": str(fp), "content":
               "---\ntype: review\nstatus: active\nsummary: x.\n---\n# x\n"}}
    r = run_cli(tmp_path, "validate", "--pending", stdin=json.dumps(payload))
    assert r.returncode == 2
    assert "missing required field 'date'" in r.stdout


def test_invalid_archived_date_is_flagged(tmp_path):
    _mk_lifecycle_dossier(tmp_path, "260601-reference-x", group="archive/2026",
                          status="concluded", archived="soonish")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    assert any("invalid archived 'soonish'" in l for l in r.stdout.splitlines())


def test_archived_key_allowed_on_dossier_blocked_elsewhere(tmp_path):
    # archived: is part of the dossier primary-doc dialect only — on a study,
    # dashboard, or session primary it is an unknown key and write-blocks.
    ok = ("---\ntype: reference\nstatus: concluded\n"
          "summary: x.\nperiod: 260617\nlast_updated: 2026-06-20\n"
          "archived: 2026-06-20\n---\n# Overview\n")
    r = _pending(tmp_path, "dossiers/archive/2026/260617-reference-x/260617-reference-x.md",
                 content=ok)
    assert r.returncode == 0, r.stdout
    r = _pending(tmp_path, "studies/swim-pacing/swim-pacing.md", content=ok)
    assert r.returncode == 2
    assert "archived is a dossier lifecycle field" in r.stdout
    session = ("---\ndate: 2026-06-17\ntype: review\nstatus: concluded\n"
               "summary: x.\narchived: 2026-06-20\n---\n# Body\n")
    r = _pending(tmp_path, "coaching-sessions/2026/260617-review-x/260617-review-x.md",
                 content=session)
    assert r.returncode == 2
    assert "archived is a dossier lifecycle field" in r.stdout


def test_duplicate_slug_across_lifecycle_boundary(tmp_path):
    # archived dossiers stay in the namespace: a new active dossier reusing an
    # archived dossier's name is a duplicate slug — corpus-wide, and in the
    # scoped form the write-time nudge hook runs.
    _mk_lifecycle_dossier(tmp_path, "260601-reference-x", group="archive/2026",
                          status="concluded", archived="2026-06-20")
    _mk_lifecycle_dossier(tmp_path, "260601-reference-x")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    assert any("duplicate doc slug '260601-reference-x'" in l
               for l in r.stdout.splitlines())
    r = run_cli(tmp_path, "validate",
                "--doc", "dossiers/active/260601-reference-x")
    assert r.returncode == 1
    assert any("duplicate doc slug" in l for l in r.stdout.splitlines())


# --- the archive op ----------------------------------------------------------

def test_archive_moves_and_stamps(tmp_path):
    doc = _mk_lifecycle_dossier(tmp_path, "260601-reference-x")
    r = run_cli(tmp_path, "archive", "dossiers/active/260601-reference-x",
                "--on", "2026-07-20")
    assert r.returncode == 0, r.stderr
    assert not doc.exists()
    dest = tmp_path / "dossiers" / "archive" / "2026" / "260601-reference-x"
    meta = coach_cli.read_doc_meta(tmp_path, dest)
    assert meta["status"] == "concluded"
    assert meta["archived"].isoformat() == "2026-07-20"
    # the archived state satisfies every location rule
    assert run_cli(tmp_path, "validate").returncode == 0


def test_archive_body_and_untouched_keys_survive(tmp_path):
    doc = _mk_lifecycle_dossier(tmp_path, "260601-reference-x")
    primary = doc / "260601-reference-x.md"
    before = primary.read_text(encoding="utf-8")
    run_cli(tmp_path, "archive", "dossiers/active/260601-reference-x",
            "--on", "2026-07-20")
    dest = tmp_path / "dossiers" / "archive" / "2026" / "260601-reference-x"
    after = (dest / "260601-reference-x.md").read_text(encoding="utf-8")
    # line-level stamp: only status changed + archived appended; everything
    # else byte-identical (no YAML re-serialization)
    assert after == before.replace("status: active\n",
                                   "status: concluded\n")\
        .replace("last_updated: 2026-06-01\n",
                 "last_updated: 2026-06-01\narchived: 2026-07-20\n")


def test_archive_superseded_status_is_preserved(tmp_path):
    _mk_lifecycle_dossier(tmp_path, "260601-reference-x",
                          status="superseded")
    run_cli(tmp_path, "archive", "dossiers/active/260601-reference-x",
            "--on", "2026-07-20")
    dest = tmp_path / "dossiers" / "archive" / "2026" / "260601-reference-x"
    assert coach_cli.read_doc_meta(tmp_path, dest)["status"] == "superseded"


def test_archive_accepts_undated_name(tmp_path):
    # no refusal path for undated names any more: every dossier can close.
    _mk_lifecycle_dossier(tmp_path, "supplement-protocol")
    r = run_cli(tmp_path, "archive", "dossiers/active/supplement-protocol",
                "--on", "2026-06-20")
    assert r.returncode == 0, r.stderr
    moved = tmp_path / "dossiers/archive/2026/supplement-protocol"
    assert moved.is_dir()
    assert run_cli(tmp_path, "validate").returncode == 0


def test_archive_on_date_picks_the_destination_year(tmp_path):
    # --on is how you file a thread under the year it was actually live: a
    # 2027 archival of a 2026 block plan lands in archive/2026.
    _mk_lifecycle_dossier(tmp_path, "trainingsplan-2026-summer")
    r = run_cli(tmp_path, "archive", "dossiers/active/trainingsplan-2026-summer",
                "--on", "2026-12-31")
    assert r.returncode == 0, r.stderr
    assert (tmp_path / "dossiers/archive/2026/trainingsplan-2026-summer").is_dir()
    assert run_cli(tmp_path, "validate").returncode == 0


def test_archive_refuses_already_archived(tmp_path):
    _mk_lifecycle_dossier(tmp_path, "260601-reference-x", group="archive/2026",
                          status="concluded", archived="2026-06-20")
    r = run_cli(tmp_path, "archive", "dossiers/archive/2026/260601-reference-x")
    assert r.returncode == 1
    assert "already archived" in r.stderr


def test_archive_refuses_non_dossier(tmp_path):
    doc = tmp_path / "studies" / "swim-pacing"
    doc.mkdir(parents=True)
    (doc / "swim-pacing.md").write_text(
        "---\ndate: 2026-06-01\ntype: study\nstatus: active\nsummary: x.\n"
        "---\n# Overview\n", encoding="utf-8")
    r = run_cli(tmp_path, "archive", "studies/swim-pacing")
    assert r.returncode == 1
    assert "not a dossier" in r.stderr


def test_archive_refuses_existing_destination(tmp_path):
    _mk_lifecycle_dossier(tmp_path, "260601-reference-x")
    _mk_lifecycle_dossier(tmp_path, "260601-reference-x", group="archive/2026",
                          status="concluded", archived="2026-06-20")
    r = run_cli(tmp_path, "archive", "dossiers/active/260601-reference-x",
                "--on", "2026-07-20")
    assert r.returncode == 1
    assert "destination already exists" in r.stderr
    # nothing moved, nothing stamped
    src = tmp_path / "dossiers" / "active" / "260601-reference-x"
    assert coach_cli.read_doc_meta(tmp_path, src)["archived"] is None




def test_archive_invalid_on_date(tmp_path):
    _mk_lifecycle_dossier(tmp_path, "260601-reference-x")
    r = run_cli(tmp_path, "archive", "dossiers/active/260601-reference-x",
                "--on", "someday")
    assert r.returncode == 1
    assert r.stderr == (
        "archive: invalid --on date 'someday' (expected ISO YYYY-MM-DD)\n")


def test_archive_rolls_back_stamp_when_move_fails(tmp_path, monkeypatch):
    # A failed rename (permissions, cross-device link, race on the dest) must
    # not strand an archived:-stamped, concluded dossier in active/. The op
    # restores the primary doc's exact original bytes and drops the
    # archive/{year}/ dir it just created, so it's all-or-nothing in-process.
    doc = _mk_lifecycle_dossier(tmp_path, "260601-reference-x")
    primary = doc / "260601-reference-x.md"
    before = primary.read_bytes()

    def boom(self, *args, **kwargs):
        raise OSError("simulated cross-device move failure")
    monkeypatch.setattr(coach_cli.Path, "rename", boom)

    rc = coach_cli.cmd_archive(str(tmp_path),
                               "dossiers/active/260601-reference-x",
                               "2026-07-20")
    assert rc == 1
    # stamp rolled back to the exact pre-archive bytes
    assert primary.read_bytes() == before
    # nothing stranded in archive/, and the year dir we created is gone
    assert not (tmp_path / "dossiers/archive/2026").exists()
    # and the workspace still validates clean (no location ⇔ status drift)
    monkeypatch.undo()
    assert run_cli(tmp_path, "validate").returncode == 0


def test_archive_move_failure_keeps_existing_year_dir(tmp_path, monkeypatch):
    # Rollback must only remove the archive/{year}/ dir when THIS call created
    # it — a pre-existing year dir holding other archived dossiers stays put.
    _mk_lifecycle_dossier(tmp_path, "251201-medical-knee", group="archive/2026",
                          status="concluded", archived="2026-12-01")
    _mk_lifecycle_dossier(tmp_path, "260601-reference-x")

    def boom(self, *args, **kwargs):
        raise OSError("simulated move failure")
    monkeypatch.setattr(coach_cli.Path, "rename", boom)

    rc = coach_cli.cmd_archive(str(tmp_path),
                               "dossiers/active/260601-reference-x",
                               "2026-07-20")
    assert rc == 1
    # the pre-existing sibling and its year dir are untouched
    assert (tmp_path / "dossiers/archive/2026/251201-medical-knee").is_dir()


# --- literal doc-path references in prose ------------------------------------

def _mk_session(root, slug, body, type_="review", status="concluded"):
    doc = root / "coaching-sessions" / "2026" / slug
    doc.mkdir(parents=True)
    (doc / f"{slug}.md").write_text(
        f"---\ndate: 2026-06-01\ntype: {type_}\nstatus: {status}\n"
        "summary: x.\n---\n" + body, encoding="utf-8")
    return doc


def test_literal_path_in_context_warns_with_wikilink_hint(tmp_path):
    _mk_dossier(tmp_path, "260601-reference-x")
    (tmp_path / "context").mkdir()
    (tmp_path / "context" / "profile.md").write_text(
        "See dossiers/2026/260601-reference-x for details.\n", encoding="utf-8")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    line = next(l for l in r.stdout.splitlines() if "literal doc path" in l)
    assert line.startswith("context/profile.md:")
    assert "[[260601-reference-x]]" in line


def test_stale_literal_path_still_warns_via_slug(tmp_path):
    # the reference points at active/ but the dossier lives elsewhere — the
    # exact failure literal paths produce after archival; the slug segment
    # still identifies the doc, so the warn (and the fix) still lands.
    _mk_dossier(tmp_path, "260601-reference-x")
    _mk_session(tmp_path, "260610-review-swim",
                "Filed under dossiers/active/260601-reference-x today.\n")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    assert any("literal doc path" in l and "[[260601-reference-x]]" in l
               for l in r.stdout.splitlines())


def test_literal_path_inside_code_fence_is_exempt(tmp_path):
    _mk_dossier(tmp_path, "260601-reference-x")
    _mk_session(tmp_path, "260610-review-swim",
                "Archived it:\n\n```bash\ncoach archive "
                "dossiers/2026/260601-reference-x\n```\n")
    r = run_cli(tmp_path, "validate")
    assert "literal doc path" not in r.stdout


def test_literal_path_to_content_file_warns(tmp_path):
    _mk_dossier(tmp_path, "260601-reference-x",
                '---\nsummary: a note.\nup: "[[260601-reference-x]]"\n---\nbody\n')
    _mk_session(tmp_path, "260610-review-swim",
                "Details in dossiers/2026/260601-reference-x/docs/notes.md.\n")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    assert any("literal doc path" in l for l in r.stdout.splitlines())


def test_category_path_without_doc_slug_is_clean(tmp_path):
    # structural prose about locations ("dossiers/active/ is the hot set",
    # placeholder grammars) references no doc — never warns.
    _mk_dossier(tmp_path, "260601-reference-x")
    _mk_session(tmp_path, "260610-review-swim",
                "New dossiers land in dossiers/active/{name}/ by default.\n")
    r = run_cli(tmp_path, "validate")
    assert "literal doc path" not in r.stdout


def test_relative_literal_path_still_warns(tmp_path):
    # ./ and ../ forms are literal references too — the relative markdown
    # link is exactly the form that 404s silently after an archival move.
    _mk_dossier(tmp_path, "260601-reference-x")
    _mk_session(tmp_path, "260610-review-swim",
                "See [the plan](../../dossiers/active/260601-reference-x) "
                "and ./dossiers/active/260601-reference-x too.\n")
    r = run_cli(tmp_path, "validate")
    lines = [l for l in r.stdout.splitlines() if "literal doc path" in l]
    assert len(lines) == 2
    assert all("[[260601-reference-x]]" in l for l in lines)


def test_category_dir_inside_longer_path_is_not_a_doc_reference(tmp_path):
    # a path into plugin material (zato-coach-plugin/templates/...) contains
    # a category dir mid-path; the path names a file outside the corpus, so
    # it never warns — even when its leaf matches an indexed doc slug.
    _mk_artifact(tmp_path, "dashboards", "obsidian", type_="dashboard")
    _mk_session(tmp_path, "260610-review-swim",
                "Views seeded from zato-coach-plugin/templates/workspace/"
                "dashboards/obsidian/obsidian.md at onboarding.\n")
    r = run_cli(tmp_path, "validate")
    assert "literal doc path" not in r.stdout


def test_literal_path_to_non_md_file_is_not_a_doc_reference(tmp_path):
    # a dashboard primary doc naming its own index.html (or any path whose
    # leaf has a non-.md extension) references a file, not a doc — no
    # wikilink could stand in for it, so it never warns
    d = tmp_path / "dashboards" / "weekly-load"
    d.mkdir(parents=True)
    (d / "weekly-load.md").write_text(
        "---\ntype: dashboard\nstatus: active\nsummary: x.\n"
        "last_updated: 2026-06-01\n---\n"
        "Open dashboards/weekly-load/index.html in a browser; data in "
        "dashboards/weekly-load/data/load.csv.\n", encoding="utf-8")
    _mk_dossier(tmp_path, "260601-reference-x")
    _mk_session(tmp_path, "260610-review-swim",
                "Chart: dossiers/2026/260601-reference-x/attachments/load.png; "
                "see also dossiers/2026/260601-reference-x.\n")
    r = run_cli(tmp_path, "validate")
    lines = [l for l in r.stdout.splitlines() if "literal doc path" in l]
    assert len(lines) == 1                      # only the bare doc path
    assert "'dossiers/2026/260601-reference-x'" in lines[0]


def test_literal_path_warn_rides_the_scoped_doc_check(tmp_path):
    # check-doc-on-write runs validate --doc on just-written docs; the warn
    # must appear there (scoped to this doc's files), so the writing session
    # swaps in the wikilink while it still has the context.
    _mk_dossier(tmp_path, "260601-reference-x")
    s = _mk_session(tmp_path, "260610-review-swim",
                    "See dossiers/2026/260601-reference-x.\n")
    r = run_cli(tmp_path, "validate", "--doc",
                str(s / "260610-review-swim.md"))
    assert r.returncode == 1
    assert "literal doc path" in r.stdout
    # ...and stays out of a different doc's scoped check
    other = _mk_dossier(tmp_path, "260602-reference-y")
    r2 = run_cli(tmp_path, "validate", "--doc",
                 str(other / "260602-reference-y.md"))
    assert "literal doc path" not in r2.stdout


def _mk_prose_pin(root, stem, body):
    f = root / "pins" / "directives" / "2026" / f"{stem}.md"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(
        '---\ntitle: t.\ndate: 2026-06-10\nstatus: active\n'
        'up: "[[260610-review-swim]]"\n---\n' + body, encoding="utf-8")
    return f


def test_literal_path_in_pin_body_warns(tmp_path):
    # pin bodies are prose surfaces like any other — the one dialect applies
    _mk_dossier(tmp_path, "260601-reference-x")
    _mk_session(tmp_path, "260610-review-swim", "ok\n")
    _mk_prose_pin(tmp_path, "260610-cap",
                  "Per dossiers/2026/260601-reference-x, cap stays.\n")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    line = next(l for l in r.stdout.splitlines() if "literal doc path" in l)
    assert line.startswith("pins/directives/2026/260610-cap.md:")
    assert "[[260601-reference-x]]" in line


def test_literal_pin_path_warns_with_stem_hint(tmp_path):
    # pins are wikilink targets too (shared namespace): a literal pins/ path
    # in a doc body warns and names the stem as the fix
    _mk_session(tmp_path, "260610-review-swim", "ok\n")
    _mk_prose_pin(tmp_path, "260610-cap", "Cap at 6h/wk.\n")
    _mk_session(tmp_path, "260611-review-run",
                "Per pins/directives/2026/260610-cap.md the cap holds.\n")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    assert any("literal doc path" in l and "[[260610-cap]]" in l
               for l in r.stdout.splitlines())


def test_literal_path_warn_rides_the_scoped_pin_check(tmp_path):
    # check-doc-on-write covers pin writes; the warn must surface on the
    # pin-scoped validate --doc form as well
    _mk_dossier(tmp_path, "260601-reference-x")
    _mk_session(tmp_path, "260610-review-swim", "ok\n")
    pin = _mk_prose_pin(tmp_path, "260610-cap",
                        "See dossiers/2026/260601-reference-x.\n")
    r = run_cli(tmp_path, "validate", "--doc", str(pin))
    assert r.returncode == 1
    assert "literal doc path" in r.stdout
    # ...and stays out of another pin's scoped check
    clean = _mk_prose_pin(tmp_path, "260611-clean", "No paths here.\n")
    r2 = run_cli(tmp_path, "validate", "--doc", str(clean))
    assert "literal doc path" not in r2.stdout


# --- load-workspace-context.sh ------------------------------------------------
# The always-loaded set is the plugin's agent-instructions.md followed by
# every context/*.md. In a folder the plugin is bound to that holds no
# workspace yet, the hook nudges /coach:onboard instead.

def _run_session_hook(hook_name, ws, path=None, payload="{}", hooks_dir=HOOKS_DIR):
    env = dict(os.environ, PWD=str(ws), CLAUDE_PROJECT_DIR=str(ws))
    if path is not None:
        env["PATH"] = path
    r = subprocess.run([shutil.which("bash"), str(hooks_dir / hook_name)],
                       cwd=str(ws), input=payload,
                       capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def _bind_plugin(ws):
    (ws / ".claude").mkdir(parents=True, exist_ok=True)
    (ws / ".claude" / "settings.json").write_text(
        '{"enabledPlugins": {"coach@zato-marketplace": true}}\n')


def test_load_workspace_context_injects_instructions_then_context(tmp_path):
    ws = tmp_path / "ws"
    shutil.copytree(PLUGIN_ROOT / "templates" / "workspace", ws)
    assert not (ws / "CLAUDE.md").exists()
    ctx = _run_session_hook("load-workspace-context.sh", ws)["hookSpecificOutput"]["additionalContext"]
    instructions = (PLUGIN_ROOT / "agent-instructions.md").read_text()
    assert ctx.startswith(instructions.replace("${CLAUDE_PLUGIN_ROOT}", str(PLUGIN_ROOT)))
    assert f'uv run "{PLUGIN_ROOT}/scripts/coach_cli.py" --workspace .' in ctx
    assert "${CLAUDE_PLUGIN_ROOT}" not in ctx
    context_files = sorted(p.name for p in (ws / "context").glob("*.md"))
    assert context_files
    for name in context_files:
        assert ctx.index("# Coach Instructions") < ctx.index(f"## context/{name}")


def test_onboarding_nudge_when_plugin_bound_and_no_workspace(tmp_path):
    ws = tmp_path / "fresh"
    ws.mkdir()
    _bind_plugin(ws)
    ctx = _run_session_hook("load-workspace-context.sh", ws)["hookSpecificOutput"]["additionalContext"]
    assert "/coach:onboard" in ctx
    assert "# Coach Instructions" not in ctx and "## context/" not in ctx


def test_onboarding_nudge_respects_dev_mode(tmp_path):
    ws = tmp_path / "fresh"
    ws.mkdir()
    _bind_plugin(ws)
    (ws / ".coach-dev-mode").write_text("load-workspace-context.sh=false\n")
    ctx = _run_session_hook("load-workspace-context.sh", ws)["hookSpecificOutput"]["additionalContext"]
    assert "skipped via .coach-dev-mode" in ctx and "/coach:onboard" not in ctx


def test_onboarding_nudge_gone_once_profile_exists(tmp_path):
    ws, _ = _hook_workspace(tmp_path)
    _bind_plugin(ws)
    ctx = _run_session_hook("load-workspace-context.sh", ws)["hookSpecificOutput"]["additionalContext"]
    assert "No coaching workspace here yet" not in ctx and "## context/profile.md" in ctx


# --- A1: one required-key check --------------------------------------------

@pytest.mark.parametrize("category,type_", [("studies", "study"),
                                            ("dashboards", "dashboard"),
                                            ("toolbox", "tool"),
                                            ("dossiers/active", "reference")])
def test_last_updated_is_required_on_every_artifact_primary_doc(
        tmp_path, category, type_):
    doc = _mk_artifact(tmp_path, category, "x-y", type_=type_)
    fp = doc / "x-y.md"
    text = fp.read_text(encoding="utf-8").replace(
        "last_updated: 2026-06-01\n", "")
    fp.write_text(text, encoding="utf-8")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    assert "missing required field 'last_updated'" in r.stdout
    pend = _pending(tmp_path, str(fp), content=text)
    assert pend.returncode == 2
    assert "missing required field 'last_updated'" in pend.stdout


def test_missing_required_treats_whitespace_as_missing():
    data = {"date": "2026-06-01", "type": "review", "status": "active",
            "summary": "   \n"}
    out = coach_cli.schema_violations("session", data, "")
    assert out == ["missing required field 'summary'"]


def test_show_renders_primary_doc_related_list():
    # the session links forward to the dossier it produced
    out = run_cli(CLEAN, "show",
                  "coaching-sessions/2026/260415-planning-spring/").stdout
    assert "- [[260330-race-starnberger-see]]" in out


# --- unreadable files, archive target, category, session pin tables ----------

BAD_UTF8 = b"---\nsummary: caf\xe9\n---\nbody \xff\n"


def _ws_with_bad_files(tmp_path):
    """A copy of the clean fixture with one non-UTF-8 file per kind (session
    primary, dossier content file, pin, context file) and one pin path that
    is a directory, so reading it raises OSError."""
    ws = tmp_path / "ws"
    shutil.copytree(CLEAN, ws)
    bad_session = ws / "coaching-sessions" / "2026" / "260620-review-bad"
    bad_session.mkdir()
    (bad_session / "260620-review-bad.md").write_bytes(BAD_UTF8)
    dossier_docs = ws / "dossiers" / "active" / "medical-blutbilder" / "docs"
    dossier_docs.mkdir(exist_ok=True)
    (dossier_docs / "bad-note.md").write_bytes(BAD_UTF8)
    (ws / "pins" / "learnings" / "2026" / "260620-bad-pin.md").write_bytes(BAD_UTF8)
    (ws / "pins" / "learnings" / "2026" / "260620-dir-pin.md").mkdir()
    (ws / "context" / "bad.md").write_bytes(BAD_UTF8)
    return ws


def test_unreadable_files_are_violations_not_crashes(tmp_path):
    ws = _ws_with_bad_files(tmp_path)
    r = run_cli(ws, "validate")
    assert "Traceback" not in r.stderr, r.stderr
    assert r.returncode == 1
    out = r.stdout
    for name in ("260620-review-bad.md", "bad-note.md", "260620-bad-pin.md",
                 "context/bad.md"):
        assert any(name in l and "is not valid UTF-8" in l
                   for l in out.splitlines()), (name, out)
    assert any("260620-dir-pin.md" in l and "cannot read" in l
               for l in out.splitlines()), out
    assert "context/bad.md is not valid UTF-8 (byte " in out


def test_unreadable_files_leave_digest_and_listings_running(tmp_path):
    ws = _ws_with_bad_files(tmp_path)
    digest = run_cli(ws, "digest")
    assert digest.returncode == 0, digest.stderr
    assert "260610-review-swim" in digest.stdout
    assert "260330-race-starnberger-see" in digest.stdout
    assert "is not valid UTF-8" in digest.stdout
    for args in (["recent-sessions"], ["pins", "--status", "all"], ["tags"],
                 ["active-dossiers"], ["by-tag", "swim"],
                 ["show", "dossiers/active/medical-blutbilder"]):
        r = run_cli(ws, *args)
        assert "Traceback" not in r.stderr, (args, r.stderr)
        assert r.returncode == 0, (args, r.stderr)


def test_unreadable_files_in_scoped_and_pending_checks(tmp_path):
    ws = _ws_with_bad_files(tmp_path)
    session = "coaching-sessions/2026/260620-review-bad/260620-review-bad.md"
    for args in (["validate", "--doc", session],
                 ["validate", "--doc", "pins/learnings/2026/260620-bad-pin.md"],
                 ["show", session]):
        r = run_cli(ws, *args)
        assert "Traceback" not in r.stderr, (args, r.stderr)
        assert "is not valid UTF-8" in r.stdout + r.stderr, args
    pend = _pending(ws, session, old="body", new="text")
    assert "Traceback" not in pend.stderr
    assert pend.returncode == 0
    ti = {"file_path": "context/bad.md", "old_string": "body",
          "new_string": "text"}
    size = run_cli(ws, "check-context-size", "--pending",
                   stdin=json.dumps({"tool_input": ti}))
    assert "Traceback" not in size.stderr
    assert size.returncode == 0


def test_archive_refuses_unreadable_primary(tmp_path):
    doc = _mk_lifecycle_dossier(tmp_path, "260601-reference-x")
    (doc / "260601-reference-x.md").write_bytes(BAD_UTF8)
    r = run_cli(tmp_path, "archive", "dossiers/active/260601-reference-x")
    assert "Traceback" not in r.stderr
    assert r.returncode == 1
    assert "is not valid UTF-8" in r.stderr
    assert doc.exists()


def test_archive_folder_note_on_active_does_not_move_the_group(tmp_path):
    # An Obsidian folder note dossiers/active/active.md makes active/ look
    # like a doc folder; archive must never move the whole group.
    _mk_lifecycle_dossier(tmp_path, "260601-reference-x")
    note = tmp_path / "dossiers" / "active" / "active.md"
    note.write_text("---\nstatus: active\n---\n", encoding="utf-8")
    r = run_cli(tmp_path, "archive", "dossiers/active/active.md")
    assert r.returncode == 2
    assert "not a doc path" in r.stderr
    assert (tmp_path / "dossiers" / "active" / "260601-reference-x").is_dir()
    assert note.is_file()
    assert not (tmp_path / "dossiers" / "archive").exists()
    r = run_cli(tmp_path, "show", "dossiers/active/active.md")
    assert r.returncode == 1
    assert "not a doc path" in r.stderr
    r = run_cli(tmp_path, "validate", "--doc", "dossiers/active/active.md")
    assert r.returncode == 2
    assert "not a doc path" in r.stderr


@pytest.mark.parametrize("rel", [".", "coaching-sessions", "coaching-sessions/2026",
                                 "dossiers", "dossiers/active",
                                 "dossiers/archive", "dossiers/archive/2026",
                                 "studies"])
def test_folder_note_on_layout_dir_is_not_a_doc(tmp_path, rel):
    layout = tmp_path / rel
    layout.mkdir(parents=True, exist_ok=True)
    (layout / f"{layout.name}.md").write_text("---\nstatus: active\n---\n")
    assert coach_cli.resolve_doc_folder(tmp_path, rel) is None


def test_folder_note_on_workspace_root_is_not_a_doc(tmp_path):
    (tmp_path / f"{tmp_path.name}.md").write_text("notes\n")
    (tmp_path / "dossiers" / "active" / "foo").mkdir(parents=True)
    r = run_cli(tmp_path, "archive", "dossiers/active/foo/")
    assert r.returncode == 2
    assert "not a doc path" in r.stderr
    assert (tmp_path / "dossiers" / "active" / "foo").is_dir()
    r = run_cli(tmp_path, "validate", "--doc", ".")
    assert r.returncode == 2
    assert "Traceback" not in r.stderr


@pytest.mark.parametrize("sub", ["docs", "data"])
def test_folder_note_in_a_doc_subfolder_resolves_to_the_doc(tmp_path, sub):
    doc = _mk_lifecycle_dossier(tmp_path, "260601-reference-x")
    (doc / sub).mkdir(exist_ok=True)
    note = f"dossiers/active/260601-reference-x/{sub}/{sub}.md"
    (tmp_path / note).write_text("---\nsummary: a note.\n---\n")
    assert coach_cli.resolve_doc_folder(tmp_path, note) == doc.resolve()
    r = run_cli(tmp_path, "show", note)
    assert r.returncode == 0, r.stderr
    assert "dossiers/active/260601-reference-x/" in r.stdout
    r = run_cli(tmp_path, "archive", note, "--on", "2026-07-20")
    assert r.returncode == 0, r.stderr
    dest = tmp_path / "dossiers" / "archive" / "2026" / "260601-reference-x"
    assert (dest / sub / f"{sub}.md").is_file()
    assert not doc.exists()


def test_study_subfolder_note_resolves_to_the_study(tmp_path):
    study = _mk_artifact(tmp_path, "studies", "2606_pacing")
    (study / "data").mkdir()
    (study / "data" / "data.md").write_text("notes\n")
    assert coach_cli.resolve_doc_folder(
        tmp_path, "studies/2606_pacing/data/data.md") == study.resolve()


@pytest.mark.parametrize("group", ["", "2025"])
def test_misplaced_dossier_still_resolves(tmp_path, group):
    doc = _mk_lifecycle_dossier(tmp_path, "260601-reference-x", group=group)
    assert coach_cli.resolve_doc_folder(
        tmp_path, str(doc / "260601-reference-x.md")) == doc.resolve()


@pytest.mark.parametrize("rel", ["dossiers/archive/260601-y",
                                 "coaching-sessions/260601-review-x",
                                 "studies/2026/2606_x"])
def test_doc_at_wrong_depth_still_resolves(tmp_path, rel):
    # validate --doc must reach a misplaced doc so it can report it; exit 2
    # (not a doc path) would make the write-time hook stay silent
    doc = tmp_path / rel
    doc.mkdir(parents=True)
    (doc / f"{doc.name}.md").write_text(
        "---\ntype: reference\nstatus: active\nsummary: x.\n---\n")
    path = f"{rel}/{doc.name}.md"
    assert coach_cli.resolve_doc_folder(tmp_path, path) == doc.resolve()
    r = run_cli(tmp_path, "validate", "--doc", path)
    assert r.returncode != 2, r.stderr
    assert "not a doc path" not in r.stderr


def test_validate_doc_reports_archived_dossier_without_year(tmp_path):
    _mk_lifecycle_dossier(tmp_path, "260601-y", group="archive",
                          status="concluded", archived="2026-06-02")
    r = run_cli(tmp_path, "validate", "--doc",
                "dossiers/archive/260601-y/260601-y.md")
    assert r.returncode == 1
    assert "archive/ holds only {YEAR} folders" in r.stdout


def test_read_doc_meta_keeps_category_of_symlinked_dossier(tmp_path):
    ws = tmp_path / "ws"
    real = _mk_lifecycle_dossier(tmp_path / "elsewhere", "260601-reference-x")
    link = ws / "dossiers" / "active" / "260601-reference-x"
    link.parent.mkdir(parents=True)
    link.symlink_to(real, target_is_directory=True)
    meta = coach_cli.read_doc_meta(ws, link)
    assert (meta["category"], meta["form"], meta["path"]) == (
        "dossiers", "dossier", "dossiers/active/260601-reference-x/")
    assert "260601-reference-x" in run_cli(ws, "active-dossiers").stdout


def test_archive_moves_a_misplaced_dossier(tmp_path):
    _mk_lifecycle_dossier(tmp_path, "260601-reference-x", group="")
    r = run_cli(tmp_path, "archive", "dossiers/260601-reference-x",
                "--on", "2026-07-20")
    assert r.returncode == 0, r.stderr
    assert (tmp_path / "dossiers" / "archive" / "2026"
            / "260601-reference-x").is_dir()


def test_archive_dossier_named_like_its_group_moves_only_itself(tmp_path):
    _mk_lifecycle_dossier(tmp_path, "260601-reference-x")
    _mk_lifecycle_dossier(tmp_path, "active")
    r = run_cli(tmp_path, "archive", "dossiers/active/active/active.md",
                "--on", "2026-07-20")
    assert r.returncode == 0, r.stderr
    assert (tmp_path / "dossiers" / "archive" / "2026" / "active"
            / "active.md").is_file()
    assert (tmp_path / "dossiers" / "active" / "260601-reference-x").is_dir()


def test_read_doc_meta_category_from_workspace_relative_path(tmp_path):
    ws = tmp_path / "dossiers" / "my-workspace"
    study = _mk_artifact(ws, "studies", "dossiers")
    dossier = _mk_artifact(ws, "dossiers/active", "studies")
    session = ws / "coaching-sessions" / "2026" / "260601-review-x"
    session.mkdir(parents=True)
    s_meta = coach_cli.read_doc_meta(ws, session)
    assert (s_meta["category"], s_meta["path"]) == (
        "coaching-sessions", "coaching-sessions/2026/260601-review-x/")
    meta = coach_cli.read_doc_meta(ws, study)
    assert (meta["category"], meta["form"], meta["path"]) == (
        "studies", "artifact", "studies/dossiers/")
    meta = coach_cli.read_doc_meta(ws, dossier)
    assert (meta["category"], meta["form"], meta["path"]) == (
        "dossiers", "dossier", "dossiers/active/studies/")
    out = run_cli(ws, "active-dossiers").stdout
    assert "studies" in out and "studies/dossiers" not in out


SESSION_TEMPLATE = TESTS_DIR.parent.parent / "templates" / "session-template.md"
DATAVIEWJS_BLOCK = re.compile(r"```dataviewjs\n(.*?)\n```", re.S)

# A minimal stand-in for the Dataview API: frontmatter links are Link
# objects with a .path (the resolved file path, or the bare target when
# unresolved); a list of links is an array of them.
DV_MOCK = r'''
const link = path => ({path});
const pins = [
  {file: {name: "p-own", link: "p-own"}, up: link("coaching-sessions/2026/260818-review/260818-review.md")},
  {file: {name: "p-longer", link: "p-longer"}, up: link("coaching-sessions/2026/260818-review-long/260818-review-long.md")},
  {file: {name: "p-unresolved", link: "p-unresolved"}, up: link("260818-review")},
  {file: {name: "p-flip", link: "p-flip"}, up: link("260801-plan"),
   related: [link("260818-review-long"), link("coaching-sessions/2026/260818-review/260818-review.md")]},
  {file: {name: "p-flip-longer", link: "p-flip-longer"}, up: link("260801-plan"),
   related: [link("260818-review-long")]},
  {file: {name: "p-none", link: "p-none"}},
];
const wrap = a => Object.assign(a, {
  where: f => wrap(a.filter(f)),
  sort: k => wrap([...a].sort((x, y) => k(x) < k(y) ? -1 : 1)),
});
const tables = {};
let header = null;
const dv = {
  current: () => ({file: {name: "260818-review"}}),
  pages: () => wrap([...pins]),
  array: v => Array.isArray(v) ? v : [v],
  header: (_, h) => { header = h; },
  table: (_, rows) => { tables[header] = rows.map(r => r[0]); },
};
'''


def test_session_pin_tables_match_by_exact_link(tmp_path):
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    blocks = DATAVIEWJS_BLOCK.findall(SESSION_TEMPLATE.read_text())
    assert len(blocks) == 2
    script = DV_MOCK + "".join(f"{{\n{b}\n}}\n" for b in blocks)
    script += "console.log(JSON.stringify(tables));\n"
    js = tmp_path / "blocks.js"
    js.write_text(script, encoding="utf-8")
    r = subprocess.run([node, str(js)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == {
        "Pins minted here": ["p-own", "p-unresolved"],
        "Pins flipped here": ["p-flip"],
    }


PLUGIN_ROOT_TOKEN = re.compile(r"\$\{CLAUDE_PLUGIN_ROOT\}|<plugin root>")
CLI_CALL = re.compile(rf'uv run "(?:{PLUGIN_ROOT_TOKEN.pattern})/scripts/coach_cli\.py"'
                      r'(?:[^`\n]*\\\n)*[^`\n]*')


def test_cli_allow_rule_matches_every_coach_cli_call():
    template = json.loads((PLUGIN_ROOT / "templates" / "workspace" / ".claude"
                           / "settings.json").read_text())
    [rule] = [r for r in template["permissions"]["allow"] if "coach_cli.py" in r]
    glob = re.fullmatch(r"Bash\((.*)\)", rule).group(1)
    pattern = re.compile("".join(".*" if c == "*" else re.escape(c) for c in glob), re.S)
    sources = [PLUGIN_ROOT / "agent-instructions.md",
               *(PLUGIN_ROOT / "skills").glob("**/*.md"),
               *(PLUGIN_ROOT / "templates").glob("*.md")]
    calls = [PLUGIN_ROOT_TOKEN.sub("/home/a user/.claude/plugins/coach", call)
             for src in sources for call in CLI_CALL.findall(src.read_text())]
    assert len(calls) >= 6 and any("\\\n" in call for call in calls)
    for call in calls:
        assert pattern.fullmatch(call), call
    assert not pattern.fullmatch('uv run "/x/other.py"')


TEMPLATE_VERSION = int((PLUGIN_ROOT / "templates" / "workspace" / ".workspace-version")
                       .read_text().strip())


def test_every_workspace_version_above_1_has_one_migration():
    # A new workspace starts at the template version. Each bump to version N
    # ships one guide NNN_*.md, so the guides are exactly 002 to the target.
    numbers = sorted(int(p.name[:3]) for p in
                     (PLUGIN_ROOT / "migrations").glob("[0-9][0-9][0-9]_*.md"))
    assert numbers == list(range(2, TEMPLATE_VERSION + 1))


def _versioned_workspace(tmp_path, version):
    ws = tmp_path / "ws"
    (ws / "context").mkdir(parents=True)
    (ws / "context" / "profile.md").write_text("# profile\n")
    (ws / ".workspace-version").write_text(f"{version}\n")
    return ws


def _plugin_copy(tmp_path, target, guides):
    """A plugin root with the real hooks, template version `target` and empty
    migration guides named `guides`."""
    plugin = tmp_path / "plugin"
    shutil.copytree(HOOKS_DIR, plugin / "hooks")
    (plugin / "templates" / "workspace").mkdir(parents=True)
    (plugin / "templates" / "workspace" / ".workspace-version").write_text(f"{target}\n")
    (plugin / "migrations").mkdir()
    for name in guides:
        (plugin / "migrations" / name).write_text("# Migration\n")
    return plugin


def test_workspace_version_hook_is_silent_at_the_template_version(tmp_path):
    ws = _versioned_workspace(tmp_path, TEMPLATE_VERSION)
    assert _run_session_hook("check-workspace-version.sh", ws) == {"continue": True}


def test_workspace_version_hook_warns_when_the_workspace_is_ahead(tmp_path):
    ws = _versioned_workspace(tmp_path, TEMPLATE_VERSION + 1)
    ctx = _run_session_hook("check-workspace-version.sh", ws)[
        "hookSpecificOutput"]["additionalContext"]
    assert "ahead of the installed plugin" in ctx
    assert "claude plugin update coach@zato-marketplace" in ctx


def test_workspace_version_hook_warns_when_the_version_file_is_missing(tmp_path):
    ws = _versioned_workspace(tmp_path, TEMPLATE_VERSION)
    (ws / ".workspace-version").unlink()
    ctx = _run_session_hook("check-workspace-version.sh", ws)[
        "hookSpecificOutput"]["additionalContext"]
    assert "cannot be determined" in ctx and "Version 1 is the first" in ctx


def test_workspace_version_hook_reports_no_guide_below_version_1(tmp_path):
    plugin = _plugin_copy(tmp_path, 1, [])
    ws = _versioned_workspace(tmp_path, 0)
    ctx = _run_session_hook("check-workspace-version.sh", ws,
                            hooks_dir=plugin / "hooks")["hookSpecificOutput"]["additionalContext"]
    assert "No migration files were found" in ctx


def test_workspace_version_hook_lists_the_pending_guides_in_order(tmp_path):
    plugin = _plugin_copy(tmp_path, 3, ["003_b.md", "002_a.md"])
    ws = _versioned_workspace(tmp_path, 1)
    ctx = _run_session_hook("check-workspace-version.sh", ws,
                            hooks_dir=plugin / "hooks")["hookSpecificOutput"]["additionalContext"]
    assert "migration required" in ctx and "Gap detected" not in ctx
    assert ctx.index("v2 → ") < ctx.index("v3 → ")
    assert str(plugin / "migrations" / "002_a.md") in ctx


def test_workspace_version_hook_flags_a_missing_guide(tmp_path):
    plugin = _plugin_copy(tmp_path, 3, ["003_b.md"])
    ws = _versioned_workspace(tmp_path, 1)
    ctx = _run_session_hook("check-workspace-version.sh", ws,
                            hooks_dir=plugin / "hooks")["hookSpecificOutput"]["additionalContext"]
    assert "Gap detected" in ctx and "version(s) 2 " in ctx


# --- records -------------------------------------------------------------------
# A record is an input from the user or a third party: the sidecar
# records/{YYYY}/{YYMMDD}-{slug}.md, a flat file, and the record's files under
# the same name. Rules: references/records.md.

RECORD_OK = ("---\n"
             "date: 2026-04-01\n"
             "source: Clinic, Dr. X\n"
             "summary: A letter.\n"
             "---\n\n"
             "# Letter\n")
YEAR = "records/2026"
RECORD = "260401-letter-clinic"
SIDECAR = f"{YEAR}/{RECORD}.md"
WITH_STATUS = RECORD_OK.replace("---\n\n", "status: active\n---\n\n")
SWIM_RECORD = "records/2026/260226-swim-coach-crawl-analysis"


def _mk_record(root, text=RECORD_OK, rel=SIDECAR, files=()):
    """Write the sidecar REL, and FILES as paths relative to its year
    folder; a name that ends with "/" is an empty folder. Returns the
    sidecar."""
    sidecar = root / rel
    sidecar.parent.mkdir(parents=True, exist_ok=True)
    sidecar.write_text(text)
    for name in files:
        f = sidecar.parent / name
        if name.endswith("/"):
            f.mkdir(parents=True)
            continue
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("no frontmatter\n")
    return sidecar


def _mk_pin(root, stem, on, up):
    """Write a valid directive pin. Returns its workspace-relative path."""
    rel = f"pins/directives/{on[:4]}/{stem}.md"
    (root / rel).parent.mkdir(parents=True, exist_ok=True)
    (root / rel).write_text(
        f"---\ntitle: Cap.\ndate: {on}\ncategory: directives\n"
        f'status: active\nup: "[[{up}]]"\n---\n')
    return rel


def test_records_lists_newest_first():
    out = run_cli(CLEAN, "records").stdout
    assert "## Records (3)" in out
    rows = [l for l in out.splitlines() if l.startswith("- ")]
    assert rows == [
        "- records/2026/260401-letter-back-clinic.md — 2026-04-01 · "
        "Back clinic, Dr. Sample; typed from the paper letter",
        "- records/2026/260226-swim-coach-crawl-analysis.md — 2026-02-26 · "
        "Swim coach A. Example, video analysis",
        "- records/2025/250402-mrt-lws-report.md — 2025-04-02 · "
        "Radiology practice, Dr. Example",
    ]
    assert "  Lumbar spine MRI." in out  # the summary line


def test_records_and_digest_without_records(tmp_path):
    assert run_cli(tmp_path, "records").stdout == "## Records (0)\n\nnone\n"
    _mk_review_session(tmp_path / "coaching-sessions" / "2026" / "260601-review-week")
    assert "## Records\n\n0 records on file" in run_cli(tmp_path, "digest").stdout


def test_show_record():
    out = run_cli(CLEAN, "show", "records/2025/250402-mrt-lws-report.md").stdout
    assert out.startswith("## records/2025/250402-mrt-lws-report.md\n\n"
                          "date: 2025-04-02\n"
                          "source: Radiology practice, Dr. Example\n"
                          "summary: Lumbar spine MRI.")
    # one file sits next to the sidecar
    assert "### Files\n\n- 250402-mrt-lws-report.pdf\n" in out
    for absent in ("type:", "status:", "### Contents", "### Attachments"):
        assert absent not in out
    # several files sit in the file folder
    out = run_cli(CLEAN, "show", f"{SWIM_RECORD}.md").stdout
    folder = Path(SWIM_RECORD).name
    assert (f"### Files\n\n- {folder}/260226-stroke-chart.png\n"
            f"- {folder}/260226-video-notes.pdf\n") in out
    out = run_cli(CLEAN, "show", "records/2026/260401-letter-back-clinic.md").stdout
    assert "### Files\n\nnone\n" in out


@pytest.mark.parametrize("path, sidecar", [
    ("records/2025/250402-mrt-lws-report.pdf",
     "records/2025/250402-mrt-lws-report.md"),
    (SWIM_RECORD, f"{SWIM_RECORD}.md"),
    (f"{SWIM_RECORD}/260226-video-notes.pdf", f"{SWIM_RECORD}.md"),
])
def test_record_file_and_folder_paths_resolve_to_the_sidecar(path, sidecar):
    assert run_cli(CLEAN, "show", path).stdout.startswith(f"## {sidecar}\n")
    assert run_cli(CLEAN, "validate", "--doc", path).returncode == 0


@pytest.mark.parametrize("text, expected", [
    (RECORD_OK.replace("source: Clinic, Dr. X\n", ""),
     "missing required field 'source'"),
    (WITH_STATUS, "unknown frontmatter key 'status'"),
])
def test_validate_record_schema(tmp_path, text, expected):
    _mk_record(tmp_path, text)
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    assert f"{SIDECAR}: {expected}" in r.stdout


@pytest.mark.parametrize("files, names", [
    ((f"{RECORD}.pdf", f"{RECORD}/260401-plan.pdf"),
     f"{RECORD}/, {RECORD}.pdf"),
    ((f"{RECORD}.pdf", f"{RECORD}.jpg"), f"{RECORD}.jpg, {RECORD}.pdf"),
    # an empty file folder counts as a form
    ((f"{RECORD}.pdf", f"{RECORD}/"), f"{RECORD}/, {RECORD}.pdf"),
])
def test_record_keeps_its_files_in_one_form(tmp_path, files, names):
    _mk_record(tmp_path, files=files)
    # the full run, and the write nudge on the sidecar
    for scope in ([], ["--doc", SIDECAR]):
        r = run_cli(tmp_path, "validate", *scope)
        assert r.returncode == 1
        assert r.stdout.splitlines() == [
            f"{SIDECAR}: several files next to the sidecar ({names}): a "
            "record keeps one file as {stem}.{ext}, or all files in the "
            "file folder {stem}/"]


def test_empty_file_folder_lists_no_files(tmp_path):
    _mk_record(tmp_path, files=(f"{RECORD}/",))
    assert run_cli(tmp_path, "validate").returncode == 0
    assert "### Files\n\nnone\n" in run_cli(tmp_path, "show", SIDECAR).stdout


@pytest.mark.parametrize("file, orphan, stem", [
    # a misnamed original
    ("260401-letterclinic.pdf", "260401-letterclinic.pdf",
     "260401-letterclinic"),
    ("260402-scans/260402-page-1.png", "260402-scans/", "260402-scans"),
    # a folder that holds a file with its own name is not a record
    ("260402-letter/260402-letter.md", "260402-letter/", "260402-letter"),
])
def test_record_file_without_a_sidecar_is_an_orphan(tmp_path, file, orphan, stem):
    _mk_record(tmp_path, files=(file, ".DS_Store"))  # a dotfile is no orphan
    # the full run, the write nudge on the record next to it, and the
    # orphan's own path
    for scope in ([], ["--doc", SIDECAR], ["--doc", f"{YEAR}/{file}"]):
        r = run_cli(tmp_path, "validate", *scope)
        assert r.returncode == 1
        assert r.stdout.splitlines() == [
            f"{YEAR}/: orphan '{orphan}': no sidecar {stem}.md next to it; a "
            "record's file or file folder carries the name of its sidecar"]
    # the orphan is no doc
    r = run_cli(tmp_path, "show", f"{YEAR}/{file}")
    assert r.returncode == 1 and "not a doc path" in r.stderr
    assert "## Records (1)" in run_cli(tmp_path, "records").stdout


def test_file_in_the_file_folder_does_not_take_the_record_name(tmp_path):
    _mk_record(tmp_path, files=(f"{RECORD}/{RECORD}.md",
                                f"{RECORD}/260401-letter.pdf"))
    r = run_cli(tmp_path, "validate", "--doc", SIDECAR)
    assert r.returncode == 1
    assert r.stdout.splitlines() == [
        f"{YEAR}/{RECORD}/{RECORD}.md: a file in the file folder carries "
        f"the record's name, so [[{RECORD}]] is ambiguous in Obsidian; give "
        "the file a slug of its own"]


@pytest.mark.parametrize("file", ["{stem}.pdf", "{stem}/260401-scan.pdf"])
def test_record_stem_with_a_dot(tmp_path, file):
    stem = "260401-dr.smith-letter"
    sidecar, file = f"{YEAR}/{stem}.md", file.format(stem=stem)
    _mk_record(tmp_path, rel=sidecar, files=(file,))
    assert run_cli(tmp_path, "validate").returncode == 0
    for path in (sidecar, f"{YEAR}/{file}"):
        out = run_cli(tmp_path, "show", path).stdout
        assert out.startswith(f"## {sidecar}\n")
        assert f"### Files\n\n- {file}\n" in out


def test_records_root_holds_year_folders_only(tmp_path):
    _mk_record(tmp_path, rel=f"records/{RECORD}.md")
    _mk_record(tmp_path, rel="records/misc/260401-other.md")
    out = run_cli(tmp_path, "validate").stdout
    for name in (f"{RECORD}.md", "misc"):
        assert (f"records/: stray entry '{name}': records are filed as "
                "{YYYY}/{YYMMDD}-{slug}.md under the year of their date:"
                ) in out.splitlines()


@pytest.mark.parametrize("rel, expected", [
    (f"records/2025/{RECORD}.md",
     "filed under records/2025/ but date: 2026-04-01; records are filed "
     "under the year of their date:"),
    (f"{YEAR}/260402-letter-clinic.md",
     "filename dates it 2026-04-02 but date: says 2026-04-01; the name and "
     "the field hold the same date."),
    (f"{YEAR}/letter-clinic.md",
     "record filename must be {YYMMDD}-{slug}.md, the prefix matching date:"),
])
def test_record_name_and_year_agree_with_date(tmp_path, rel, expected):
    _mk_record(tmp_path, rel=rel)
    r = run_cli(tmp_path, "validate", "--doc", rel)
    assert r.returncode == 1
    [line] = r.stdout.splitlines()
    assert line.startswith(f"{rel}: {expected}")
    # a nudge: the write itself is not blocked
    assert _pending(tmp_path, rel, content=RECORD_OK).returncode == 0


def test_pin_name_and_date_disagree(tmp_path):
    name = _mk_session(tmp_path, "260610-review-swim", "ok\n").name
    pin = _mk_pin(tmp_path, "260609-cap", "2026-06-10", name)
    r = run_cli(tmp_path, "validate", "--doc", pin)
    assert r.stdout.splitlines() == [
        f"{pin}: filename dates it 2026-06-09 but date: says 2026-06-10; "
        "the name and the field hold the same date. Correct date:, unless "
        "the name was wrong at intake (a rename changes every wikilink to "
        "the name)"]


def test_record_related_to_itself_is_flagged(tmp_path):
    _mk_record(tmp_path, RECORD_OK.replace(
        "---\n\n", f'related:\n  - "[[{RECORD}]]"\n---\n\n'))
    r = run_cli(tmp_path, "validate", "--doc", SIDECAR)
    assert r.stdout.splitlines() == [
        f"{SIDECAR}: related wikilink points at itself ([[{RECORD}]])"]


def test_md_file_in_a_file_folder_is_not_a_doc(tmp_path):
    note = f"{YEAR}/{RECORD}/260401-notes.md"
    r = _changed(tmp_path, {SIDECAR: RECORD_OK, note: "no frontmatter\n",
                            f"{YEAR}/{RECORD}/260401-letter.pdf": "x"})
    assert r.returncode == 0, r.stdout  # the end-of-turn check skips the note
    assert run_cli(tmp_path, "validate").returncode == 0
    assert "## Records (1)" in run_cli(tmp_path, "records").stdout
    r = _pending(tmp_path, note, content="no frontmatter\n")
    assert r.returncode == 0 and "not a doc frontmatter file" in r.stdout


def test_pending_write_without_a_year_folder_is_not_a_record(tmp_path):
    r = _pending(tmp_path, f"records/{RECORD}.md", content=WITH_STATUS)
    assert r.returncode == 0 and "not a doc frontmatter file" in r.stdout


# with or without its extension
@pytest.mark.parametrize("target", ["260401-letter.pdf", "260401-notes"])
def test_a_file_of_a_record_is_no_link_target(tmp_path, target):
    _mk_record(tmp_path, files=(f"{RECORD}/260401-notes.md",
                                f"{RECORD}/260401-letter.pdf"))
    _mk_review_session(tmp_path / "coaching-sessions" / "2026" / "260601-review-week",
                       related=[f"[[{target}]]"])
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    assert f"related wikilink does not resolve: [[{target}]]" in r.stdout


def test_record_shares_the_slug_namespace(tmp_path):
    _mk_record(tmp_path)
    _mk_dossier(tmp_path, RECORD)
    out = run_cli(tmp_path, "validate").stdout
    assert (f"duplicate doc slug '{RECORD}' — wikilinks to it are ambiguous; "
            f"rename one (dossiers/active/{RECORD}/, {SIDECAR})") in out
    r = run_cli(tmp_path, "create-pin", "directives", "letter-clinic",
                "--title", "T", "--up", f"[[{RECORD}]]", "--on", "2026-04-01")
    assert r.returncode == 1 and "already taken" in r.stderr


def test_pin_up_that_names_a_record_is_not_called_a_pin(tmp_path):
    _mk_record(tmp_path)
    _mk_pin(tmp_path, "260610-cap", "2026-06-10", RECORD)
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 0, r.stdout


def test_literal_path_to_a_record_warns_and_to_its_file_does_not(tmp_path):
    _mk_record(tmp_path, files=(f"{RECORD}.pdf",))
    _mk_session(tmp_path, "260610-review-swim",
                f"See {SIDECAR} and the scan {YEAR}/{RECORD}.pdf.\n")
    r = run_cli(tmp_path, "validate")
    assert r.returncode == 1
    [line] = r.stdout.splitlines()
    assert f"literal doc path '{SIDECAR}'" in line
    assert f"[[{RECORD}]]" in line


def test_pending_record_write_with_unknown_key_blocks(tmp_path):
    r = _pending(tmp_path, SIDECAR, content=WITH_STATUS)
    assert r.returncode == 2
    assert "unknown frontmatter key 'status'" in r.stdout


def test_changed_since_blocks_unknown_key_in_changed_record(tmp_path):
    r = _changed(tmp_path / "ws", {SIDECAR: WITH_STATUS})
    assert r.returncode == 2
    assert f"{SIDECAR}: unknown frontmatter key 'status'" in r.stdout


# Link direction (references/linking.md): a record links only to records of
# its date or earlier. The record under test is dated 2026-04-01.

def _mk_link_target(root, kind, on=None):
    """A session, a pin or a record for the record under test to link. ON
    is the `date:` of a record; None leaves the key out. Returns the name a
    wikilink to the target carries."""
    if kind == "session":
        return _mk_session(root, "260301-review-week", "ok\n").name
    if kind == "pin":
        return _mk_prose_pin(root, "260301-cap", "Cap.\n").stem
    text = RECORD_OK.replace("date: 2026-04-01\n", f"date: {on}\n" if on else "")
    return _mk_record(root, text, f"{YEAR}/260101-report.md").stem


@pytest.mark.parametrize("where", ["related", "body"])
@pytest.mark.parametrize("kind, on, findings", [
    ("session", None, 1), ("pin", None, 1), ("record", "2026-04-02", 1),
    ("record", "2026-04-01", 0), ("record", None, 0)])
def test_validate_record_link_direction(tmp_path, kind, on, findings, where):
    name = _mk_link_target(tmp_path, kind, on)
    if where == "related":
        text = RECORD_OK.replace(
            "---\n\n", f'related:\n  - "[[{name}]]"\n---\n\n')
    else:  # a table escapes the alias pipe; one target twice: one finding
        text = RECORD_OK + (f"| Doc | Scan |\n|---|---|\n"
                            f"| [[{name}\\|it]] | ![[x/{name} \\| it]] |\n")
    _mk_record(tmp_path, text)
    r = run_cli(tmp_path, "validate", "--doc", SIDECAR)
    assert r.returncode == findings, r.stdout
    assert r.stdout.count(
        f"{SIDECAR}: wikilink [[{name}]] breaks the link direction: a "
        "record links only to records of its date or earlier; link the "
        "record from the doc that uses it instead") == findings


def test_record_link_check_skips_its_own_file_and_fenced_body_links(tmp_path):
    name = _mk_link_target(tmp_path, "session")
    _mk_record(tmp_path, RECORD_OK + f"![[{RECORD}.pdf]]\n\n```\n[[{name}]]\n```\n",
               files=(f"{RECORD}.pdf",))
    assert run_cli(tmp_path, "validate").returncode == 0
