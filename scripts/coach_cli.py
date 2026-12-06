#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml"]
# ///
"""Query CLI for a coaching workspace; `--help` is the command reference."""

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

import yaml

# --- adjustable defaults ---------------------------------------------------
DEFAULT_RECENT_N = 10
CONTEXT_SIZE_TARGET_BYTES = 25 * 1024  # intended combined size of context/*.md
CONTEXT_SIZE_WARN_MULT = 1.15          # >15% over target → nudge (warn)
CONTEXT_SIZE_BLOCK_MULT = 1.5          # >50% over target → enforce (deny write)
# The digest grows from the whole corpus, not from any single write, so its
# budget is nudge-only: the digest measures itself (references/pins.md, The
# Digest).
DIGEST_SIZE_TARGET_BYTES = 15 * 1024   # intended size of the injected digest
DIGEST_SIZE_WARN_MULT = 1.25           # >25% over target → housekeeping nudge
DIGEST_SIZE_BLOCK_MULT = 1.75          # >75% over target → stronger nudge
SUMMARY_MAX_CHARS = 300         # doc summaries AND content-file summaries
PIN_TITLE_MAX_CHARS = 100       # a pin's title IS its retrieval interface
# A pin body is nudged in two soft tiers, never cut (references/pins.md).
PIN_BODY_NUDGE_CHARS = 600      # soft: pins are light — can it shorten?
PIN_BODY_STRONG_CHARS = 1000    # strong: the detail belongs in the session
# The digest warns past this many active pins (references/pins.md).
ACTIVE_PINS_WARN_COUNT = 30

CATEGORIES = ("coaching-sessions", "dossiers", "studies", "dashboards", "toolbox")
YEAR_NESTED = ("coaching-sessions",)  # one {YEAR}/ grouping level
# inbox/ holds what the user drops in for the coach to file (/coach:add). It
# is not a doc category: nothing in it is indexed or validated.
INBOX_DIR = "inbox"
# Dossiers carry a lifecycle layout instead: `active/` (flat) and
# `archive/{YEAR}` (YEAR = year of the `archived:` stamp). Archival is a move
# plus a frontmatter stamp, never a rename. Name grammar and lifecycle rules:
# references/dossiers.md; the CLI validates the `period:` declaration only
# (`_dossier_period_violations`).
# Content .md of sessions and dossiers lives in the folder's docs/.
# Root-shape rules: references/linking.md.
CONTENT_SUBDIR = "docs"
# The one legal dossier frontpage body, shipped verbatim in
# templates/frontpage-template.md. _frontpage_body_violations compares
# whitespace-normalized (per-line rstrip + outer blank-line trim).
# `validate` owns structure (frontmatter, links, folder shape); the clean
# line says so.
VALIDATE_CLEAN = "validate: clean (structure only: frontmatter, links, folder shape)"

FRONTPAGE_BODY = """# Contents

```dataview
// Renders as a live table in Obsidian (Dataview). Without it, browse `docs/`
// directly — every file there self-describes — or ask the coach (CLI: `show`).
TABLE WITHOUT ID
  file.link AS Doc,
  summary AS Summary,
  tags AS Tags,
  status AS Status
WHERE file.folder = this.file.folder + "/docs"
SORT file.name ASC
```"""
ARCHIVED_STATUSES = ("concluded", "superseded")  # legal in archive/
DOSSIER_LIFECYCLE_DIRS = ("active", "archive")
DOC_STATUSES = ("draft", "active", "concluded", "superseded")
OPEN_DOC_STATUSES = tuple(s for s in DOC_STATUSES if s not in ARCHIVED_STATUSES)
# Pins: flat files, pins/{category}/{YYYY}/{YYMMDD}-{slug}.md, one dialect
# across every category (folder = category, mirrored by the required
# category: key). The stem is the pin's wikilink identity and shares the
# doc-slug namespace, so duplicate detection spans both. One flat status
# enum; active|parked are live, the rest closed. Rules: references/pins.md.
PINS_DIR = "pins"
# Records: flat sidecars like pins, records/{YYYY}/{YYMMDD}-{slug}.md, with
# the record's files under the same stem. Rules: references/records.md.
RECORDS_DIR = "records"
# The folders whose files the Stop hook checks at the end of a turn.
TURN_CHECK_DIRS = ("coaching-sessions", "dossiers", RECORDS_DIR, PINS_DIR,
                   "context")
PIN_CATEGORIES = ("open-questions", "directives", "learnings")
PIN_STATUSES = ("active", "parked", "promoted", "superseded", "resolved",
                "retired")
PIN_REQUIRED = ("title", "date", "category", "status", "up")
PIN_OPTIONAL = ("related", "tags")  # tags: same free-form vocabulary as docs
PIN_ALLOWED = frozenset(PIN_REQUIRED + PIN_OPTIONAL)
# `type` (session and artifact) is free-form, never write-blocked; near-
# duplicate drift is caught by `type_violations`. `status` is the enforced
# enum (DOC_STATUSES). Dialect rules: skills/workspace-management/SKILL.md.

# Closed frontmatter schemas: allowed = required ∪ optional, any other key
# is a violation. These sets mirror the allowed-key table in
# skills/workspace-management/SKILL.md (a sync test pins them).
SESSION_REQUIRED = ("date", "type", "status", "summary")
SESSION_OPTIONAL = ("tags", "related", "supersedes")
# Artifact docs: the primary {folder}.md of dossiers/studies/dashboards/toolbox.
# `date:` is required on the dated surfaces (sessions, records, pins: their
# names carry the day) and optional on every artifact primary doc.
ARTIFACT_REQUIRED = ("type", "status", "summary", "last_updated")
ARTIFACT_OPTIONAL = ("date", "tags", "related", "supersedes")
# Content files (docs/*.md of a session or a dossier) share one dialect
# (key semantics: references/dossiers.md, Content-File Keys).
CONTENT_REQUIRED = ("summary", "up")
CONTENT_OPTIONAL = ("date", "status", "tags", "related")
SESSION_ALLOWED = frozenset(SESSION_REQUIRED + SESSION_OPTIONAL)
ARTIFACT_ALLOWED = frozenset(ARTIFACT_REQUIRED + ARTIFACT_OPTIONAL)
# Dossier frontpages add an optional `period:` (absent = endless) and
# `archived:` (stamped by the `archive` op). A declared period also drives
# the docs/ basename check. Semantics: references/dossiers.md.
DOSSIER_DOC_ALLOWED = ARTIFACT_ALLOWED | {"period", "archived"}
CONTENT_ALLOWED = frozenset(CONTENT_REQUIRED + CONTENT_OPTIONAL)
RECORD_REQUIRED = ("date", "source", "summary")
RECORD_OPTIONAL = ("tags", "related")
RECORD_ALLOWED = frozenset(RECORD_REQUIRED + RECORD_OPTIONAL)
# The one form vocabulary: `_classify_doc_file` returns it for a write
# target, `read_doc_meta` sets it on a primary doc. Each form maps to its
# (required, allowed) key sets.
FORM_SCHEMAS = {
    "session": (SESSION_REQUIRED, SESSION_ALLOWED),
    "dossier": (ARTIFACT_REQUIRED, DOSSIER_DOC_ALLOWED),
    "artifact": (ARTIFACT_REQUIRED, ARTIFACT_ALLOWED),
    "content": (CONTENT_REQUIRED, CONTENT_ALLOWED),
    "record": (RECORD_REQUIRED, RECORD_ALLOWED),
    "pin": (PIN_REQUIRED, PIN_ALLOWED),
}
# Frontmatter keys that hold an ISO date, on every surface.
DATE_FIELDS = ("date", "last_updated", "archived")
# Categories whose docs hold content files, mapped to their primary-doc form.
# Every other category is an artifact.
CONTENT_FORMS = {"coaching-sessions": "session", "dossiers": "dossier"}
# Where a file goes that is not a content file. Rules: references/dossiers.md
# (Content vs Attachments) and references/records.md (The Origin Rule).
_ORIGIN_HINT = ("material produced with the doc goes in attachments/, and "
                "what the user or a third party provides is a record")

# Tailored hints for known-wrong keys, so an unknown-key violation explains
# *why* rather than just "not allowed". Keyed by (form, key) for misplaced
# dialect fields, or by bare key for inventory-shaped names on any surface.
_INVENTORY_HINT = ("the folder is the list — content files self-describe via "
                   "their own frontmatter; remove it")
_KEY_HINTS = {
    "contents": _INVENTORY_HINT,
    "files": _INVENTORY_HINT,
    "documents": _INVENTORY_HINT,
    "index": _INVENTORY_HINT,
    "file_list": _INVENTORY_HINT,
    "observations": "the observations field was replaced by lifecycle pins — "
                    "re-express as a pin (pins/{category}/, create-pin op) or "
                    "a summary line",
    ("pin", "summary"): "a pin carries title:, not summary:; context beyond "
                        "the title goes in the file body",
    ("pin", "type"): "a pin's category is its folder (open-questions/"
                     "directives/learnings) — no type key",
    ("pin", "body"): "the body is the markdown text below the frontmatter, "
                     "never a key",
    ("session", "last_updated"): "last_updated is an artifact-doc field; sessions "
                                 "are write-once (revisions live in git)",
    ("artifact", "archived"): "archived is a dossier lifecycle field — only "
                              "dossier primary docs archive; studies/dashboards/"
                              "toolbox and sessions end by status flip alone",
    ("session", "archived"): "archived is a dossier lifecycle field — sessions "
                             "end by status flip alone",
}

# --- document reading ------------------------------------------------------

def _coerce_date(value):
    """VALUE as a date, or None when it is not an ISO day. A YAML
    timestamp (datetime) is not a day."""
    s = str(value).strip()
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", s):
        return None
    try:
        return date.fromisoformat(s)
    except ValueError:
        return None


def _as_str_list(value):
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return [str(v) for v in value]
    return [str(value)]


def _parse_frontmatter_text(text, name):
    """Parse the leading --- block out of markdown text. Returns (data, err).
    Text core of _load_frontmatter, shared with the pending-write path which
    has only a projected string, not a file on disk."""
    if not text.startswith("---"):
        return None, f"{name} has no leading frontmatter block"
    m = re.match(r"^---[ \t]*\n(.*?)\n---[ \t]*(?:\n|$)", text, re.DOTALL)
    if not m:
        return None, f"{name} frontmatter block is not terminated by ---"
    try:
        data = yaml.safe_load(m.group(1))
    except (yaml.YAMLError, ValueError) as e:
        # ValueError: PyYAML's timestamp constructor raises a bare ValueError
        # (not a YAMLError) on a calendar-invalid but date-shaped scalar, e.g.
        # `date: 2026-06-31` — a plausible typo. Catch it here so it is
        # reported as a parse error rather than crashing every command (digest
        # included).
        return None, f"unparseable YAML in {name} ({type(e).__name__})"
    if not isinstance(data, dict):
        return None, f"{name} frontmatter is not a mapping"
    return data, None


def _read_text(path: Path, name: str | None = None
               ) -> tuple[str | None, str | None]:
    """Read a workspace file as UTF-8. Returns (text, None), or (None, err)
    when the file cannot be read or is not valid UTF-8; err names the file
    as `name`, by default its basename. Every read in the query and
    validation paths goes through here, so one bad file is a violation, not
    a crash."""
    name = name or path.name
    try:
        return path.read_text(encoding="utf-8"), None
    except UnicodeDecodeError as e:
        return None, f"{name} is not valid UTF-8 (byte {e.start})"
    except OSError as e:
        return None, f"cannot read {name} ({e.strerror or e})"


def _load_frontmatter(path):
    """Extract and parse the leading --- block of a markdown file."""
    text, err = _read_text(path)
    if err:
        return None, err
    return _parse_frontmatter_text(text, path.name)


def _doc_body(text):
    """The markdown body after the leading --- block, or None when there is
    no well-formed frontmatter block to split on (that parse error is
    reported elsewhere — never twice)."""
    m = re.match(r"^---[ \t]*\n.*?\n---[ \t]*(?:\n|$)", text, re.DOTALL)
    return text[m.end():] if m else None


def _normalized_body(text):
    """Whitespace-insensitive body form for fixed-shape comparison: trailing
    whitespace stripped per line, leading/trailing blank lines dropped.
    Internal structure stays significant."""
    return "\n".join(line.rstrip() for line in text.splitlines()).strip("\n")


def primary_doc_name(folder):
    """The one identity rule: a doc folder's primary doc is `{folder-name}.md`.
    Uniquely named by construction, so wikilinks resolve and every Obsidian
    graph node carries the folder's descriptive slug."""
    return f"{Path(folder).name}.md"


def parse_wikilink(value):
    """Extract the target slug from an Obsidian wikilink string, or None when
    the value is not a wikilink. Accepts `[[slug]]`, an alias (`[[slug|shown]]`),
    a heading anchor (`[[slug#section]]`), and a path-qualified target
    (`[[dossiers/2026/slug]]` — resolved by its last segment, since primary-doc
    basenames are unique by construction)."""
    m = re.match(r"^\[\[([^\[\]|#]+)(?:[#|][^\[\]]*)?\]\]$", str(value).strip())
    if not m:
        return None
    target = m.group(1).strip().strip("/")
    return target.rsplit("/", 1)[-1] or None


def read_doc_meta(workspace, target):
    """Read one doc's primary doc (inline frontmatter) and return a uniform
    dict. TARGET is a doc folder, whose primary doc is {folder-name}.md, or
    the sidecar of a record, a flat file. The first segment of the
    workspace-relative path is the category, and the category (not the
    file shape) decides which schema applies downstream. The relative path
    is taken lexically first, so a symlinked folder keeps its category."""
    target = Path(target)
    try:
        rel = target.relative_to(Path(workspace))
    except ValueError:
        rel = _workspace_rel(workspace, target)[1]
    category = rel.parts[0] if rel is not None and rel.parts else None
    if category == RECORDS_DIR and target.suffix == ".md":
        # `folder` is the record's file folder, for several files
        form, primary, folder = "record", target, target.with_suffix("")
        path = rel.as_posix()
    else:
        if category not in CATEGORIES:
            category = None
        form = CONTENT_FORMS.get(category, "artifact")
        primary, folder = target / primary_doc_name(target), target
        path = (rel.as_posix() if category else target.name) + "/"
    meta = {
        "path": path,
        "category": category,
        "form": form,
        "folder": folder,
        "primary": primary,
        "date": None,
        "type": None,
        "status": None,
        "summary": None,
        "tags": [],
        "related": [],
        "supersedes": None,
        "last_updated": None,
        "archived": None,
        "period": None,
        "fields": {},
        "errors": [],
    }
    if not primary.is_file():
        meta["errors"].append(
            f"no primary doc ({primary.name}) in doc folder — every doc folder "
            f"carries a folder-named primary .md")
        return meta
    data, err = _load_frontmatter(primary)
    if err:
        meta["errors"].append(err)
        return meta

    meta["fields"] = data
    meta["date"] = _coerce_date(data.get("date"))
    meta["type"] = str(data["type"]) if data.get("type") is not None else None
    meta["status"] = str(data["status"]) if data.get("status") is not None else None
    summary = data.get("summary")
    meta["summary"] = str(summary).strip() if summary is not None else None
    meta["tags"] = _as_str_list(data.get("tags"))
    meta["related"] = _as_str_list(data.get("related"))
    sup = data.get("supersedes")
    meta["supersedes"] = str(sup) if sup not in (None, "") else None
    meta["last_updated"] = _coerce_date(data.get("last_updated"))
    meta["archived"] = _coerce_date(data.get("archived"))
    per = data.get("period")
    meta["period"] = str(per) if per not in (None, "") else None
    return meta


