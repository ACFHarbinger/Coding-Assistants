"""Aging open-questions report over the lore docs (#299, from Kimi Cross's
round-9 idea in #269).

Scans the lore sources (``docs/design/bibles/*.md``, the character/elite/boss
briefs, ``game/data/world_map/world_map.json``) for open-question markers —
``TODO(overseer)``, ``[H]``, ``open`` (state-of-decision context or
question-noun only, so wardrobe prose stays out), ``?`` — and ages every hit
with ``git log -L n,n:<file>`` (one parallel call per line; the last commit
in the trace is the first commit that introduced the line). Groups questions
by their owning character (via the lore index brief
mapping; a brief shared by several characters becomes one joint group) or
region (the enclosing ``"id"`` in ``world_map.json``); the bibles and the
squad-2 roster doc get their own group. The open gaps ``lore_lint`` already
knows are merged in (age ``null``, sorted last).

Read-only; stdlib + git subprocesses only. The markdown summary prints to
stdout and is never written into the docs — this tool never writes lore
(roadmap rule 1).

CLI (from ``control/`` with ``PYTHONPATH=.``)::

    python3 -m src.dashboard.lore.open_questions [--repo PATH] [--json] [--top N]
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from common.paths import repo_root

from src.dashboard.lore import index as lore_index
from src.dashboard.lore import lint as lore_lint

REPO_ROOT = repo_root()

WORLD_MAP_REL = lore_index.WORLD_MAP_REL
BIBLES_REL = "docs/design/bibles"
CHARACTERS_DIR_REL = lore_index.CHARACTERS_DIR_REL

# Open-question markers. Order is stable and surfaced in reports.
# "open" only counts in an open-question context so wardrobe/anatomy prose
# ("an open shirt", "a narrow open midriff", "the mouth is open", "her Open
# pose") stays out: a state-of-decision verb directly before lowercase
# "open" (subject must not be a body/thing noun), or "open" directly before
# a question-noun. Calibrated against the current lore docs.
_STATE = (
    "is", "are", "was", "were", "be", "been", "being",
    "remain", "remains", "remained", "stay", "stays", "stayed",
    "keep", "keeps", "kept", "still", "mostly", "largely",
)
_STATE_ALT = "|".join(sorted(
    set(_STATE) | {verb.capitalize() for verb in _STATE}, key=len, reverse=True))
_COPULA = "is|are|was|were|Is|Are|Was|Were"
_BODY_OR_THING = (
    "mouth|hand|hands|eye|eyes|door|doors|coat|shirt|robe|jacket|fly|"
    "zipper|palm|lips|leg|legs"
)
_OPEN_NOUN = (
    r"question|questions|item|items|gap|gaps|point|points|issue|issues|"
    r"decision|decisions|slot|slots|mystery|mysteries"
)
_PROSE_OPEN = re.compile(
    rf"\b(?:{_BODY_OR_THING})\s+(?:{_COPULA})\s+\*{{0,2}}open\b", re.IGNORECASE)
_OPEN_STATE = re.compile(rf"\b(?:{_STATE_ALT})\s+\*{{0,2}}open\b")
_OPEN_NOUN_RE = re.compile(rf"\b[Oo]pen\s+\*{{0,2}}(?:{_OPEN_NOUN})\b")

MARKERS: tuple[tuple[str, "re.Pattern[str]"], ...] = (
    ("todo-overseer", re.compile(r"TODO\(overseer\)")),
    ("hypothesis", re.compile(r"\[H\]")),
    ("question-mark", re.compile(r"\?")),
)


def _open_marker(line: str) -> bool:
    """True when ``line`` uses "open" as an open question, not as prose."""
    if _PROSE_OPEN.search(line):
        return False
    return bool(_OPEN_STATE.search(line) or _OPEN_NOUN_RE.search(line))


# Meta-lines that only *name* the open-questions machinery (#311). They label,
# link to, or explain where open questions live; they are not questions.
_HEADING_LINE = re.compile(r"^ {0,3}#{1,6}\s")
_TOC_LINK = re.compile(r"^\s*(?:[-*+]|\d+\.)\s+\[[^\]]*\]\(#[^)]*\)\s*$")
_TABLE_OPEN_HEADER = re.compile(r"\|\s*What is open\s*\|", re.IGNORECASE)
_POINTER = re.compile(
    rf"\b[Oo]pen\s+(?:{_OPEN_NOUN})\s+(?:are|is)\s+(?:marked|in|listed|tracked)\b")


def _meta_kind(line: str) -> str | None:
    """Return why a Markdown line is meta (never a question), else None.

    - ``heading``: section titles ("## 11. Open decisions…", "### 9.6 Still
      open"); only "open" and "?" are dropped there, so a heading tagged
      ``[H]`` or ``TODO(overseer)`` still counts.
    - ``toc``: a table-of-contents bullet linking to an in-page anchor.
    - ``table-header``: a "| … | What is open |" column header.
    - ``pointer``: "Open items are marked `TODO(overseer)`", "open questions
      are in [doc] §6" — conventions and cross-references; all markers drop.
    """
    if _HEADING_LINE.match(line):
        return "heading"
    if _TOC_LINK.match(line):
        return "toc"
    if _TABLE_OPEN_HEADER.search(line):
        return "table-header"
    if _POINTER.search(line):
        return "pointer"
    return None


def _line_markers(line: str, *, is_json: bool) -> list[str]:
    hits = [name for name, pattern in MARKERS if pattern.search(line)]
    if _open_marker(line):
        hits.append("open")
    meta = None if is_json else _meta_kind(line)
    if meta == "pointer":
        return []
    if meta is not None:
        hits = [h for h in hits if h not in ("open", "question-mark")]
    return hits

_QUOTE = 140
_COMMIT_RE = re.compile(r"^([0-9a-f]{40})\x00(.+?)\x00(.*)$")
_JSON_ID_RE = re.compile(r'"id"\s*:\s*"([^"]+)"')
_MISSING_AGE = "9999"


class LoreQuestionsError(Exception):
    """The open-questions report cannot be built."""


def scan_sources(repo: Path) -> list[dict]:
    """Return every marker line in the lore sources, sorted by (file, line)."""
    repo = Path(repo)
    files: list[str] = []
    bibles = repo / BIBLES_REL
    if bibles.is_dir():
        files.extend(f"{BIBLES_REL}/{p.name}" for p in sorted(bibles.glob("*.md")))
    chars = repo / CHARACTERS_DIR_REL
    if chars.is_dir():
        files.extend(f"{CHARACTERS_DIR_REL}/{p.relative_to(chars).as_posix()}"
                     for p in sorted(chars.rglob("*.md")))
    if (repo / WORLD_MAP_REL).is_file():
        files.append(WORLD_MAP_REL)

    found: list[dict] = []
    headings: dict[str, list[tuple[int, str]]] = {}
    for rel in files:
        try:
            lines = (repo / rel).read_text(encoding="utf-8").splitlines()
        except OSError as exc:
            raise LoreQuestionsError(f"{rel}: cannot read: {exc}") from exc
        is_json = rel == WORLD_MAP_REL
        headings[rel] = [
            (i, line) for i, line in enumerate(lines) if line.startswith("#")
        ]
        last_id: str | None = None
        for i, line in enumerate(lines):
            if is_json:
                match = _JSON_ID_RE.search(line)
                if match:
                    last_id = match.group(1)
            hits = _line_markers(line, is_json=is_json)
            if not hits:
                continue
            anchor = "#" + rel.rsplit("/", 1)[-1]
            if not is_json:
                anchor = _nearest_anchor(headings[rel], i)
            found.append({
                "file": rel,
                "line": i + 1,
                "anchor": last_id if is_json else anchor,
                "quote": line.strip()[:_QUOTE],
                "markers": hits,
                "source": "json" if is_json else "doc",
            })
    return found


def _nearest_anchor(headings: list[tuple[int, str]], line_index: int) -> str:
    best = "#top"
    for index, text in headings:
        if index > line_index:
            break
        best = lore_index._anchor(text)
    return best


def _git_line_events(repo: Path, rel: str, line_numbers: list[int]) -> dict[int, dict]:
    """First commit that introduced each line, via ``git log -L n,n:rel``.

    One call per line (parallel); the last commit entry in the trace is the
    line's introduction, with exactly the semantics the issue names. Lines
    git cannot trace (not in history) map to ``None``.
    """
    unique = sorted(set(line_numbers))
    if not unique:
        return {}

    def trace(line_no: int) -> dict | None:
        command = [
            "git", "-C", str(repo), "log", "-L", f"{line_no},{line_no}:{rel}",
            "--no-color", "--encoding=UTF-8", "--format=%H%x00%aI%x00%s",
        ]
        try:
            proc = subprocess.run(command, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=60)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise LoreQuestionsError(f"{rel}:{line_no}: git log -L failed: {exc}") from exc
        if proc.returncode != 0:
            raise LoreQuestionsError(
                f"{rel}:{line_no}: git log -L failed: {proc.stderr.strip()[:200]}")
        last: dict | None = None
        for line in proc.stdout.splitlines():
            match = _COMMIT_RE.match(line)
            if match:
                last = {"commit": match.group(1)[:8],
                        "date": match.group(2),
                        "subject": match.group(3)}
        return last

    workers = min(8, len(unique))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(trace, unique))
    return dict(zip(unique, results))


def _owners_by_file(index: dict) -> dict[str, list[tuple[str, str]]]:
    owners: dict[str, list[tuple[str, str]]] = {}
    for char in index.get("characters", []):
        brief = char.get("brief")
        if isinstance(brief, dict) and brief.get("file"):
            owners.setdefault(brief["file"], []).append((char["id"], char.get("name") or char["id"]))
    return owners


def _world_map_groups(index: dict) -> dict[str, tuple[str, str]]:
    """Map enclosing world_map.json ``id`` -> (group id, label) for regions
    and buildings (buildings report under their region)."""
    groups: dict[str, tuple[str, str]] = {}
    for region in index.get("regions", []):
        rid = region.get("id")
        if not rid:
            continue
        label = region.get("title") or rid
        groups[rid] = (rid, label)
        for building in region.get("buildings") or []:
            bid = building.get("id")
            if bid:
                groups[bid] = (rid, label)
    return groups


def _entry_group(entry: dict, owners: dict[str, list[tuple[str, str]]],
                 world_map: dict[str, tuple[str, str]]) -> tuple[str, str]:
    rel = entry["file"]
    if entry["source"] == "json":
        target = world_map.get(str(entry.get("anchor")))
        if target:
            return target
        return ("world_map", "world_map.json")
    shared = owners.get(rel)
    if shared:
        if len(shared) == 1:
            return shared[0]
        ids = sorted(cid for cid, _ in shared)
        names = " + ".join(name for _, name in sorted(shared, key=lambda pair: pair[0]))
        return ("+".join(ids), f"{names} (shared brief)")
    return (Path(rel).stem, Path(rel).stem.replace("_", " "))


def _sort_key(entry: dict) -> tuple:
    age = entry.get("age")
    date = age["date"] if age else _MISSING_AGE
    return (date, entry["file"], entry["line"])


def build_report(repo: Path) -> dict:
    """Build the open-questions report for the checkout at ``repo``."""
    repo = Path(repo)
    entries = scan_sources(repo)
    by_file: dict[str, list[int]] = {}
    for entry in entries:
        by_file.setdefault(entry["file"], []).append(entry["line"])
    ages: dict[str, dict[int, dict]] = {}
    for rel, lines in by_file.items():
        ages[rel] = _git_line_events(repo, rel, lines)
    for entry in entries:
        entry["age"] = ages.get(entry["file"], {}).get(entry["line"])

    index: dict | None = None
    lint_ok = True
    lint_error: str | None = None
    try:
        index = lore_index.build_index(repo)
    except lore_index.LoreIndexError as exc:
        lint_ok = False
        lint_error = f"index not servable: {exc}"
    owners = _owners_by_file(index) if index else {}
    world_map = _world_map_groups(index) if index else {}

    grouped: dict[str, dict] = {}
    for entry in entries:
        gid, label = _entry_group(entry, owners, world_map)
        group = grouped.setdefault(gid, {"id": gid, "label": label, "questions": []})
        group["questions"].append(entry)

    lint_report = lore_lint.lint(repo)
    lint_gaps = lint_report.get("gaps") or []
    names = {c["id"]: c.get("name") or c["id"] for c in (index or {}).get("characters", [])}
    brief_files = {
        c["id"]: (c.get("brief") or {}).get("file")
        for c in (index or {}).get("characters", []) if isinstance(c.get("brief"), dict)
    }
    # Lint findings may key a character or region by an alias id; fold those
    # onto the canonical id (and its group) so one entity gets one group.
    alias_of: dict[str, str] = {}
    for char in (index or {}).get("characters", []):
        for alias in char.get("aliases") or []:
            alias_of[alias] = char["id"]
    for region in (index or {}).get("regions", []):
        for alias in region.get("aliases") or []:
            alias_of[alias] = region["id"]

    def lint_group(gap: dict) -> tuple[str, str]:
        cid = gap.get("character")
        if cid:
            cid = alias_of.get(cid, cid)
            brief_file = brief_files.get(cid)
            if brief_file and brief_file in owners:
                return _entry_group({"file": brief_file, "source": "doc"},
                                    owners, world_map)
            # No brief: key by display name so alias-pair duplicates of the
            # same figure (e.g. bailiff / cord_bound_bailiff) fold into one
            # lint group instead of two.
            name = names.get(cid, cid)
            return (f"char:{name}", name)
        rid = gap.get("region")
        if rid:
            rid = alias_of.get(rid, rid)
            return world_map.get(rid, (rid, rid))
        return ("lint", "lint (unattributed)")

    for gap in lint_gaps:
        gid, label = lint_group(gap)
        item = {
            "file": gap.get("file"),
            "line": None,
            "anchor": None,
            "quote": f"[{gap['rule']}] {gap['message']}"[:_QUOTE],
            "markers": ["lint-gap"],
            "source": "lint",
            "age": None,
        }
        if gid in grouped:
            grouped[gid]["questions"].append(item)
        else:
            grouped[gid] = {"id": gid, "label": label, "questions": [item]}

    groups = list(grouped.values())
    for group in groups:
        group["questions"].sort(key=_sort_key)
        ages_only = [q["age"]["date"] for q in group["questions"] if q.get("age")]
        group["oldest"] = min(ages_only) if ages_only else None
    groups.sort(key=lambda g: (g["oldest"] or _MISSING_AGE, g["id"]))

    head = _head_sha(repo)
    marker_counts = {name: 0 for name, _ in MARKERS}
    marker_counts["open"] = 0
    marker_counts["lint-gap"] = 0
    total = 0
    for group in groups:
        for question in group["questions"]:
            total += 1
            for marker in question["markers"]:
                marker_counts[marker] = marker_counts.get(marker, 0) + 1
    return {
        "head": head,
        "files_scanned": len(by_file),
        "groups": groups,
        "counts": {
            "questions": total,
            "groups": len(groups),
            "aged": sum(1 for g in groups for q in g["questions"] if q.get("age")),
            "markers": marker_counts,
            "lint_gaps": len(lint_gaps),
        },
        "lint_ok": bool(lint_report.get("ok")) and lint_error is None,
        "lint_error": lint_error,
    }


def _head_sha(repo: Path) -> str | None:
    try:
        proc = subprocess.run(["git", "-C", str(repo), "rev-parse", "--short=8", "HEAD"],
                              capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return proc.stdout.strip() or None if proc.returncode == 0 else None


def summary_markdown(report: dict, *, top: int = 0) -> str:
    """Render the markdown summary (printed, never committed as lore)."""
    counts = report["counts"]
    lines = [
        f"# Lore open questions — {counts['questions']} questions, "
        f"{counts['groups']} groups (head {report.get('head') or '?'}, "
        f"{report['files_scanned']} files scanned)",
        "",
        "Markers: TODO(overseer), [H], open (state-of-decision context or "
        "question-noun only), \"?\". Age = first commit that introduced the "
        "line. Oldest first.",
        f"Lint gaps merged: {counts['lint_gaps']} (lint_ok={report['lint_ok']}"
        + (f", {report['lint_error']}" if report.get("lint_error") else "") + ").",
        "",
    ]
    questions = [(g, q) for g in report["groups"] for q in g["questions"]]
    questions.sort(key=lambda pair: _sort_key(pair[1]))
    if top > 0:
        for group in report["groups"]:
            lines.append(f"- **{group['label']}**: {len(group['questions'])} open "
                         f"(oldest {group['oldest'] or '?'})")
        lines += ["", f"## {min(top, len(questions))} oldest open questions", ""]
        for group, question in questions[:top]:
            lines.append(_question_line(group, question))
        return "\n".join(lines) + "\n"
    for group in report["groups"]:
        lines.append(f"## {group['label']} — {len(group['questions'])} open "
                     f"(oldest {group['oldest'] or 'unknown'})")
        for question in group["questions"]:
            lines.append(_question_line(group, question))
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _question_line(group: dict, question: dict) -> str:
    age = question.get("age")
    when = age["date"][:10] if age else "unaged"
    who = f"`{age['commit']}`" if age else "`lint`"
    where = f"{question['file']}:{question['line']}" if question.get("line") else (question.get("file") or group["id"])
    markers = ",".join(question["markers"])
    quote = question["quote"].replace("`", "'")
    return f"- {when} {who} `{where}` [{markers}] {quote}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Aging open-questions report (#299)")
    parser.add_argument("--repo", default=str(REPO_ROOT), help="checkout to scan")
    parser.add_argument("--json", action="store_true", help="print the JSON report")
    parser.add_argument("--top", type=int, default=0,
                        help="print only the N oldest questions plus group counts")
    args = parser.parse_args(argv)

    report = build_report(Path(args.repo).resolve())
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(summary_markdown(report, top=args.top), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