def _content_entry(f, rel_name):
    """Parse one content file into a uniform entry dict. `rel_name` is the
    doc-folder-relative path shown in every message and listing
    ('docs/gym.md'). Parse failures land in the entry's 'errors', never
    crash."""
    entry = {
        "file": rel_name,
        "summary": None,
        "up": None,
        "date": None,
        "status": None,
        "tags": [],
        "related": [],
        "fields": {},
        "errors": [],
    }
    data, err = _load_frontmatter(f)
    if err:
        entry["errors"].append(err)
    else:
        entry["fields"] = data
        entry["date"] = _coerce_date(data.get("date"))
        summary = data.get("summary")
        entry["summary"] = str(summary).strip() if summary is not None else None
        up = data.get("up")
        entry["up"] = str(up).strip() if up not in (None, "") else None
        status = data.get("status")
        entry["status"] = str(status) if status is not None else None
        entry["tags"] = _as_str_list(data.get("tags"))
        entry["related"] = _as_str_list(data.get("related"))
    return entry


def _content_paths(folder):
    """The content .md files of a doc folder: docs/*.md, dotfiles excluded.
    The folder is the list; each file self-describes."""
    return [f for f in sorted(Path(folder).glob(f"{CONTENT_SUBDIR}/*.md"))
            if not f.name.startswith(".")]


def read_content_files(folder):
    """A doc folder's content files (docs/*.md), for sessions and dossiers
    alike. Entries name their doc-folder-relative path ('docs/gym.md'), so
    listings and violation messages locate the file exactly."""
    return [_content_entry(f, f"{CONTENT_SUBDIR}/{f.name}")
            for f in _content_paths(folder)]


def _visible_entries(folder):
    """The entries directly in FOLDER, dotfiles excluded, in name order.
    Empty when FOLDER is not a folder."""
    folder = Path(folder)
    if not folder.is_dir():
        return []
    return sorted(e for e in folder.iterdir() if not e.name.startswith("."))


def _record_entries(year):
    """What a records/{YYYY}/ folder holds, dotfiles excluded: the sidecar
    stems, and by stem the entries that carry it, the files {stem}.{ext}
    and the file folder {stem}/. The one definition of what belongs to a
    sidecar, for `show` and the shape sweep."""
    sidecars, entries = set(), {}
    for entry in _visible_entries(year):
        if entry.suffix == ".md":
            sidecars.add(entry.stem)
        else:
            stem = entry.name if entry.is_dir() else entry.stem
            entries.setdefault(stem, []).append(entry)
    return sidecars, entries


def record_files(doc):
    """Names of a record's files, relative to its year folder: the
    {stem}.{ext} file next to the sidecar and each entry of the file folder
    {stem}/. Their content is never validated or indexed."""
    folder = doc["folder"]
    names = []
    for entry in _record_entries(folder.parent)[1].get(folder.name, []):
        if entry.is_dir():
            names += [f"{entry.name}/{e.name}"
                      for e in _visible_entries(entry)]
        else:
            names.append(entry.name)
    return names


def list_attachments(folder):
    """Names (only) of files under a doc folder's attachments/, dotfiles
    excluded. Attachment contents are never validated or indexed."""
    return [e.name for e in _visible_entries(Path(folder) / "attachments")]


def _subdirs(parent):
    return [d for d in _visible_entries(parent) if d.is_dir()]


def _year_files(parent):
    """Every flat doc file under PARENT, `{YYYY}/*.md`, dotfiles excluded, in
    stable (year, name) order: the layout of records and pins."""
    return [f for year in _subdirs(parent)
            for f in _visible_entries(year) if f.suffix == ".md"]


def _dossier_group_dirs(cat_dir):
    """The dirs whose children are dossier doc folders: `active/` (flat hot
    set) and each `archive/{YEAR}/`. Archived dossiers stay inside the corpus
    namespace on purpose: every downstream check (duplicate slugs, content
    basenames, wikilink resolution) must span the active/archive boundary,
    or an active dossier reusing an archived name would go undetected."""
    active_name, archive_name = DOSSIER_LIFECYCLE_DIRS
    active = cat_dir / active_name
    if active.is_dir():
        yield active
    archive = cat_dir / archive_name
    if archive.is_dir():
        yield from _subdirs(archive)


def _iter_doc_folders(workspace):
    """Every doc folder across all categories, in stable (category, path)
    order. Shared by load_corpus and the wikilink resolver so the two agree on
    what counts as a doc folder."""
    workspace = Path(workspace)
    for cat in CATEGORIES:
        cat_dir = workspace / cat
        if not cat_dir.is_dir():
            continue
        if cat == "dossiers":
            for group in _dossier_group_dirs(cat_dir):
                yield from _subdirs(group)
        elif cat in YEAR_NESTED:
            yield from (
                d
                for year in _subdirs(cat_dir)
                for d in _subdirs(year)
            )
        else:
            yield from _subdirs(cat_dir)


def _iter_record_files(workspace):
    """Every record sidecar, records/{YYYY}/*.md, in stable (year, name)
    order. A record's files and its file folder {stem}/ are not rows;
    records_shape_violations checks them."""
    return _year_files(Path(workspace) / RECORDS_DIR)


def _iter_slugs(workspace):
    """(slug, path) for every wikilink target, the one slug namespace: a doc
    folder by its leaf name, a record sidecar and a pin file by its stem."""
    for d in _iter_doc_folders(workspace):
        yield d.name, d
    for f in (*_iter_record_files(workspace), *_iter_pin_files(workspace)):
        yield f.stem, f


def resolve_wikilink(workspace, slug):
    """Doc folders, record sidecars and pin files whose slug matches a
    wikilink target (`_iter_slugs`). Primary docs are folder-named, so the
    slug IS the folder name; the stem of a record or pin is its identity the
    same way. A result longer than 1 means the corpus has a duplicate slug
    (flagged by duplicate_slug_violations)."""
    return [path for name, path in _iter_slugs(workspace) if name == slug]


def load_corpus(workspace):
    """Scan all doc folders and records. Returns (docs, issues); broken docs
    land in issues and are skipped, never crash the CLI."""
    docs, issues = [], []
    for d in (*_iter_doc_folders(workspace), *_iter_record_files(workspace)):
        meta = read_doc_meta(workspace, d)
        if meta["errors"]:
            issues.extend(f"{meta['path']}: {e}" for e in meta["errors"])
            continue
        docs.append(meta)
    return docs, issues


# --- pin reading -------------------------------------------------------------

def _iter_pin_files(workspace):
    """Every pin file — pins/{category}/{YYYY}/*.md for the known categories —
    in stable (category, year, name) order. Anything else under pins/ is not a
    pin row; pins_shape_violations flags it."""
    for cat in PIN_CATEGORIES:
        yield from _year_files(Path(workspace) / PINS_DIR / cat)


def read_pin(path, text=None):
    """Read one pin file into a uniform dict. A pin is a flat .md — the
    closed-dialect frontmatter is the index row, the markdown body (terse,
    budgeted) is the pin's content. TEXT, when given, is parsed in place
    of the file on disk. Parse failures land in 'errors', never crash."""
    path = Path(path)
    rel, category = path.name, None
    parts = path.resolve().parts
    for i in range(len(parts) - 1, -1, -1):
        if parts[i] == PINS_DIR:
            rel = "/".join(parts[i:])
            if i + 1 < len(parts) - 1:
                category = parts[i + 1]
            break
    pin = {
        "path": rel,
        "file": path,
        "stem": path.stem,
        "category": category,       # derived from the path — the folder rules
        "category_key": None,       # the frontmatter mirror, validated to agree
        "title": None,
        "date": None,
        "status": None,
        "up": None,
        "related": [],
        "tags": [],
        "body": None,
        "fields": {},
        "errors": [],
    }
    if text is None:
        text, err = _read_text(path)
        if err:
            pin["errors"].append(err)
            return pin
    data, err = _parse_frontmatter_text(text, path.name)
    if err:
        pin["errors"].append(err)
        return pin
    pin["fields"] = data
    title = data.get("title")
    pin["title"] = str(title).strip() if title is not None else None
    cat_key = data.get("category")
    pin["category_key"] = (str(cat_key).strip()
                           if cat_key not in (None, "") else None)
    pin["date"] = _coerce_date(data.get("date"))
    status = data.get("status")
    pin["status"] = str(status) if status is not None else None
    up = data.get("up")
    pin["up"] = str(up).strip() if up not in (None, "") else None
    pin["related"] = _as_str_list(data.get("related"))
    pin["tags"] = _as_str_list(data.get("tags"))
    body = _doc_body(text)
    pin["body"] = body.strip() if body else None
    return pin


def load_pins(workspace):
    """Scan pins/. Returns (pins, issues); broken pins land in issues and are
    skipped, mirroring load_corpus."""
    pins, issues = [], []
    for f in _iter_pin_files(workspace):
        pin = read_pin(f)
        if pin["errors"]:
            issues.extend(f"{pin['path']}: {e}" for e in pin["errors"])
            continue
        pins.append(pin)
    return pins, issues


# --- shared helpers --------------------------------------------------------

def one_line(text):
    return " ".join(str(text).split())


def fmt_date(row, key="date"):
    """A doc or pin date field for display: ISO when it parses, the raw
    value when it does not, 'undated' when absent. A missing required date
    is reported by validate, not here."""
    if row[key]:
        return row[key].isoformat()
    raw = row["fields"].get(key)
    return str(raw) if raw is not None else "undated"


def fmt_anchor(doc):
    """The doc's temporal anchor for list/show rows: `date:` on dated
    surfaces, the declared `period:` on dossiers ('endless' without one)."""
    if doc["category"] == "dossiers":
        return doc["period"] or "endless"
    return fmt_date(doc)


def doc_recency(doc):
    """Sort key for 'most recently touched'. `last_updated` is the honest
    freshness signal for a living artifact, and the only one an undated doc
    has; a dated doc falls back to its `date:`."""
    return doc["last_updated"] or doc["date"] or date.min


def sorted_sessions(docs):
    sessions = [d for d in docs if d["category"] == "coaching-sessions"]
    return sorted(
        sessions,
        key=lambda d: (d["date"] or date.min, d["folder"].name),
        reverse=True,
    )


def sorted_pins(pins):
    """Newest first — a pin's own creation date is its clock (there is no
    source-session indirection: the pin file carries date:)."""
    return sorted(pins, key=lambda p: (p["date"] or date.min, p["stem"]),
                  reverse=True)


def levenshtein(a, b):
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def is_adjacent_swap(a, b):
    """True when b is formed from a by swapping two adjacent characters — a
    restricted transposition (Damerau distance 1, but Levenshtein 2). This is
    the common typo class plain edit-distance-1 misses, including the detector's
    own canonical example, review/reveiw."""
    if len(a) != len(b) or a == b:
        return False
    diff = [i for i in range(len(a)) if a[i] != b[i]]
    return (len(diff) == 2 and diff[1] == diff[0] + 1
            and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]])


# --- section renderers (shared by single commands and digest) ---------------

def render_recent_sessions(docs, n):
    lines = []
    for s in sorted_sessions(docs)[:n]:
        lines.append(f"- {s['path']} — {fmt_date(s)} · {s['type']} · {s['status']}")
        if s["summary"]:
            lines.append(f"  {one_line(s['summary'])}")
    return lines


PIN_CATEGORY_LABELS = {"open-questions": "Open questions",
                       "directives": "Directives",
                       "learnings": "Learnings"}


def render_pinboard(pins):
    """The digest's pinboard: active pins by category, title and filename
    only. Rules are in references/pins.md."""
    lines = []
    for cat in PIN_CATEGORIES:
        items = sorted_pins([p for p in pins
                             if p["category"] == cat and p["status"] == "active"])
        if not items:
            continue
        if lines:
            lines.append("")
        lines.append(f"### {PIN_CATEGORY_LABELS[cat]}")
        for p in items:
            lines.append(f"- {one_line(p['title'] or '(untitled)')}")
            lines.append(f"  {p['path']}")
    return lines


def render_pins(pins):
    """Full pin listing for the `pins` command — WITH bodies (the digest's
    pinboard is the titles-only counterpart). Filtering is the caller's job;
    this just groups by category."""
    lines = []
    for cat in PIN_CATEGORIES:
        items = sorted_pins([p for p in pins if p["category"] == cat])
        if not items:
            continue
        if lines:
            lines.append("")
        lines.append(f"### {PIN_CATEGORY_LABELS[cat]}")
        for p in items:
            lines.append(f"- {one_line(p['title'] or '(untitled)')} "
                         f"[{p['status']}]")
            meta = f"  {p['path']} · {fmt_date(p)}"
            if p["up"]:
                meta += f" · up: {p['up']}"
            lines.append(meta)
            if p["tags"]:
                lines.append("  tags: " + ", ".join(p["tags"]))
            if p["related"]:
                lines.append("  related: " + ", ".join(p["related"]))
            if p["body"]:
                lines.append(f"  {one_line(p['body'])}")
    return lines


def render_active_dossiers(docs):
    # Dossiers only — studies/dashboards/toolbox are separate substrates: a
    # study surfaces a dossier or a coaching-session; dashboards and tools
    # are standing capabilities with their own digest section
    # (render_capabilities).
    items = [
        d for d in docs
        if d["category"] == "dossiers" and d["status"] in OPEN_DOC_STATUSES
    ]
    items.sort(key=lambda d: (doc_recency(d), d["folder"].name), reverse=True)
    lines = []
    for d in items:
        head = f"- {d['path']} — {d['type']} · {d['status']}"
        if d["fields"].get("last_updated"):
            head += f" · updated {fmt_date(d, 'last_updated')}"
        lines.append(head)
        if d["summary"]:
            lines.append(f"  {one_line(d['summary'])}")
        # the folder is the list: computed, never stored
        for entry in read_content_files(d["folder"]):
            item = f"    - {entry['file']}"
            if entry["status"] == "superseded":
                item += " (superseded)"
            lines.append(item)
    return lines


def render_capabilities(docs):
    # Dashboards and tools are standing capabilities the coach must know
    # exist — to launch/refresh a view or reach for a tool at the right
    # moment. The injected description is the primary doc's summary, which
    # lives inside the artifact's own folder (single source, can't drift)
    # and must stay extremely light. Studies stay out of the digest: they
    # surface a dossier or a coaching-session. Active only — status is
    # therefore implied and not rendered.
    items = [
        d for d in docs
        if d["category"] in ("dashboards", "toolbox")
        and d["status"] == "active"
    ]
    items.sort(key=lambda d: (doc_recency(d), d["folder"].name), reverse=True)
    lines = []
    for d in items:
        head = f"- {d['path']} — {d['type']}"
        if d["fields"].get("last_updated"):
            head += f" · updated {fmt_date(d, 'last_updated')}"
        lines.append(head)
        if d["summary"]:
            lines.append(f"  {one_line(d['summary'])}")
    return lines


def render_matches(docs):
    lines = []
    for d in sorted(docs, key=lambda d: (doc_recency(d), d["folder"].name), reverse=True):
        facts = (fmt_anchor(d), d["type"], d["status"],
                 d["fields"].get("source"))
        lines.append(f"- {d['path']} — "
                     + " · ".join(one_line(f) for f in facts if f))
        if d["summary"]:
            lines.append(f"  {one_line(d['summary'])}")
    return lines


def linked_pins(doc, pins):
    """Pins that link a doc, in all statuses, split like the session
    template's Dataview tables: (up, related). `related` holds the pins whose
    related: links the doc and whose up: does not. Newest first."""
    name = doc["folder"].name
    up, related = [], []
    for p in pins:
        if parse_wikilink(p["up"]) == name:
            up.append(p)
        elif any(parse_wikilink(r) == name for r in p["related"]):
            related.append(p)
    return sorted_pins(up), sorted_pins(related)


def render_show(doc, pins):
    """Full single-doc view: meta row, then (sessions and dossiers) computed
    contents from content-file frontmatter and attachment names, or (records)
    the names of the record's files, then the pins that link the doc."""
    lines = [f"## {doc['path']}", ""]
    if doc["form"] == "dossier":
        lines.append(f"period: {fmt_anchor(doc)}")
    else:
        lines.append(f"date: {fmt_date(doc)}")
    for key, value in (("type", doc["type"]), ("status", doc["status"]),
                       ("source", doc["fields"].get("source"))):
        if value:
            lines.append(f"{key}: {one_line(value)}")
    if doc["summary"]:
        lines.append(f"summary: {one_line(doc['summary'])}")
    if doc["tags"]:
        lines.append("tags: " + ", ".join(doc["tags"]))
    if doc["related"]:
        lines.append("related:")
        lines.extend(f"  - {r}" for r in doc["related"])
    if doc["supersedes"]:
        lines.append(f"supersedes: {doc['supersedes']}")
    for key in ("last_updated", "archived"):
        if doc["fields"].get(key):
            lines.append(f"{key}: {fmt_date(doc, key)}")
    files = None
    if doc["category"] in CONTENT_FORMS:
        files = ("Attachments", list_attachments(doc["folder"]))
        # the folder is the list: computed from the content files' own
        # frontmatter, never stored on the primary doc
        lines += ["", "### Contents", ""]
        entries = read_content_files(doc["folder"])
        if entries:
            for e in entries:
                lines.append(f"- {e['file']}")
                if e["status"] and e["status"] != "active":
                    lines.append(f"  status: {e['status']}")
                if e["summary"]:
                    lines.append(f"  {one_line(e['summary'])}")
                if e["tags"]:
                    lines.append("  tags: " + ", ".join(e["tags"]))
                if e["related"]:
                    lines.append("  related: " + ", ".join(e["related"]))
                lines.extend(f"  error: {err}" for err in e["errors"])
        else:
            lines.append("none")
    elif doc["form"] == "record":
        files = ("Files", record_files(doc))
    if files:
        heading, names = files
        lines += ["", f"### {heading}", ""]
        lines += [f"- {name}" for name in names] or ["none"]
    up, related = linked_pins(doc, pins)
    lines += ["", "### Pins"]
    if not (up or related):
        lines += ["", "none"]
    else:
        for label, items in (("up", up), ("related", related)):
            if not items:
                continue
            lines += ["", f"{label}:"]
            for p in items:
                lines.append(f"- {one_line(p['title'] or '(untitled)')} "
                             f"[{p['status']}]")
                lines.append(f"  {p['path']}")
    return lines


# --- validation ------------------------------------------------------------

def _near_duplicate_violations(usage, noun):
    """Near-duplicate detector for a {value: {doc paths}} usage map. Flags
    case/underscore-hyphen spelling variants, singular/plural pairs, and
    edit-distance-1 pairs. `noun` ('tags' / 'types') labels the messages.
    Shared by tag_violations and type_violations so the two free-form
    vocabularies are policed identically."""
    def where(*vals):
        return ", ".join(sorted(set().union(*(usage[t] for t in vals))))

    norm = {t: t.lower().replace("_", "-") for t in usage}
    groups = {}
    for t in sorted(usage):
        groups.setdefault(norm[t], []).append(t)

    v = []
    for _, group in sorted(groups.items()):
        if len(group) > 1:
            spellings = " / ".join(f"'{g}'" for g in group)
            v.append(f"{noun}: near-duplicate spellings {spellings} "
                     f"(case/underscore-hyphen) — used in {where(*group)}")
    norms = sorted(groups)
    for i in range(len(norms)):
        for j in range(i + 1, len(norms)):
            a, b = norms[i], norms[j]
            if a + "s" == b or b + "s" == a:
                kind = "singular/plural"
            elif len(a) >= 5 and len(b) >= 5 and (levenshtein(a, b) == 1
                                                  or is_adjacent_swap(a, b)):
                # A trailing series marker — a digit run (zone2/zone3,
                # week1/week2) or a separator + single letter (gym-a/gym-b) —
                # is a deliberate numbered/lettered series, not a typo. Skip
                # when the values are identical once the marker is stripped,
                # so this free-form vocabulary doesn't ride into every digest's
                # housekeeping flags. A one-char difference in the stem itself
                # (squat/squad) has no such marker and stays flagged.
                marker = r"([-_]?\d+|[-_][a-z])$"
                stem_a = re.sub(marker, "", a)
                if stem_a and stem_a == re.sub(marker, "", b):
                    continue
                kind = ("transposition" if levenshtein(a, b) != 1
                        else "edit distance 1")
            else:
                continue
            v.append(f"{noun}: near-duplicate {noun} '{groups[a][0]}' vs '{groups[b][0]}' "
                     f"({kind}) — used in {where(*groups[a], *groups[b])}")
    return v


def _content_entries(docs):
    """(doc, content_file_entry) pairs across all sessions and dossiers.
    Studies/dashboards/toolbox content is unvalidated project material."""
    for d in docs:
        if d["category"] not in CONTENT_FORMS:
            continue
        for cf in read_content_files(d["folder"]):
            yield d, cf


def tag_violations(docs, pins=()):
    usage = {}  # raw tag -> set of locations (doc path, or doc path + file)
    for doc in docs:
        for t in doc["tags"]:
            usage.setdefault(t, set()).add(doc["path"])
    # content-file and pin tags are the same vocabulary — policed identically,
    # so a drifted spelling anywhere can't fragment by-tag
    for d, cf in _content_entries(docs):
        for t in cf["tags"]:
            usage.setdefault(t, set()).add(f"{d['path']}{cf['file']}")
    for p in pins:
        for t in p["tags"]:
            usage.setdefault(t, set()).add(p["path"])
    return _near_duplicate_violations(usage, "tags")


def type_violations(docs):
    """Near-duplicate detection for the free-form `type` of ALL docs — sessions
    and artifact docs (dossiers/studies/dashboards/toolbox) alike. `type` is a free-form
    label everywhere (like tags), so the same near-duplicate detector polices
    every surface: a drifted `reveiw` vs `review` or `protcol` vs `protocol`
    fragments `by-type` and is surfaced for /coach:housekeeping, never blocked."""
    usage = {}  # raw type -> set of doc paths
    for doc in docs:
        if not doc["type"]:
            continue
        usage.setdefault(doc["type"], set()).add(doc["path"])
    return _near_duplicate_violations(usage, "types")


def _context_md_sizes(workspace):
    """Map of resolved path -> byte size for every top-level context/*.md
    file (non-recursive, matching the always-loaded set)."""
    ctx = workspace / "context"
    if not ctx.is_dir():
        return {}
    return {f.resolve(): f.stat().st_size
            for f in ctx.glob("*.md") if f.is_file()}


def projected_context_bytes(workspace, tool_input):
    """Combined context/*.md byte total AFTER applying a pending Write|Edit,
    computed without touching disk. Returns None when the write does not
    target a top-level context/*.md file (caller then skips the check).

    Write payloads carry the full new `content` (exact projection). Edit
    payloads carry `old_string`/`new_string`; the delta is applied once per
    actual on-disk occurrence (capped at 1 unless replace_all), so a
    non-matching old_string projects no change — matching the str.replace
    projection in _projected_file_text."""
    fp = (tool_input or {}).get("file_path", "")
    if not fp:
        return None
    target = (workspace / fp).resolve()
    ctx = (workspace / "context").resolve()
    if target.parent != ctx or target.suffix != ".md":
        return None  # only top-level context/*.md is always-loaded

    sizes = _context_md_sizes(workspace)
    old_size = sizes.get(target, 0)
    if "content" in tool_input:  # Write — full replacement
        new_size = len(tool_input["content"].encode("utf-8"))
    else:                        # Edit — old_string → new_string
        old_s = tool_input.get("old_string", "")
        new_s = tool_input.get("new_string", "")
        current = _read_text(target)[0] or ""
        occ = current.count(old_s) if old_s else 0
        if not tool_input.get("replace_all"):
            occ = min(occ, 1)  # a single Edit touches at most one occurrence
        new_size = old_size + (len(new_s.encode("utf-8"))
                               - len(old_s.encode("utf-8"))) * occ
    return sum(sizes.values()) - old_size + new_size


def context_size_status(workspace, projected_bytes=None):
    """Severity of the context/ size budget as (level, message): level 0 is
    within budget, 1 is warn (>WARN_MULT× target), 2 is block (>BLOCK_MULT×
    target). When projected_bytes is given, that hypothetical total (a
    pending write) is judged instead of the current on-disk total."""
    if projected_bytes is None:
        total = sum(_context_md_sizes(workspace).values())
    else:
        total = projected_bytes
    target = CONTEXT_SIZE_TARGET_BYTES
    kb, target_kb = total / 1024, target / 1024
    if total > target * CONTEXT_SIZE_BLOCK_MULT:
        return 2, (f"context/: combined *.md size {kb:.1f} KB exceeds the hard "
                   f"limit {target_kb * CONTEXT_SIZE_BLOCK_MULT:.1f} KB "
                   f"({CONTEXT_SIZE_BLOCK_MULT:g}× the {target_kb:.0f} KB target)")
    if total > target * CONTEXT_SIZE_WARN_MULT:
        return 1, (f"context/: combined *.md size {kb:.1f} KB exceeds the warn "
                   f"threshold {target_kb * CONTEXT_SIZE_WARN_MULT:.1f} KB "
                   f"({CONTEXT_SIZE_WARN_MULT:g}× the {target_kb:.0f} KB target)")
    return 0, ""


def context_size_violations(workspace):
    """Warn-and-above size message for the corpus-wide digest / full
    validate, plus one line per context/*.md file that cannot be read."""
    level, msg = context_size_status(workspace)
    v = [msg] if level else []
    for f in sorted(_context_md_sizes(workspace)):
        err = _read_text(f, f"context/{f.name}")[1]
        if err:
            v.append(err)
    return v


def pending_context_size_level(workspace, tool_input):
    """Severity of a PENDING context/*.md write, for the PreToolUse guard, as
    (level, message). Returns None when the write does not target a top-level
    context/*.md file (caller skips the check), mirroring projected_context_bytes.

    A write that does not make the context/ total larger is never blocked,
    also when context/ is already over the hard limit, so a reducing Edit can
    shrink it step by step. Such a write returns level 1 (the PreToolUse guard
    denies only on level 2) with a message that says so."""
    projected = projected_context_bytes(workspace, tool_input)
    if projected is None:
        return None
    level, msg = context_size_status(workspace, projected)
    if level == 2:
        current_total = sum(_context_md_sizes(workspace).values())
        if projected <= current_total:
            return 1, (msg + ". This write does not make context/ larger, "
                       "so it goes through.")
    return level, msg


def digest_size_status(digest_bytes):
    """Severity of the digest size budget as (level, message): 0 within budget,
    1 warn (>WARN_MULT× target), 2 strong (>BLOCK_MULT× target). The digest is
    injected every session, so an oversized one is a recurring per-session cost —
    but it grows from the corpus, not a single write, so this only ever nudges."""
    target = DIGEST_SIZE_TARGET_BYTES
    kb, target_kb = digest_bytes / 1024, target / 1024
    if digest_bytes > target * DIGEST_SIZE_BLOCK_MULT:
        return 2, (f"{kb:.1f} KB far exceeds the {target_kb * DIGEST_SIZE_BLOCK_MULT:.1f} KB "
                   f"limit ({DIGEST_SIZE_BLOCK_MULT:g}× the {target_kb:.0f} KB target)")
    if digest_bytes > target * DIGEST_SIZE_WARN_MULT:
        return 1, (f"{kb:.1f} KB exceeds the {target_kb * DIGEST_SIZE_WARN_MULT:.1f} KB "
                   f"warn threshold ({DIGEST_SIZE_WARN_MULT:g}× the {target_kb:.0f} KB target)")
    return 0, ""


def _plural(n, noun):
    return f"{n} {noun}" if n == 1 else f"{n} {noun}s"


def digest_size_nudge(digest_bytes, n_active_pins, n_dossiers):
    """Housekeeping flag line(s) when the digest itself is oversized. Names the
    aggregated sections that drive the size so the nudge is actionable, and
    points at /coach:housekeeping — the corpus-hygiene pass that triages them.
    Two tiers: a soft 'consider', then a stronger 'run' past the block mult."""
    level, msg = digest_size_status(digest_bytes)
    if not level:
        return []
    counts = (f"{_plural(n_active_pins, 'active pin')} · "
              f"{_plural(n_dossiers, 'active dossier')}")
    if level == 2:
        return [f"- ⚑⚑ digest {msg} — run /coach:housekeeping to resolve, "
                f"promote, or retire stale items ({counts})"]
    return [f"- ⚑ digest {msg} — corpus is accreting; consider "
            f"/coach:housekeeping ({counts})"]


def pinboard_size_nudge(n_active_pins):
    """Housekeeping flag when the ACTIVE pinboard crosses the aggregate
    threshold."""
    if n_active_pins <= ACTIVE_PINS_WARN_COUNT:
        return []
    return [f"- ⚑ pinboard holds {n_active_pins} active pins "
            f"(> {ACTIVE_PINS_WARN_COUNT}) — run /coach:housekeeping to "
            f"triage: resolve, promote, park, or retire"]


def onboarding_nudge(docs):
    """Housekeeping flag while an onboarding session is open: profile setup
    is unfinished."""
    return [f"- ⚑ {d['path']}{d['folder'].name}.md is open: profile setup is "
            f"unfinished. Remind the user once to run /coach:setup-profile"
            for d in docs
            if d["category"] == "coaching-sessions"
            and d["type"] == "onboarding"
            and d["status"] in OPEN_DOC_STATUSES]


def inbox_nudge(workspace):
    """Housekeeping flag while inbox/ holds unfiled items. An item is one
    top-level entry, file or folder."""
    n = len(_visible_entries(Path(workspace) / INBOX_DIR))
    if not n:
        return []
    return [f"- ⚑ {INBOX_DIR}/ holds {_plural(n, 'item')}: "
            f"file with /coach:add"]


def _workspace_rel(workspace, path):
    """(resolved path, workspace-relative path) for PATH, workspace-relative
    or absolute. The relative path is None when PATH lies outside the
    workspace."""
    ws = Path(workspace).resolve()
    p = (ws / str(path).strip()).resolve()
    return p, (p.relative_to(ws) if p.is_relative_to(ws) else None)


def _record_sidecar(workspace, path):
    """(year folder, sidecar) for a PATH under records/{YYYY}/: the sidecar
    that PATH names as itself, as the record's {stem}.{ext} file, as its
    file folder {stem}/ or as a file in that folder. The sidecar may not
    exist. None for any other path."""
    p, rel = _workspace_rel(workspace, path)
    parts = rel.parts if rel is not None else ()
    if parts[:1] != (RECORDS_DIR,) or len(parts) < 3:
        return None
    year, entry = p.parents[len(parts) - 3], Path(parts[2])
    in_folder = len(parts) > 3 or p.is_dir()
    return year, year / f"{entry.name if in_folder else entry.stem}.md"


def _read_row(workspace, path, command):
    """The row PATH (workspace-relative or absolute) names, for `show` and
    `validate --doc`: a pin (an existing .md under pins/), a record
    (`_record_sidecar`) or a doc (its folder or a file inside it). Under
    records/ only a sidecar is a doc, so a folder there never reads as a
    doc folder. Returns (row, is_pin), or None after an error message that
    names COMMAND."""
    p, rel = _workspace_rel(workspace, path)
    parts = rel.parts if rel is not None else ()
    if parts[:1] == (PINS_DIR,) and p.is_file() and p.suffix == ".md":
        return read_pin(p), True
    if parts[:1] == (RECORDS_DIR,):
        under = _record_sidecar(workspace, path)
        target = under[1] if under and under[1].is_file() else None
    else:
        target = resolve_doc_folder(workspace, path)
    if target is None:
        print(f"{command}: not a doc path (no pin file, record or ancestor "
              f"folder with a folder-named primary doc inside the "
              f"workspace): {path}", file=sys.stderr)
        return None
    return read_doc_meta(workspace, target), False


def _doc_folder_depth(parts):
    """The number of path parts (category included) of a doc folder under
    the category parts[0]: cat/{YEAR}/folder for year-nested categories,
    cat/folder otherwise. Dossiers use the lifecycle layout:
    dossiers/active/folder or dossiers/archive/{YEAR}/folder. None for a
    dossier path outside active/ and archive/ (misplaced)."""
    cat = parts[0]
    if cat == "dossiers":
        group = parts[1] if len(parts) > 1 else None
        if group not in DOSSIER_LIFECYCLE_DIRS:
            return None
        return 3 if group == DOSSIER_LIFECYCLE_DIRS[0] else 4
    return 3 if cat in YEAR_NESTED else 2


def _at_doc_folder_depth(rel):
    """True when the workspace-relative path sits where a doc folder of its
    category belongs (`_doc_folder_depth`)."""
    parts = rel.parts
    return (bool(parts) and parts[0] in CATEGORIES
            and len(parts) == _doc_folder_depth(parts))


def _is_layout_dir(rel):
    """True for a folder that groups doc folders: the workspace root, a
    category root, `dossiers/active`, `dossiers/archive`, or a {YEAR} folder
    directly under a year-nested category or under `dossiers/archive`."""
    parts = rel.parts
    if not parts:
        return True
    if len(parts) == 1:
        return parts[0] in CATEGORIES
    if len(parts) == 2 and parts[0] == "dossiers":
        return parts[1] in DOSSIER_LIFECYCLE_DIRS
    if not re.fullmatch(r"\d{4}", parts[-1]):
        return False
    parent = parts[:-1]
    return ((len(parent) == 1 and parent[0] in YEAR_NESTED)
            or parent == ("dossiers", DOSSIER_LIFECYCLE_DIRS[1]))


def resolve_doc_folder(workspace, path):
    """Resolve PATH (workspace-relative or absolute; a doc folder or any file
    inside one, attachments included) upward to an ancestor folder containing
    its folder-named primary doc ({folder}.md). The nearest such folder at
    doc-folder depth wins, so a folder note on a doc's `docs/` subfolder
    never makes that subfolder a doc. Without one, the nearest such folder
    that is not a layout folder: a doc at a wrong depth still resolves, so
    `validate --doc` can report its location. Returns the folder Path, or
    None when PATH lies outside the workspace or no doc marker is found."""
    ws = Path(workspace).resolve()
    p, _ = _workspace_rel(ws, path)
    fallback = None
    for cand in (p, *p.parents):
        if not cand.is_relative_to(ws):
            break
        if not (cand.is_dir() and (cand / primary_doc_name(cand)).is_file()):
            continue
        rel = cand.relative_to(ws)
        if _at_doc_folder_depth(rel):
            return cand
        if fallback is None and not _is_layout_dir(rel):
            fallback = cand
    return fallback


def _classify_doc_file(workspace, file_path):
    """Map a write target to (form, workspace-relative path). The form is a
    FORM_SCHEMAS key: 'session' | 'dossier' | 'record' | 'artifact' |
    'content' | 'pin' ('content' is a docs/*.md of a session or a dossier;
    'record' is a flat sidecar under records/; 'pin' is a flat
    lifecycle-item file under pins/), or None when the target is not a doc
    frontmatter file (attachments, a record's files, code, context/, a
    subfolder file, anything else).

    A file is the doc row iff its name equals `{parent-folder}.md` at the
    correct root depth. Session and dossier content files sit in
    {folder}/docs/. Any other .md (a non-primary root file, a file in another
    subfolder) is left to the user (not auto-processed) and classifies as
    None, matching the content readers. The corpus validator still surfaces
    the stray via _root_shape_violations. The path is None outside the
    workspace."""
    _, rel = _workspace_rel(workspace, file_path)
    return _doc_form(rel), rel


def _doc_form(rel):
    """The FORM_SCHEMAS key for a workspace-relative path, or None."""
    parts = rel.parts if rel is not None else ()
    if not parts or "attachments" in parts:
        return None
    # A doc-folder root file sits directly in its doc folder
    # (`_doc_folder_depth`). Session and dossier content lives one level
    # below the root, in {folder}/docs/; anything else deeper is a subfolder.
    cat = parts[0]
    if cat == RECORDS_DIR:
        # A record row: records/{YYYY}/{name}.md, a flat file like a pin.
        # A file in the record's file folder {stem}/ is not a row.
        if len(parts) == 3 and rel.name.endswith(".md"):
            return "record"
        return None
    if cat == PINS_DIR:
        # A pin row: pins/{category}/{YYYY}/{name}.md — a flat file, no
        # folder-named primary (the documented exception to the one-identity
        # rule). Only known categories classify; anything else under pins/ is
        # a stray that pins_shape_violations flags corpus-wide.
        if (len(parts) == 4 and parts[1] in PIN_CATEGORIES
                and rel.name.endswith(".md")):
            return "pin"
        return None
    folder_depth = _doc_folder_depth(parts)
    if folder_depth is None:
        return None
    root_depth = folder_depth + 1
    if (cat in CONTENT_FORMS
            and len(parts) == root_depth + 1 and parts[-2] == CONTENT_SUBDIR
            and rel.name.endswith(".md")):
        return "content"  # {folder}/docs/*.md, the content home
    if len(parts) != root_depth:
        return None
    name = rel.name
    if not name.endswith(".md"):
        return None
    if name != f"{parts[-2]}.md":  # name-match to the owning folder
        return None
    if cat not in CATEGORIES:
        return None
    return CONTENT_FORMS.get(cat, "artifact")


def _projected_file_text(workspace, tool_input):
    """The full text the target file WOULD have after a pending Write|Edit, plus
    whether this was a full-file Write and the pre-write on-disk text (the
    baseline). Returns (text, is_full_write, baseline_text). baseline_text is the
    current on-disk content for an Edit (used to suppress pre-existing violations
    the Edit doesn't introduce) and None for a full Write (which blocks on the
    whole projected row regardless). Returns (None, False, None) when the
    projection can't be computed (Edit against a missing file)."""
    fp = (tool_input or {}).get("file_path", "")
    if not fp:
        return None, False, None
    if "content" in tool_input:  # Write — full replacement
        return tool_input["content"], True, None
    current, err = _read_text(Path(workspace) / fp)
    if err:
        return None, False, None
    old_s = tool_input.get("old_string", "")
    new_s = tool_input.get("new_string", "")
    if not old_s:
        # An empty old_string is a no-op here (str.replace("", …) would prepend
        # new_s at the front). Match projected_context_bytes, which counts zero
        # occurrences for a falsy old_string, so the size and schema guards model
        # the same pending write identically.
        return current, False, current
    count = -1 if tool_input.get("replace_all") else 1
    return current.replace(old_s, new_s, count), False, current


def _closed_schema_violations(form, data, label):
    """The always-block subset: unknown frontmatter keys + an invalid status
    enum. Pure function of one parsed frontmatter dict, so it can be run on both
    the projected write and the pre-edit baseline to diff them."""
    v = _unknown_key_violations(label, form, data, FORM_SCHEMAS[form][1])
    statuses = PIN_STATUSES if form == "pin" else DOC_STATUSES
    status = data.get("status")
    if ("status" in FORM_SCHEMAS[form][1] and status is not None
            and str(status) not in statuses):
        v.append(f"{label}invalid status '{status}' "
                 f"(expected {'|'.join(statuses)})")
    return v


def schema_violations(form, fields, label, owner=None):
    """The one frontmatter schema check for primary docs, content files and
    pins: missing required keys, the status enum, date validity and unknown
    keys. `label` locates the file in each message. With `owner` set (the
    owning doc folder's name of a content file), `up` must name that folder
    instead of only being present. Pass `owner` for every content file."""
    required = FORM_SCHEMAS[form][0]
    if owner is not None:
        required = tuple(k for k in required if k != "up")
    v = [f"{label}missing required field '{field}'" for field in required
         if fields.get(field) is None or str(fields.get(field)).strip() == ""]
    if owner is not None and parse_wikilink(str(fields.get("up") or "")) != owner:
        v.append(f"{label}up: must name the owning doc folder; the line "
                 f'is: up: "[[{owner}]]"')
    v.extend(_closed_schema_violations(form, fields, label))
    for key in DATE_FIELDS:
        raw = fields.get(key)
        if raw not in (None, "") and _coerce_date(raw) is None:
            v.append(f"{label}invalid {key} '{raw}' (expected ISO YYYY-MM-DD)")
    return v


def _pending_blocking_violations(form, data, err, is_full_write, label,
                                 baseline=None, owner=None):
    """Blocking subset for a pending write. Closed-schema rules (unknown key,
    invalid status enum) block — there is no legitimate transient state where a
    doc carries an extra key or a bad enum — but on an incremental Edit only
    when the Edit *introduces* them: a violation already present in `baseline`
    (the pre-edit on-disk frontmatter) is left to the PostToolUse nudge / digest
    backstop, so an unrelated body Edit isn't trapped behind a pre-existing stray
    key (mirrors the size guard, which never blocks a non-worsening write).
    Completeness/format rules (missing required, bad date, unparseable
    frontmatter) block only on a full-file Write — a whole-row insert; on an Edit
    they fall to the nudge so mid-authoring states aren't fought. OWNER is
    the owning doc folder's name of a content file."""
    # A frontmatter-less file is not a content file; the parse-error denial
    # names where it goes.
    origin_hint = ("" if form != "content"
                   else " — only summary-fronted .md content files belong "
                   f"in the folder; {_ORIGIN_HINT}")
    if err:
        return [f"{label}{err}{origin_hint}"] if is_full_write else []
    if is_full_write:
        return schema_violations(form, data, label, owner)
    # Edit: block only on closed-schema violations the Edit introduces, not on
    # ones inherited from the file on disk. A None baseline means the on-disk
    # file was unparseable (a recovery Edit): no violation is attributable to
    # this edit, so all fall to the PostToolUse nudge / digest backstop.
    if baseline is None:
        return []
    pre = set(_closed_schema_violations(form, baseline, label))
    return [x for x in _closed_schema_violations(form, data, label)
            if x not in pre]


def _frontpage_body_violations(doc):
    """The dossier frontpage body is FIXED (FRONTPAGE_BODY): only the
    frontmatter row is customizable. Anything else — orientation prose, a
    stored file list, a folder-name H1 — is per-dossier authored state that
    drifts from docs/, so validate flags it (nudge-level; the pending guard
    never blocks on it). Comparison runs on the whitespace-normalized body,
    so editor-trimmed trailing whitespace or padding never trips it."""
    if doc["form"] != "dossier":
        return []
    text = _read_text(doc["primary"])[0]
    body = _doc_body(text) if text is not None else None
    if body is None:
        return []  # unreadable or unparseable: flagged by read_doc_meta
    if _normalized_body(body) != _normalized_body(FRONTPAGE_BODY):
        return [f"{doc['path']}: frontpage body diverges from the fixed shape "
                f"— exactly '# Contents' + the standard Dataview block with its "
                f"`//` fallback comment (templates/frontpage-template.md); only the "
                f"frontmatter row is customizable. Orientation belongs in the "
                f"docs/ files: reading order in filename sort, per-doc scope "
                f"in summary:"]
    return []


def _project_shape_violations(doc):
    """A project's documentation home is the primary doc's body
    (references/projects.md); this check flags a README.md at a project
    root, nudge-level."""
    if doc["form"] != "artifact":
        return []
    if (doc["folder"] / "README.md").is_file():
        return [f"{doc['path']}: stray README.md — project documentation "
                f"lives in the primary doc's body (one home; a README "
                f"drifts). Merge it into {primary_doc_name(doc['folder'])} "
                f"and delete the README"]
    return []


def _root_shape_violations(doc):
    """Folder-shape rules, structural: a session or dossier root holds
    exactly the folder-named primary doc, docs/ (all content .md), and
    attachments/. The rule follows the content down:
    docs/ itself holds content .md only, since the content readers glob
    docs/*.md and anything else there would be silently neither indexed nor
    flagged. Dotfiles are ignored.
    Studies/dashboards/toolbox are code projects — no shape constraints."""
    if doc["category"] not in CONTENT_FORMS:
        return []
    p = doc["path"]
    v = []
    hint = (f"a {doc['form']} root holds only the folder-named primary doc, "
            f"{CONTENT_SUBDIR}/, and attachments/; content .md files go in "
            f"{CONTENT_SUBDIR}/; {_ORIGIN_HINT}")
    subdirs, primary = (CONTENT_SUBDIR, "attachments"), primary_doc_name(doc["folder"])
    for entry in sorted(doc["folder"].iterdir()):
        name = entry.name
        if name.startswith("."):
            continue  # dotfiles (.DS_Store, .gitkeep, ...) are ignored
        if name in (subdirs if entry.is_dir() else (primary,)):
            continue
        v.append(f"{p}: stray root file '{name}' — {hint}")
    docs_dir = doc["folder"] / CONTENT_SUBDIR
    if docs_dir.is_dir():
        for entry in sorted(docs_dir.iterdir()):
            name = entry.name
            if name.startswith("."):
                continue
            if entry.is_dir() or not name.endswith(".md"):
                v.append(f"{p}: stray {CONTENT_SUBDIR}/ entry '{name}' — "
                         f"{CONTENT_SUBDIR}/ holds content .md files only; "
                         f"{_ORIGIN_HINT}")
    return v


def _wikilink_list_violations(workspace, label, field, values, own):
    """The one check for a wikilink list (`related:`, `supersedes:`) on a
    doc, a content file or a pin: each entry is a wikilink, does not point
    at OWN (the doc or pin the list belongs to), and resolves."""
    v = []
    for raw in values:
        slug = parse_wikilink(raw)
        if slug is None:
            v.append(f"{label}{field} entry is not a wikilink: {raw}; write "
                     f"it as \"[[name]]\" with the doc or pin name")
        elif slug == own:
            v.append(f"{label}{field} wikilink points at itself ([[{slug}]])")
        elif not resolve_wikilink(workspace, slug):
            v.append(f"{label}{field} wikilink does not resolve: [[{slug}]] "
                     f"(no doc or pin with that name)")
    return v


_WIKILINK_RE = re.compile(r"\[\[[^\[\]]+\]\]")


def _record_link_violations(workspace, doc):
    """Link direction for a record (references/linking.md): every wikilink
    in the sidecar, frontmatter and body, that resolves to a doc or pin
    names a record of the record's date or earlier. Fenced code blocks are
    exempt. A target that does not resolve is skipped: `related:` has its
    own dangling check, and a body link may name one of the record's files.
    A table cell writes the alias pipe as `\\|`."""
    if doc["form"] != "record":
        return []
    text = _read_text(doc["primary"])[0]
    links = _WIKILINK_RE.findall(_strip_code_fences(text or ""))
    v = []
    for slug in dict.fromkeys(
            parse_wikilink(link.replace("\\|", "|")) for link in links):
        hits = resolve_wikilink(workspace, slug) if slug else []
        if not hits:
            continue
        hit = hits[0]  # a doc folder, a record sidecar or a pin file
        is_record = _doc_form(hit.relative_to(Path(workspace))) == "record"
        when = read_doc_meta(workspace, hit)["date"] if is_record else None
        if not is_record or (when and doc["date"] and when > doc["date"]):
            v.append(f"{doc['path']}: wikilink [[{slug}]] breaks the link "
                     f"direction: a record links only to records of its "
                     f"date or earlier; link the record from the doc that "
                     f"uses it instead")
    return v


def _content_file_violations(workspace, doc):
    """Frontmatter rules for the content files (docs/) of a session or a
    dossier: one dialect for both. Summary and up are required; status and
    date are validated as a row; an optional doc-level `related:` holds
    wikilinks, dangling-checked like the primary doc's."""
    if doc["category"] not in CONTENT_FORMS:
        return []
    p = doc["path"]
    own = Path(doc["folder"]).name
    v = []
    for cf in read_content_files(doc["folder"]):
        name = cf["file"]
        if cf["errors"]:
            # the error message already names the file
            v.extend(f"{p}: {err}" for err in cf["errors"])
            continue
        label = f"{p}: content file '{name}': "
        v.extend(schema_violations("content", cf["fields"], label, own))
        v.extend(_frontmatter_budget_violations("content", cf["fields"], label))
        v.extend(_wikilink_list_violations(workspace, label, "related",
                                           cf["related"], own))
    return v


def _dated_name_date(name):
    """The date encoded in a `{YYMMDD}-{slug}` name (`260226-knee-load` →
    date(2026, 2, 26)), or None when the name isn't date-led. Used for the
    name ⇔ `date:` agreement check of pins and records. A YYMMDD that isn't
    a real calendar date reads as an undated name that merely starts with
    digits."""
    m = re.match(r"^(\d{2})(\d{2})(\d{2})-", name)
    if not m:
        return None
    try:
        return date(2000 + int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def _dated_name_violations(path, when, noun):
    """Name grammar of a flat dated file, a pin or a record (NOUN), at the
    workspace-relative PATH .../{YYYY}/{YYMMDD}-{slug}.md: the name prefix
    and the year folder agree with WHEN, the file's `date:`."""
    v = []
    file = Path(path)
    named = _dated_name_date(file.stem)
    if named is None:
        v.append(f"{path}: {noun} filename must be "
                 f"{{YYMMDD}}-{{slug}}.md, the prefix matching date: (the "
                 f"stem is the {noun}'s wikilink identity)")
    elif when is not None and when != named:
        v.append(f"{path}: filename dates it {named.isoformat()} but date: "
                 f"says {when.isoformat()}; the name and the field hold the "
                 f"same date. Correct date:, unless the name was wrong at "
                 f"intake (a rename changes every wikilink to the name)")
    year = file.parent.name
    if (when is not None and re.fullmatch(r"\d{4}", year)
            and str(when.year) != year):
        v.append(f"{path}: filed under {file.parent.as_posix()}/ but date: "
                 f"{when.isoformat()}; {noun}s are filed under the year of "
                 f"their date:")
    return v


def _dossier_period_violations(doc):
    """A declared `period:` literally prefixes the dossier folder name
    ({period}-{type}-{slug}). The value is free text, never parsed."""
    p, name, per = doc["path"], Path(doc["folder"]).name, doc["period"]
    if per is not None and not name.startswith(per + "-"):
        return [f"{p}: period: '{per}' but the folder name doesn't lead "
                f"with it — the temporal component prefixes the dossier "
                f"name ('{per}-...'); fix whichever is wrong (the name is "
                f"immutable, so prefer correcting period:)"]
    return []


def _dossier_lifecycle_violations(doc):
    """Location ⇔ lifecycle consistency for dossiers. The filesystem encodes
    state (active/ = operationally hot, archive/{YEAR} = closed), which can
    drift from the frontmatter — so validate keeps the two honest. Doc-scoped:
    these ride `validate --doc` (the write-time nudge) as well as the digest."""
    if doc["form"] != "dossier":
        return []
    parts = doc["path"].strip("/").split("/")
    p, status = doc["path"], doc["status"]
    if len(parts) < 3 or parts[1] not in DOSSIER_LIFECYCLE_DIRS:
        return [f"{p}: a dossier sits in active/ or archive/{{YEAR}}/; move "
                f"it to dossiers/active/"]
    v = []
    if parts[1] == DOSSIER_LIFECYCLE_DIRS[0]:
        if status in ARCHIVED_STATUSES:
            v.append(f"{p}: status '{status}' but the dossier sits in active/ — "
                     f"a closed thread belongs in archive/ (`coach_cli.py "
                     f"archive {p}` moves + stamps it; /coach:housekeeping "
                     f"sweeps these)")
        if doc["fields"].get("archived") is not None:
            v.append(f"{p}: carries an archived: stamp but sits in active/ — "
                     f"archival is a move + stamp, atomically; finish the move "
                     f"or drop the stamp")
    else:  # archive/{YEAR}/
        year, archived = parts[2], doc["archived"]
        if not re.fullmatch(r"\d{4}", year):
            v.append(f"{p}: archive/ holds only {{YEAR}} folders, found "
                     f"'{year}' — file archived dossiers under the year their "
                     f"thread closed (the year of their archived: date)")
        elif archived is not None and str(archived.year) != year:
            v.append(f"{p}: filed under archive/{year}/ but archived: "
                     f"{archived.isoformat()} — the destination is the year the "
                     f"thread closed: archive/{archived.year}/ (to file it under "
                     f"a different year, archive it with that close date)")
        if status not in ARCHIVED_STATUSES:
            v.append(f"{p}: status '{status}' but the dossier sits in "
                     f"archive/ — location and status must agree; move it back "
                     f"to active/ to reopen, or set status "
                     f"{'|'.join(ARCHIVED_STATUSES)}")
        if doc["fields"].get("archived") in (None, ""):
            v.append(f"{p}: archived dossier without an archived: date — the "
                     f"stamp says when the thread closed, and its year is "
                     f"what files the dossier under archive/{year}/")
    return v


def _frontmatter_budget_violations(form, fields, label):
    """Frontmatter terseness budgets: a pin's title ≤ PIN_TITLE_MAX_CHARS
    (with title-only auto-ingest the title IS the retrieval interface), the
    summary of every other form ≤ SUMMARY_MAX_CHARS. Frontmatter is an index,
    not the document: it rides in every session digest, so oversized fields
    are bloat. Lengths are measured on whitespace-normalized text (one_line),
    so YAML folding/indentation never distorts counts. FIELDS is the parsed
    frontmatter; LABEL locates the file."""
    if form == "pin":
        key, limit, hint = ("title", PIN_TITLE_MAX_CHARS,
                            "the title is the retrieval interface: state the "
                            "fact or constraint, telegraphically")
    else:
        key, limit, hint = ("summary", SUMMARY_MAX_CHARS,
                            "frontmatter is an index, not the document; move "
                            "detail to the body")
    value = fields.get(key)
    n = len(one_line(value)) if value is not None else 0
    if n <= limit:
        return []
    return [f"{label}{key} exceeds budget ({n} > {limit} chars) — {hint}"]


def _unknown_key_violations(prefix, form, keys, allowed):
    """Closed-schema check: any frontmatter key outside `allowed` is a
    violation. `prefix` already locates the file (doc path + optional content
    filename); `form` (a FORM_SCHEMAS key) selects the tailored hint and
    names the schema in the fallback message."""
    v = []
    for k in sorted(set(keys) - allowed, key=str):
        hint = _KEY_HINTS.get((form, k)) or _KEY_HINTS.get(k) or (
            f"not in the {form} frontmatter schema "
            f"(allowed: {', '.join(sorted(allowed))})")
        v.append(f"{prefix}unknown frontmatter key '{k}' — {hint}")
    return v


def doc_violations(workspace, doc):
    """All doc-scoped checks for one doc: required fields, status enums,
    date validity, dangling related:/supersedes:, a record's name and link
    direction, deprecated contents:, budgets, root shape, content files.
    Corpus-wide checks (tags, context/ size, pins, the shape of records/)
    live in collect_violations."""
    p = doc["path"]
    v = schema_violations(doc["form"], doc["fields"], f"{p}: ")
    own = Path(doc["folder"]).name
    for field in ("related", "supersedes"):
        v.extend(_wikilink_list_violations(
            workspace, f"{p}: ", field, _as_str_list(doc[field]), own))
    if doc["form"] == "record":
        v.extend(_dated_name_violations(p, doc["date"], "record"))
    v.extend(_record_link_violations(workspace, doc))
    v.extend(_frontmatter_budget_violations(doc["form"], doc["fields"], f"{p}: "))
    v.extend(_frontpage_body_violations(doc))
    v.extend(_project_shape_violations(doc))
    v.extend(_root_shape_violations(doc))
    v.extend(_content_file_violations(workspace, doc))
    v.extend(_fragment_violations(doc))
    v.extend(_dossier_period_violations(doc))
    v.extend(_dossier_lifecycle_violations(doc))
    return v


def pin_violations(workspace, pin):
    """All pin-scoped checks for one pin file. The dialect is uniform across
    every category: one closed key set, one status enum, name grammar
    {YYMMDD}-{slug}.md filed under the year of date:. Title budget:
    `_frontmatter_budget_violations`. The body is nudged in two tiers
    (PIN_BODY_NUDGE_CHARS / PIN_BODY_STRONG_CHARS), never cut — the flip
    log grows it legitimately, and the thread lives in session bodies."""
    p = pin["path"]
    v = schema_violations("pin", pin["fields"], f"{p}: ")
    # category: is the folder's frontmatter mirror — so an open pin file is
    # legible without its path. The folder stays authoritative; the key must
    # agree with it.
    if (pin["category"] and pin["category_key"]
            and pin["category_key"] != pin["category"]):
        v.append(f"{p}: category '{pin['category_key']}' does not match the "
                 f"folder (pins/{pin['category']}/) — the key mirrors the "
                 f"folder, which stays authoritative")
    v.extend(_frontmatter_budget_violations("pin", pin["fields"], f"{p}: "))
    if pin["body"]:
        n = len(one_line(pin["body"]))
        if n > PIN_BODY_STRONG_CHARS:
            v.append(f"{p}: body far exceeds the budget ({n} > "
                     f"{PIN_BODY_STRONG_CHARS} chars) — shorten it: the "
                     f"detail belongs in the session; the pin keeps the "
                     f"capsule and the flip log")
        elif n > PIN_BODY_NUDGE_CHARS:
            v.append(f"{p}: body is getting long ({n} > "
                     f"{PIN_BODY_NUDGE_CHARS} chars) — pins are light: can "
                     f"it shorten without losing the core?")
    v.extend(_dated_name_violations(p, pin["date"], "pin"))
    # up: must resolve to a doc, not to another pin.
    if pin["up"]:
        slug = parse_wikilink(pin["up"])
        if slug is None:
            v.append(f"{p}: up is not a wikilink: {pin['up']} — name the "
                     f"originating doc as \"[[folder-name]]\"")
        else:
            hits = resolve_wikilink(workspace, slug)
            if not hits:
                v.append(f"{p}: up wikilink does not resolve: [[{slug}]] "
                         f"(no doc with that name)")
            elif all(h.relative_to(Path(workspace)).parts[0] == PINS_DIR
                     for h in hits):
                v.append(f"{p}: up points at another pin ([[{slug}]]) — up "
                         f"names the originating primary doc; pin-to-pin "
                         f"edges go in related:")
    v.extend(_wikilink_list_violations(workspace, f"{p}: ", "related",
                                       pin["related"], pin["stem"]))
    return v


def pins_shape_violations(workspace):
    """Structural sweep of pins/: the only legal shape is
    pins/{known-category}/{YYYY}/{name}.md. Anything else — an unknown
    category dir, a file at the wrong depth, a non-.md, a non-year dir —
    would be silently neither indexed nor guarded, so it is flagged here
    (the same rationale as _root_shape_violations). Dotfiles are ignored."""
    root = Path(workspace) / PINS_DIR
    if not root.is_dir():
        return []
    v = []
    cats = ", ".join(PIN_CATEGORIES)
    for entry in sorted(root.iterdir()):
        if entry.name.startswith("."):
            continue
        if not entry.is_dir() or entry.name not in PIN_CATEGORIES:
            v.append(f"{PINS_DIR}/: stray entry '{entry.name}' — pins/ holds "
                     f"exactly the category folders ({cats})")
    for cat in PIN_CATEGORIES:
        cat_dir = root / cat
        if not cat_dir.is_dir():
            continue
        for entry in sorted(cat_dir.iterdir()):
            if entry.name.startswith("."):
                continue
            if not entry.is_dir() or not re.fullmatch(r"\d{4}", entry.name):
                v.append(f"{PINS_DIR}/{cat}/: stray entry '{entry.name}' — "
                         f"pins are filed as {{YYYY}}/{{YYMMDD}}-{{slug}}.md "
                         f"under the year of their date:")
                continue
            for f in sorted(entry.iterdir()):
                if f.name.startswith("."):
                    continue
                if f.is_dir() or not f.name.endswith(".md"):
                    v.append(f"{PINS_DIR}/{cat}/{entry.name}/: stray entry "
                             f"'{f.name}' — a pin is a flat .md file; there "
                             f"are no subfolders or attachments here")
    return v


def _record_year_violations(year):
    """Shape violations of one records/{YYYY}/ folder (`_record_entries`):
    a file or file folder without a sidecar of its stem is an orphan,
    neither indexed nor guarded; a record keeps one entry next to its
    sidecar, one file or the file folder; no file in the file folder
    carries the record's own name. The rest of a file folder is not
    checked."""
    where = f"{RECORDS_DIR}/{year.name}/"
    sidecars, entries = _record_entries(year)
    v = []
    for stem, found in sorted(entries.items()):
        names = [e.name + "/" * e.is_dir() for e in found]
        if stem not in sidecars:
            v.extend(f"{where}: orphan '{name}': no sidecar {stem}.md next "
                     f"to it; a record's file or file folder carries the "
                     f"name of its sidecar" for name in names)
            continue
        if len(names) > 1:
            v.append(f"{where}{stem}.md: several files next to the sidecar "
                     f"({', '.join(names)}): a record keeps one file as "
                     f"{{stem}}.{{ext}}, or all files in the file folder "
                     f"{{stem}}/")
        if (year / stem / f"{stem}.md").exists():
            v.append(f"{where}{stem}/{stem}.md: a file in the file folder "
                     f"carries the record's name, so [[{stem}]] is "
                     f"ambiguous in Obsidian; give the file a slug of its "
                     f"own")
    return v


def records_shape_violations(workspace):
    """Structural sweep of records/: the only legal shape is
    records/{YYYY}/{stem}.md, the sidecar, with the record's files next to
    it under the same stem (`_record_year_violations`). Dotfiles are
    ignored."""
    v = []
    for year in _visible_entries(Path(workspace) / RECORDS_DIR):
        if year.is_dir() and re.fullmatch(r"\d{4}", year.name):
            v.extend(_record_year_violations(year))
        else:
            v.append(f"{RECORDS_DIR}/: stray entry '{year.name}': records "
                     f"are filed as {{YYYY}}/{{YYMMDD}}-{{slug}}.md under the "
                     f"year of their date:")
    return v


def supersede_violations(workspace, docs):
    """Corpus-level integrity for `supersedes:` — a cross-doc check (target
    existence is already caught per-doc in doc_violations):
      (a) the target of a supersedes link should itself be status: superseded,
          or both the old and the new doc surface as live;
      (b) the supersedes chain must not cycle.
    """
    v = []
    by_folder = {Path(d["folder"]).resolve(): d for d in docs}
    target_of = {}
    for d in docs:
        if not d["supersedes"]:
            continue
        slug = parse_wikilink(d["supersedes"])
        matches = resolve_wikilink(workspace, slug) if slug else []
        if not matches:
            continue  # malformed/dangling — doc_violations flags it
        tgt = matches[0]
        src_res = Path(d["folder"]).resolve()
        target_of[src_res] = tgt.resolve()
        td = by_folder.get(tgt.resolve())
        if td is not None and td["status"] != "superseded":
            v.append(
                f"{d['path']}: supersedes {td['path']} but that doc's status is "
                f"'{td['status']}' (expected superseded — else both surface as live)"
            )
    # (b) cycle detection over the supersedes graph
    reported = set()
    for start in target_of:
        seen, node = [], start
        while node in target_of:
            if node in seen:
                cycle = seen[seen.index(node):] + [node]
                key = frozenset(cycle)
                if key not in reported:
                    reported.add(key)
                    names = " -> ".join(by_folder[n]["path"] for n in cycle
                                        if n in by_folder)
                    v.append(f"supersedes cycle: {names}")
                break
            seen.append(node)
            node = target_of[node]
    return v


def duplicate_slug_violations(workspace, prefix=""):
    """Corpus-level uniqueness of doc-folder leaf names, record stems AND
    pin stems: one shared namespace (`_iter_slugs`). A duplicate slug
    makes every [[link]] to it ambiguous (for the CLI and for Obsidian
    alike). The dated slug grammar makes collisions unlikely; this is the
    backstop. Only groups with a hit whose workspace-relative path starts
    with PREFIX are reported."""
    seen = {}
    for name, path in _iter_slugs(workspace):
        seen.setdefault(name, []).append(path)
    v = []
    for name, hits in sorted(seen.items()):
        if len(hits) < 2:
            continue
        # hits come from the workspace iterators, so they are always
        # workspace-prefixed and relative_to never raises
        where = [h.relative_to(Path(workspace)).as_posix()
                 + ("/" if h.is_dir() else "") for h in hits]
        if any(w.startswith(prefix) for w in where):
            v.append(f"duplicate doc slug '{name}' — wikilinks to it are "
                     f"ambiguous; rename one ({', '.join(where)})")
    return v


def duplicate_content_basename_violations(workspace, prefix=""):
    """Corpus-level uniqueness NUDGE for content-file basenames.
    Unlike primary docs (unique by construction), content files keep short
    human slugs (gym.md, swim.md) with no structural uniqueness guarantee —
    and none is needed: the frontmatter link index only ever targets primary
    docs, so no CLI resolution can break on a collision. What degrades is the
    Obsidian prose-link layer: a bare [[gym]] goes ambiguous, retroactively —
    links written before the second gym.md appeared can silently re-resolve.
    Warn-level by design (never in the write-time blocking subset); the
    remedy is a housekeeping rename of one file to a more specific slug.
    Only groups with a folder whose workspace-relative path starts with
    PREFIX are reported."""
    workspace = Path(workspace)
    seen = {}
    for d in _iter_doc_folders(workspace):
        rel = d.relative_to(workspace)
        # content files live only in the two substrates; a non-primary
        # .md in studies/dashboards/toolbox is unvalidated project material
        # and never warns
        if rel.parts[0] not in CONTENT_FORMS:
            continue
        for f in _content_paths(d):
            seen.setdefault(f.name, []).append(f"{rel.as_posix()}/")
    v = []
    for name, folders in sorted(seen.items()):
        if len(folders) > 1 and any(f.startswith(prefix) for f in folders):
            v.append(f"duplicate content-file basename '{name}' — bare "
                     f"[[{name.removesuffix('.md')}]] prose links are ambiguous "
                     f"in Obsidian; rename one file to a more specific slug and "
                     f"update prose links to the renamed file "
                     f"({', '.join(folders)})")
    return v


# Temporal-fragment basename checks. A dossier's fragment is the frontpage's
# declared `period:` (absent = no check); a session's is the primary doc's
# `date:` as YYMMDD. Both come from a frontmatter declaration, never from
# parsing the folder name. Rules: references/linking.md (basenames),
# references/dossiers.md (name grammar and `period:`).


def _temporal_fragment(doc):
    """(fragment, source key) a doc's docs/ basenames carry, or None.
    A dossier declares it in `period:`; a session's is its `date:` as YYMMDD.
    Missing or malformed values give None: requiredness and date validity
    are other checks' job."""
    if doc["form"] == "dossier" and doc["period"] is not None:
        return doc["period"], "period:"
    if doc["form"] == "session" and doc["date"] is not None:
        return doc["date"].strftime("%y%m%d"), "date:"
    return None


def _carries_fragment(stem, frag):
    """Containment check for the docs/-basename convention: the declared
    fragment appears in the stem on hyphen boundaries, so a basename carrying
    a NARROWER fragment that includes the declared one also passes."""
    return re.search(rf"(^|-){re.escape(frag)}(-|$)", stem) is not None


def _fragment_message(where, name, folder_name, fragment):
    frag, key = fragment
    stem = name.removesuffix(".md")
    return (f"{where}: content-file basename '{name}' carries no temporal "
            f"fragment — '{folder_name}' declares '{frag}' ({key}), so its "
            f"docs/ basenames carry it (name it '{stem}-{frag}.md'; another "
            f"folder's '{name}' would otherwise collide)")


def _fragment_violations(doc):
    """NUDGE for docs/ basenames on disk that lack the doc's temporal
    fragment. Same-typed sessions and dossiers recur by construction, so a
    fragment-less `run.md` collides with the next sibling's. Creation is
    blocked by `_pending_basename_violations`."""
    fragment = _temporal_fragment(doc)
    if fragment is None:
        return []
    return [_fragment_message(f"{doc['path']}{CONTENT_SUBDIR}/{f.name}",
                              f.name, doc["folder"].name, fragment)
            for f in _content_paths(doc["folder"])
            if not _carries_fragment(f.name.removesuffix(".md"), fragment[0])]


# Docs are referenced by bare wikilink on every prose surface; a literal
# category path is never a doc reference. Names are immutable, locations are
# not (archival moves dossier folders), so a path goes stale where [[name]]
# keeps resolving, and repairing it means editing settled docs. Records and
# pins share the wikilink namespace, so records/ and pins/ paths get the same
# treatment: one dialect.
# The lookbehind rejects a category dir quoted mid-path (a URL, a plugin
# path) while the optional ./ or ../ run keeps RELATIVE references in scope —
# the markdown-link form is the one that breaks silently after a rename.
_LITERAL_PATH_RE = re.compile(
    r"(?<![A-Za-z0-9_/-])(?:\.{1,2}/)*(?:%s)/[A-Za-z0-9._{}/-]+"
    % "|".join(CATEGORIES + (RECORDS_DIR, PINS_DIR)))


def _strip_code_fences(text):
    """Prose minus fenced code blocks (``` / ~~~): the literal-path scan
    surface. CLI/bash examples inside fences legitimately quote real paths."""
    out, fence = [], None
    for line in text.splitlines():
        s = line.lstrip()
        if fence is None and (s.startswith("```") or s.startswith("~~~")):
            fence = s[:3]
            continue
        if fence is not None:
            if s.startswith(fence):
                fence = None
            continue
        out.append(line)
    return "\n".join(out)


def literal_path_violations(workspace, prefix=""):
    """Corpus-level warn on literal doc-path references in prose — every
    `context/*.md` plus the bodies of primary docs, session/dossier content
    files, and pins. A path counts as a doc reference when a segment names
    an indexed doc slug, record stem or pin stem (so a stale path to a
    since-archived dossier still warns) or its leaf names a content-file
    basename.
    Warn-level by design (never in the write-time blocking subset); fenced
    code blocks are exempt, `attachments/...` relative links never match
    (no category prefix), and a path whose leaf carries a non-.md extension
    (`dashboards/x/index.html`, a PDF) names a file, not a doc — skipped.
    Placeholder paths (`{name}`, `{YEAR}`) are examples, skipped.
    Only files whose workspace-relative path starts with PREFIX are read;
    the slug and basename index always spans the corpus."""
    workspace = Path(workspace)
    names, basenames = set(), set()
    files = []  # (label, file, mode): mode picks the prose to scan
    for d in _iter_doc_folders(workspace):
        names.add(d.name)
        rel = d.relative_to(workspace).as_posix()
        files.append((f"{rel}/{primary_doc_name(d)}",
                      d / primary_doc_name(d), "body"))
        if rel.split("/")[0] not in CONTENT_FORMS:
            continue  # non-primary .md elsewhere is unvalidated project material
        for f in _content_paths(d):
            basenames.add(f.stem)
            files.append((f"{rel}/{CONTENT_SUBDIR}/{f.name}", f, "content"))
    files.extend((f"context/{f.name}", f, "text")
                 for f in sorted((workspace / "context").glob("*.md"))
                 if not f.name.startswith("."))
    for f in (*_iter_record_files(workspace), *_iter_pin_files(workspace)):
        names.add(f.stem)
        files.append((f.relative_to(workspace).as_posix(), f, "body"))
    v = []
    for label, f, mode in files:
        if not label.startswith(prefix):
            continue
        text = _read_text(f)[0]
        if text is None:
            continue
        prose = text if mode == "text" else _doc_body(text)
        if prose is None and mode == "content":
            prose = text
        if prose:
            v.extend(_literal_path_text_violations(label, prose, names, basenames))
    return v


def _literal_path_text_violations(label, text, names, basenames):
    """One warn per distinct (path, slug) literal doc path in TEXT. NAMES
    holds the doc slugs, record stems and pin stems, BASENAMES the
    content-file stems."""
    v, seen = [], set()
    for m in _LITERAL_PATH_RE.finditer(_strip_code_fences(text)):
        path = m.group(0).rstrip("/.")
        if "{" in path:
            continue
        segs = path.split("/")
        # a leaf with a non-.md extension names a file (index.html,
        # data.csv, a PDF) — project material or an attachment, not a
        # doc; no wikilink could stand in for it, so never a violation
        leaf = segs[-1]
        if "." in leaf and not leaf.endswith(".md"):
            continue
        segs = [s.removesuffix(".md") for s in segs]
        slug = next((s for s in segs if s in names), None)
        if slug is None and segs[-1] in basenames:
            slug = segs[-1]
        if slug is None or (path, slug) in seen:
            continue
        seen.add((path, slug))
        v.append(f"{label}: literal doc path '{path}' — reference docs "
                 f"by wikilink ([[{slug}]]); a literal path goes stale "
                 f"when the doc folder moves (archival), a wikilink "
                 f"keeps resolving")
    return v


def collect_violations(workspace, docs, issues, pins, pin_issues):
    v = list(issues) + list(pin_issues)
    for doc in docs:
        v.extend(doc_violations(workspace, doc))
    for pin in pins:
        v.extend(pin_violations(workspace, pin))
    v.extend(pins_shape_violations(workspace))
    v.extend(records_shape_violations(workspace))
    v.extend(tag_violations(docs, pins))
    v.extend(type_violations(docs))
    v.extend(duplicate_slug_violations(workspace))
    v.extend(duplicate_content_basename_violations(workspace))
    v.extend(supersede_violations(workspace, docs))
    v.extend(literal_path_violations(workspace))
    v.extend(context_size_violations(workspace))
    return v


# --- commands ----------------------------------------------------------------

def _section_text(header, lines):
    """The rendered text of one section — what _print_section emits, as a
    string. Used to measure the digest's own size before printing it."""
    return f"{header}\n\n" + ("\n".join(lines) if lines else "none")


def _print_section(header, lines):
    print(_section_text(header, lines))


def cmd_recent_sessions(workspace, n):
    docs, _ = load_corpus(workspace)
    _print_section(f"## Recent coaching sessions (last {n})",
                   render_recent_sessions(docs, n))
    return 0


def cmd_pins(workspace, category=None, status="active"):
    pins, _ = load_pins(workspace)
    matches = [p for p in pins
               if (category is None or p["category"] == category)
               and (status == "all" or p["status"] == status)]
    scope = category or "all categories"
    _print_section(f"## Pins — {scope} · status: {status} ({len(matches)})",
                   render_pins(matches))
    return 0


def _on_date(command, on):
    """The `--on` value of COMMAND as a date, today without one. Returns
    None, after an error message, when ON is not an ISO date."""
    when = _coerce_date(on) if on else date.today()
    if when is None:
        print(f"{command}: invalid --on date '{on}' (expected ISO "
              f"YYYY-MM-DD)", file=sys.stderr)
    return when


def _quoted_wikilink(value):
    """A wikilink argument as a YAML string: `[[slug]]` when VALUE parses as
    a wikilink, in bare or YAML-quoted form, else VALUE as given."""
    value = str(value).strip().strip("\"'")
    slug = parse_wikilink(value)
    return json.dumps(f"[[{slug}]]" if slug else value, ensure_ascii=False)


def cmd_create_pin(workspace, category, slug, title, up, body=None, on=None,
                   related=(), tags=()):
    """Mint one pin file atomically: naming grammar ({YYMMDD}-{slug}.md under
    the date's year) plus the closed-dialect frontmatter scaffold — same
    spirit as `archive`. The op owns getting the name right (the stem is the
    pin's immutable wikilink identity), guards the shared slug namespace,
    and refuses a pin that `pin_violations` flags, before any bytes land."""
    workspace = Path(workspace).resolve()
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
        print(f"create-pin: invalid slug '{slug}' — lowercase kebab-case "
              f"(a-z, 0-9, single hyphens)", file=sys.stderr)
        return 1
    if re.match(r"^\d{6}-", slug):
        print("create-pin: slug starts with a {YYMMDD}- prefix — the op adds "
              "the date prefix itself; pass the bare slug", file=sys.stderr)
        return 1
    title = one_line(title)
    when = _on_date("create-pin", on)
    if when is None:
        return 1
    stem = f"{when.strftime('%y%m%d')}-{slug}"
    if resolve_wikilink(workspace, stem):
        print(f"create-pin: slug '{stem}' is already taken — the stem is a "
              f"wikilink identity, unique across docs and pins",
              file=sys.stderr)
        return 1
    dest = workspace / PINS_DIR / category / str(when.year) / f"{stem}.md"
    lines = ["---",
             f"title: {json.dumps(title, ensure_ascii=False)}",
             f"date: {when.isoformat()}",
             f"category: {category}",
             "status: active",
             f"up: {_quoted_wikilink(up)}"]
    tag_list = [t.strip() for t in tags if t and t.strip()]
    if tag_list:
        lines.append("tags: [" + ", ".join(tag_list) + "]")
    if related:
        lines.append("related:")
        lines.extend(f"  - {_quoted_wikilink(r)}" for r in related)
    lines.append("---")
    if body:
        lines.append(body.strip())
    text = "\n".join(lines) + "\n"
    pin = read_pin(dest, text)
    violations = ([f"{pin['path']}: {e}" for e in pin["errors"]]
                  or pin_violations(workspace, pin))
    if violations:
        print("\n".join(f"create-pin: {v}" for v in violations),
              file=sys.stderr)
        return 1
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(text, encoding="utf-8")
    print(f"created {dest.relative_to(workspace)}")
    print(f"  [[{stem}]] · {category} · status: active")
    return 0


def cmd_active_dossiers(workspace):
    docs, _ = load_corpus(workspace)
    _print_section("## Active dossiers", render_active_dossiers(docs))
    return 0


def cmd_records(workspace):
    docs, _ = load_corpus(workspace)
    records = [d for d in docs if d["form"] == "record"]
    _print_section(f"## Records ({len(records)})", render_matches(records))
    return 0


def cmd_by_tag(workspace, tag):
    docs, _ = load_corpus(workspace)
    matches = [d for d in docs if tag in d["tags"]]
    lines = render_matches(matches)
    # session and dossier content files match too: tags make the individual
    # file findable without knowing which folder holds it
    cf_hits = [(d, cf) for d, cf in _content_entries(docs)
               if tag in cf["tags"]]
    if cf_hits:
        cf_hits.sort(key=lambda x: (x[0]["date"] or date.min,
                                    x[0]["folder"].name, x[1]["file"]),
                     reverse=True)
        lines.append("content files:")
        for d, cf in cf_hits:
            lines.append(f"- {d['path']}{cf['file']}")
            if cf["summary"]:
                lines.append(f"  {one_line(cf['summary'])}")
    # pins share the tag vocabulary — a tag pull surfaces the pinned facts
    # and constraints alongside the docs that discuss them
    pins, _ = load_pins(workspace)
    pin_hits = sorted_pins([p for p in pins if tag in p["tags"]])
    if pin_hits:
        lines.append("pins:")
        for p in pin_hits:
            lines.append(f"- {one_line(p['title'] or '(untitled)')} "
                         f"[{p['status']}]")
            lines.append(f"  {p['path']}")
    _print_section(
        f"## Docs tagged '{tag}' ({len(matches) + len(cf_hits) + len(pin_hits)})",
        lines)
    return 0


def cmd_by_type(workspace, type_):
    docs, _ = load_corpus(workspace)
    matches = [d for d in docs if d["type"] == type_]
    _print_section(f"## Docs of type '{type_}' ({len(matches)})", render_matches(matches))
    return 0


def cmd_tags(workspace):
    docs, _ = load_corpus(workspace)
    pins, _ = load_pins(workspace)
    counts = {}
    for d in docs:
        for t in d["tags"]:
            counts[t] = counts.get(t, 0) + 1
    for _, cf in _content_entries(docs):
        for t in cf["tags"]:
            counts[t] = counts.get(t, 0) + 1
    for p in pins:
        for t in p["tags"]:
            counts[t] = counts.get(t, 0) + 1
    ordered = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    _print_section(f"## Tags ({len(ordered)})", [f"{t} ({c})" for t, c in ordered])
    return 0


def render_show_pin(pin):
    """Full single-pin view: the frontmatter row plus the body."""
    lines = [f"## {pin['path']}", ""]
    lines.append(f"title: {one_line(pin['title']) if pin['title'] else None}")
    lines.append(f"category: {pin['category']}")
    lines.append(f"date: {fmt_date(pin)}")
    lines.append(f"status: {pin['status']}")
    lines.append(f"up: {pin['up']}")
    if pin["tags"]:
        lines.append("tags: " + ", ".join(pin["tags"]))
    if pin["related"]:
        lines.append("related:")
        lines.extend(f"  - {r}" for r in pin["related"])
    if pin["body"]:
        lines += ["", pin["body"]]
    return lines


def cmd_show(workspace, doc_path):
    found = _read_row(workspace, doc_path, "show")
    if found is None:
        return 1
    row, is_pin = found
    if row["errors"]:
        print("\n".join(f"{row['path']}: {e}" for e in row["errors"]),
              file=sys.stderr)
        return 1
    if is_pin:
        print("\n".join(render_show_pin(row)))
    else:
        print("\n".join(render_show(row, load_pins(workspace)[0])))
    return 0


def cmd_validate(workspace, doc_path=None):
    if doc_path is None:
        docs, issues = load_corpus(workspace)
        pins, pin_issues = load_pins(workspace)
        violations = collect_violations(workspace, docs, issues,
                                        pins, pin_issues)
    else:
        violations = _scoped_violations(workspace, doc_path)
        if violations is None:
            return 2
    if not violations:
        print(VALIDATE_CLEAN)
        return 0
    print("\n".join(violations))
    return 1


def _scoped_violations(workspace, doc_path):
    """`validate --doc`: the checks for one doc or pin, plus the corpus
    checks scoped to its path. A collision or a literal path is
    cheapest to fix while the writer has the context, and the write-time
    nudge runs this scoped form. A path under records/{YYYY}/ adds the
    shape sweep of that year folder, so a misnamed original is reported
    when the record is filed; without a sidecar the sweep is the whole
    answer. Returns None, after an error message, when DOC_PATH is neither
    a doc nor a pin."""
    under = _record_sidecar(workspace, doc_path)
    shape = _record_year_violations(under[0]) if under else []
    if shape and not under[1].is_file():
        return shape
    found = _read_row(workspace, doc_path, "validate")
    if found is None:
        return None
    row, is_pin = found
    if not is_pin and row["category"] is None:
        print(f"validate: not a doc path (folder is outside every doc "
              f"category): {doc_path}", file=sys.stderr)
        return None
    if row["errors"]:
        # same shape full validate gives broken rows (corpus issues)
        return [f"{row['path']}: {e}" for e in row["errors"]]
    check = pin_violations if is_pin else doc_violations
    prefix = row["path"]
    return (check(workspace, row)
            + duplicate_slug_violations(workspace, prefix=prefix)
            + duplicate_content_basename_violations(workspace, prefix=prefix)
            + literal_path_violations(workspace, prefix=prefix)
            + shape)


def _pending_basename_violations(workspace, rel, doc_folder):
    """Blocking basename check for a pending content-file write: a NEW
    docs/*.md must carry the temporal fragment of its doc folder DOC_FOLDER
    (`_temporal_fragment`). Enforced only at creation, before any prose
    links target the name; a file already on disk stays warn-level
    (`_fragment_violations`)."""
    target = Path(workspace) / rel
    if target.exists():
        return []
    folder = Path(workspace) / doc_folder
    fragment = _temporal_fragment(read_doc_meta(workspace, folder))
    if fragment is None or _carries_fragment(
            target.name.removesuffix(".md"), fragment[0]):
        return []
    return [_fragment_message(rel.as_posix(), target.name, folder.name,
                              fragment)]


def cmd_validate_pending(workspace):
    """Block-or-allow a pending doc write for the PreToolUse schema guard.
    Reads a Write|Edit payload on stdin, projects the target's frontmatter,
    and runs the blocking subset. Exit 2 blocks (mirrors check-context-size's
    severity code: the hook denies on 2); exit 0 stays out of the way."""
    try:
        tool_input = json.load(sys.stdin).get("tool_input", {})
    except (ValueError, TypeError):
        tool_input = {}
    fp = tool_input.get("file_path", "")
    form, rel = _classify_doc_file(workspace, fp)
    if form is None:
        print("validate: not a doc frontmatter file")
        return 0
    text, is_full_write, baseline_text = _projected_file_text(workspace, tool_input)
    if text is None:
        print("validate: could not project the pending write")
        return 0
    parse = lambda t: _parse_frontmatter_text(t, Path(fp).name)  # noqa: E731
    data, err = parse(text)
    # Pre-edit baseline (None on a full Write): closed-schema violations already
    # present here are not the Edit's fault, so they don't block it.
    baseline = parse(baseline_text)[0] if baseline_text is not None else None
    # A content file sits in {doc folder}/docs/.
    doc_folder = rel.parent.parent if form == "content" else None
    violations = _pending_blocking_violations(
        form, data, err, is_full_write, f"{rel.as_posix()}: ",
        baseline=baseline,
        owner=doc_folder.name if doc_folder is not None else None)
    if doc_folder is not None:
        violations.extend(
            _pending_basename_violations(workspace, rel, doc_folder))
    if not violations:
        print(VALIDATE_CLEAN)
        return 0
    print("\n".join(violations))
    return 2


def changed_file_violations(workspace, stamp):
    """Blocking violations in the files that changed after STAMP's mtime,
    for the Stop hook: every doc file and pin under TURN_CHECK_DIRS gets the
    full-Write subset of `_pending_blocking_violations` (the tool that wrote
    it is unknown, so the whole file is the write) plus the summary and pin
    title budgets. A change to a top-level
    context/*.md file adds the hard size limit on the context/ total, also
    when the turn made the total smaller. The basename fragment rule is left
    out: a file time cannot tell a new file from a changed one."""
    ws = Path(workspace)
    since = stamp.stat().st_mtime_ns
    changed = [f for d in TURN_CHECK_DIRS for f in sorted((ws / d).rglob("*.md"))
               if f.is_file() and f.stat().st_mtime_ns > since]
    violations = []
    for f in changed:
        rel = f.relative_to(ws)
        form = _doc_form(rel)
        if form is None:
            continue
        text, err = _read_text(f, rel.as_posix())
        data = None
        if err is None:
            data, err = _parse_frontmatter_text(text, f.name)
        owner = rel.parent.parent.name if form == "content" else None
        label = f"{rel.as_posix()}: "
        violations.extend(_pending_blocking_violations(
            form, data, err, True, label, owner=owner))
        if data is not None:
            violations.extend(_frontmatter_budget_violations(form, data, label))
    if any(f.parent == ws / "context" for f in changed):
        level, msg = context_size_status(ws)
        if level == 2:
            violations.append(msg)
    return violations


def cmd_validate_changed(workspace, stamp):
    """Exit 2 with the blocking violations of the files changed after
    STAMP's mtime (`changed_file_violations`), exit 0 when there are none."""
    if not stamp.is_file():
        print(f"validate: no stamp file: {stamp}", file=sys.stderr)
        return 2
    violations = changed_file_violations(workspace, stamp)
    if not violations:
        print(VALIDATE_CLEAN)
        return 0
    print("\n".join(violations))
    return 2


def _run_validate(args):
    """`validate` by its option: the pending write, the files changed since
    the stamp, or one doc or pin; the whole corpus without an option."""
    if args.pending:
        return cmd_validate_pending(args.workspace)
    if args.changed_since is not None:
        return cmd_validate_changed(args.workspace, args.changed_since)
    return cmd_validate(args.workspace, args.doc)


def _stamp_frontmatter(primary, updates):
    """Line-level edit of a primary doc's leading frontmatter block: for each
    (key, value) in `updates`, replace the existing top-level `key:` line or
    append a new one just before the closing ---. The body is never touched;
    keys not in `updates` keep their exact bytes (no YAML re-serialization,
    so comments and formatting survive)."""
    lines = primary.read_text(encoding="utf-8").splitlines(keepends=True)
    if not lines or not lines[0].rstrip("\n").rstrip() == "---":
        raise ValueError(f"{primary.name} has no leading frontmatter block")
    close = next((i for i in range(1, len(lines))
                  if lines[i].rstrip("\n").rstrip() == "---"), None)
    if close is None:
        raise ValueError(f"{primary.name} frontmatter block is not terminated")
    for key, value in updates.items():
        new_line = f"{key}: {value}\n"
        for i in range(1, close):
            # top-level scalar keys only (column 0) — an indented match would
            # be inside a nested structure, never status:/archived:
            if re.match(rf"{re.escape(key)}\s*:", lines[i]):
                lines[i] = new_line
                break
        else:
            lines.insert(close, new_line)
            close += 1
    primary.write_text("".join(lines), encoding="utf-8")


def cmd_archive(workspace, doc_path, archived_on=None):
    """Atomic archival of one dossier: frontmatter stamp (status to concluded
    unless already superseded, archived: date) + move to
    archive/{year of that date}. The folder name is immutable, so every
    wikilink to the dossier keeps resolving after the move. If the move fails
    the stamp is rolled back, so the two steps never split in-process; a hard
    crash between them is the only residual window, and the session-start
    validate backstop catches that drift.

    Both name forms archive — an endless (unprefixed) dossier closes like any
    other. The destination follows the close date, so `--on` is also how
    you file a thread under the year it was actually live (a January archival
    of a 2026 block plan: `--on 2026-12-31`)."""
    workspace = Path(workspace).resolve()
    folder = resolve_doc_folder(workspace, doc_path)
    if folder is None:
        print(f"archive: not a doc path (no ancestor folder with a folder-named "
              f"primary doc inside the workspace): {doc_path}", file=sys.stderr)
        return 2
    doc = read_doc_meta(workspace, folder)
    rel = folder.relative_to(workspace)
    if doc["category"] != "dossiers":
        print(f"archive: {rel}/ is not a dossier — only dossiers have the "
              f"active/archive lifecycle", file=sys.stderr)
        return 1
    if rel.parts[1:2] == ("archive",):
        print(f"archive: {rel}/ is already archived", file=sys.stderr)
        return 1
    if doc["errors"]:
        print("\n".join(f"archive: {doc['path']}: {e}" for e in doc["errors"]),
              file=sys.stderr)
        return 1
    when = _on_date("archive", archived_on)
    if when is None:
        return 1
    dest = workspace / "dossiers" / "archive" / str(when.year) / folder.name
    if dest.exists():
        print(f"archive: destination already exists: "
              f"{dest.relative_to(workspace)}/", file=sys.stderr)
        return 1
    updates = {"archived": when.isoformat()}
    if doc["status"] != "superseded":
        updates["status"] = "concluded"
    primary = folder / primary_doc_name(folder)
    original = primary.read_bytes()
    try:
        _stamp_frontmatter(primary, updates)
    except (ValueError, OSError) as e:
        print(f"archive: cannot stamp frontmatter — {e}", file=sys.stderr)
        return 1
    # The move is the second half of the op: guard it so a failed rename
    # (permissions, cross-device link, a race on the destination) doesn't
    # leave an archived:-stamped, concluded dossier stranded in active/.
    # On failure we restore the primary doc's exact original bytes and drop
    # the archive/{year}/ dir if this call is the one that created it, so the
    # op is all-or-nothing in-process.
    year_dir_existed = dest.parent.exists()
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        folder.rename(dest)
    except OSError as e:
        primary.write_bytes(original)
        if not year_dir_existed:
            try:
                dest.parent.rmdir()
            except OSError:
                pass
        print(f"archive: move to {dest.relative_to(workspace)}/ failed, "
              f"rolled back the frontmatter stamp — {e}", file=sys.stderr)
        return 1
    print(f"archived {rel}/ -> {dest.relative_to(workspace)}/")
    print(f"  status: {updates.get('status', doc['status'])} · "
          f"archived: {when.isoformat()}")
    print("  folder name unchanged — wikilinks keep resolving")
    return 0


def cmd_check_context_size(workspace, pending=False):
    """Exit code IS the severity: 0 within budget, 1 warn, 2 block. The
    context-size hooks map it to their event's output (PreToolUse deny on 2,
    PostToolUse nudge on 1)."""
    if pending:
        try:
            tool_input = json.load(sys.stdin).get("tool_input", {})
        except (ValueError, TypeError):
            tool_input = {}
        result = pending_context_size_level(workspace, tool_input)
        if result is None:
            print("context size: not a context/*.md write")
            return 0
        level, msg = result
    else:
        level, msg = context_size_status(workspace)
    if level == 0:
        print("context size: within budget")
        return 0
    print(msg)
    return level


def cmd_digest(workspace, n):
    docs, issues = load_corpus(workspace)
    pins, pin_issues = load_pins(workspace)
    if not docs and not issues and not pins and not pin_issues:
        print("No coaching-sessions exist yet — workspace corpus is empty.")
        return 0

    n_records = sum(1 for d in docs if d["form"] == "record")
    sections = [
        (f"## Recent coaching sessions (last {n})",
         render_recent_sessions(docs, n)),
        ("## Pinboard (active pins)", render_pinboard(pins)),
        ("## Active dossiers", render_active_dossiers(docs)),
        ("## Records", [f"{_plural(n_records, 'record')} on file"]),
        ("## Dashboards & tools", render_capabilities(docs)),
    ]

    n_active_pins = sum(1 for p in pins if p["status"] == "active")
    housekeeping = inbox_nudge(workspace) + onboarding_nudge(docs)
    # (a) pinboard growth — the aggregate threshold, one of the pinboard's
    #     two controls (the other is per-item admission approval).
    housekeeping.extend(pinboard_size_nudge(n_active_pins))
    # (b) validate violations
    housekeeping.extend(f"- validate: {v}" for v in collect_violations(
        workspace, docs, issues, pins, pin_issues))

    # (c) digest-size nudge — measure the digest that will actually be injected
    #     (sections + the housekeeping built so far), then prepend the nudge so
    #     corpus bloat surfaces every session, independent of review cadence.
    rendered = [_section_text(h, lines) for h, lines in sections]
    rendered.append(_section_text("## Housekeeping flags", housekeeping))
    digest_bytes = len("\n\n".join(rendered).encode("utf-8"))
    n_dossiers = sum(1 for d in docs
                     if d["category"] == "dossiers"
                     and d["status"] in OPEN_DOC_STATUSES)
    housekeeping = digest_size_nudge(
        digest_bytes, n_active_pins, n_dossiers) + housekeeping

    for h, lines in sections:
        _print_section(h, lines)
        print()
    _print_section("## Housekeeping flags", housekeeping)
    return 0


def build_parser():
    """The argparse parser: the one source of the commands and their help."""
    parser = argparse.ArgumentParser(
        prog="coach_cli",
        description="Query CLI for a coaching workspace. "
                    "This help text is the authoritative command reference — "
                    "use these commands instead of globbing/grepping doc "
                    "folders.",
        epilog="The SessionStart digest hook already injects "
               "recent-sessions + the pinboard (every active pin, titles "
               "only) + active-dossiers + the record count + the "
               "dashboards/tools index + "
               "housekeeping flags into every session — treat those as "
               "already-read and reach for this CLI only for deeper queries "
               "(`pins` adds bodies and the non-active statuses). "
               "`digest` and `check-context-size` are hook-internal "
               "(SessionStart and Write|Edit guards) — you normally never "
               "call them yourself.",
    )
    parser.add_argument("--workspace", type=Path, default=Path.cwd(),
                        help="workspace root (default: cwd)")
    sub = parser.add_subparsers(dest="command", required=True)

    def command(name, text, run):
        """One command: TEXT is its help, RUN takes the parsed arguments and
        returns the exit code."""
        p = sub.add_parser(name, help=text, description=text)
        p.set_defaults(func=run)
        return p

    p = command("recent-sessions", "path, date, type, status and summary of "
                                   "the last N coaching sessions",
                lambda a: cmd_recent_sessions(a.workspace, a.n))
    p.add_argument("--n", type=int, default=DEFAULT_RECENT_N,
                   help="number of sessions (default: %(default)s)")
    p = command("pins", "pin files WITH bodies (the digest's pinboard is "
                        "titles-only)",
                lambda a: cmd_pins(a.workspace, a.category, a.status))
    p.add_argument("--category", choices=PIN_CATEGORIES, default=None,
                   help="one category (default: all three)")
    p.add_argument("--status", choices=PIN_STATUSES + ("all",),
                   default="active",
                   help="pin status to list: 'parked' surfaces the dormant "
                        "set, 'all' lifts the filter (default: %(default)s)")
    p = command("create-pin",
                "mint one pin file atomically: {YYMMDD}-{slug}.md under the "
                "date's year, closed-dialect frontmatter scaffold; refuses a "
                "taken stem and a pin that breaks the per-pin rules",
                lambda a: cmd_create_pin(a.workspace, a.category, a.slug,
                                         a.title, a.up, a.body, a.on,
                                         a.related, a.tags))
    p.add_argument("category", choices=PIN_CATEGORIES)
    p.add_argument("slug",
                   help="bare kebab-case slug — the op adds the date prefix "
                        "(the stem is the pin's immutable wikilink identity)")
    p.add_argument("--title", required=True,
                   help=f"the fact / constraint / question — the retrieval "
                        f"interface (≤{PIN_TITLE_MAX_CHARS} chars)")
    p.add_argument("--up", required=True, metavar='"[[doc]]"',
                   help="wikilink to the originating primary doc")
    p.add_argument("--body", default=None,
                   help=f"optional terse body: context, stakes, evidence "
                        f"pointers (≤{PIN_BODY_NUDGE_CHARS} chars at birth)")
    p.add_argument("--on", default=None, metavar="YYYY-MM-DD",
                   help="creation date (default: today) — prefixes the name "
                        "and picks the {YYYY} folder")
    p.add_argument("--related", action="append", default=[],
                   metavar='"[[name]]"',
                   help="optional related wikilink (repeatable)")
    p.add_argument("--tag", action="append", default=[], dest="tags",
                   help="optional tag (repeatable) — same free-form corpus "
                        "vocabulary as doc tags (check `tags` first)")
    command("active-dossiers",
            "index of dossiers with `status: active|draft` "
            "(studies/dashboards/toolbox excluded — separate substrates)",
            lambda a: cmd_active_dossiers(a.workspace))
    command("records", "path, date, source and summary of every record, "
                       "newest first", lambda a: cmd_records(a.workspace))
    p = command("by-tag", "docs, content files and pins with the tag, "
                          "across all categories",
                lambda a: cmd_by_tag(a.workspace, a.tag))
    p.add_argument("tag")
    p = command("by-type", "docs matching a type, across all categories",
                lambda a: cmd_by_type(a.workspace, a.type))
    p.add_argument("type")
    command("tags", "tag corpus with usage counts — check before assigning "
                    "new tags", lambda a: cmd_tags(a.workspace))
    p = command("show",
                "one doc or pin in depth: the frontmatter row, each content "
                "file's frontmatter, the attachment names or a record's "
                "file names, and the pins that link the doc in all "
                "statuses, those linking by up: first, then those linking "
                "by related: only",
                lambda a: cmd_show(a.workspace, a.doc_path))
    p.add_argument("doc_path", help="a doc folder, a file inside it, a "
                                    "record or a pin file "
                                    "(workspace-relative or absolute)")
    p = command("validate",
                "schema violations, root-shape violations, record files "
                "without a sidecar, dangling links, a record's link "
                "direction, near-duplicate tags/types, "
                "duplicate doc slugs and content-file basenames, oversized "
                "context/ (exit 1 if any)",
                _run_validate)
    use = p.add_mutually_exclusive_group()
    use.add_argument("--doc", default=None, metavar="PATH",
                     help="runs the per-doc checks plus the corpus checks "
                          "scoped to this doc or pin; PATH is a doc folder, "
                          "any file inside it, a record or a pin file "
                          "(workspace-relative or absolute); exit 2 if PATH "
                          "is neither a doc nor a pin")
    use.add_argument("--pending", action="store_true",
                     help="read a Write|Edit hook payload on stdin and block "
                          "(exit 2) on a projected closed-schema violation, "
                          "for the PreToolUse guard")
    use.add_argument("--changed-since", default=None, type=Path,
                     metavar="FILE",
                     help="block (exit 2) on a blocking violation or a "
                          "summary or pin title over budget in a doc file or "
                          "pin, or on the context/ hard limit, for the files "
                          "changed after FILE's mtime; for the Stop hook")
    p = command("archive",
                "archive a dossier: stamp status + archived: date, then move "
                "it to archive/{year of that date} — a pure move, the name "
                "(and every wikilink to it) survives unchanged",
                lambda a: cmd_archive(a.workspace, a.doc_path, a.on))
    p.add_argument("doc_path", help="the dossier folder (or any file inside it)")
    p.add_argument("--on", default=None, metavar="YYYY-MM-DD",
                   help="date the thread closed, for the archived: stamp "
                        "(default: today); its year picks the archive/{YEAR}")
    p = command("digest", "composite digest (hook-internal: SessionStart)",
                lambda a: cmd_digest(a.workspace, a.n))
    p.add_argument("--n", type=int, default=DEFAULT_RECENT_N,
                   help="number of recent sessions (default: %(default)s)")
    p = command("check-context-size",
                "context/ size-budget severity, exit 0 ok / 1 warn / 2 block "
                "(hook-internal: Write|Edit guards)",
                lambda a: cmd_check_context_size(a.workspace, a.pending))
    p.add_argument("--pending", action="store_true",
                   help="read a Write|Edit hook payload on stdin and judge the "
                        "projected post-write size (for the PreToolUse guard)")

    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
