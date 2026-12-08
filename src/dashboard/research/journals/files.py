"""Journal file discovery, tables, figures, briefings and checks.

Part of :mod:`src.dashboard.research.journals` (split from one module; the package re-exports every name)."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from common.paths import repo_root

from src.shared.errors import JobError


def _id_from_path(path: str) -> str:
    return Path(path).stem.replace("_", "-") if path else ""


# --------------------------------------------------------------------- listing

def _journal_files(repo: Path | None = None) -> list[Path]:
    papers = (repo or repo_root()) / PAPERS_REL
    return [p for directory, pattern in ((journals_dir(repo), "*.md"), (papers, "journal-*.md"))
            for p in sorted(directory.glob(pattern)) if p.is_file() and p.name.lower() != "readme.md"]



def _rel(path: Path, repo: Path | None) -> str:
    try:
        return path.relative_to(repo or repo_root()).as_posix()
    except ValueError:
        return path.name


def parse_file(path: Path, repo: Path | None = None) -> dict:
    text = path.read_bytes().decode("utf-8")
    return parse_text(text, _rel(path, repo))


def list_journals(repo: Path | None = None) -> dict:
    out = []
    for path in _journal_files(repo):
        j = parse_file(path, repo)
        fm = j["front_matter"]
        out.append({"id": j["id"], "title": fm.get("title") or j["id"], "pipeline": fm.get("pipeline"),
                    "status": fm.get("status"), "baseline": fm.get("baseline"),
                    "candidate": fm.get("candidate"), "updated": fm.get("updated"),
                    "path": j["path"], "sessions": len(j["sessions"]),
                    "rows": sum(len(s["rows"]) for s in j["sessions"]), "errors": len(j["errors"]),
                    "warnings": len(j["warnings"])})
    return {"journals": out}


def _find(journal_id: str, repo: Path | None = None) -> tuple[Path, dict]:
    if not _ID_SAFE.fullmatch(journal_id or ""):
        raise JobError("journal id must be kebab-case", 400)
    for path in _journal_files(repo):
        j = parse_file(path, repo)
        if j["id"] == journal_id:
            return path, j
    raise JobError(f"no journal {journal_id!r}", 404)


def _tables(markdown: str) -> list[dict]:
    """Read each headed table, retaining its original column order and units."""
    lines = markdown.splitlines()
    title = ""
    result = []
    i = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        if line.startswith("### "):
            title = _strip_emphasis(line[4:])
        if not line.startswith("|") or i >= len(lines) or not _is_separator(split_row(lines[i])):
            continue
        columns = split_row(line)
        rows = []
        i += 1
        while i < len(lines) and lines[i].startswith("|"):
            cells = split_row(lines[i])
            if len(cells) == len(columns):
                rows.append([_strip_emphasis(cell) for cell in cells])
            i += 1
        result.append({"title": title, "columns": [_strip_emphasis(c) for c in columns], "rows": rows})
    return result


_IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}


def _figure_path(raw: str, repo: Path) -> Path | None:
    relative = Path(raw)
    if relative.is_absolute() or ".." in relative.parts or relative.suffix.lower() not in _IMAGE_TYPES:
        return None
    if relative.parts[:1] == ("runs",):
        from src.dashboard.research.runs import runs_root
        root = runs_root()
        relative = relative.relative_to("runs")
    else:
        root = repo.resolve()
        if not any(relative.is_relative_to(folder) for folder in ("docs/deck/assets", "game/art", "temp/renders")):
            return None
    path = root / relative
    # Screen records name a particular asset. Do not follow aliases into another library.
    if path.resolve() != path or re.search(
            r"(?:^|[/_.-])(?:t2|nsfw|keys|anchors?|refs?|references?|tattoos?)(?:[/_.-]|$)",
            str(path.parent).lower()) or "temp/ref-frames/" in path.as_posix().lower():
        return None
    if re.search(r"(?:^|[_.-])(?:t2|nsfw|anchor|tattoo|source-ref)(?:[_.-]|$)", path.name.lower()):
        return None
    return path


def _briefing(journal: dict, repo: Path) -> dict:
    sections = {s["heading"].casefold(): s["markdown"] for s in journal["sections"]}
    figures = []
    for table in _tables(sections.get("example figures", "")):
        for row in table["rows"]:
            record = dict(zip(table["columns"], row))
            raw = record.get("Figure path", "")
            digest = record.get("SHA-256 (prefix)", "")
            try:
                score = float(record.get("NudeNet max", ""))
            except ValueError:
                continue
            if (not 0 <= score < 0.4 or not re.fullmatch(r"[a-f0-9]{12,64}", digest)
                    or _figure_path(raw, repo) is None):
                continue
            figures.append({"path": raw, "digest": digest, "caption": record.get("What it demonstrates", ""),
                            "size": record.get("Size", ""), "score": score})
    notes = [s for s in journal["sections"] if s["heading"].casefold() in
             {"what worked", "dead ends", "lessons from sota", "open questions and future work"}]
    return {"metrics": _tables(sections.get("metric tables", "")),
            "queue": _tables(sections.get("experiment queue", "")), "figures": figures,
            "notes": [{"title": s["heading"], "markdown": s["markdown"]} for s in notes]}


def figure_image(journal_id: str, digest: str, repo: Path | None = None) -> tuple[bytes, str]:
    repo = repo or repo_root()
    figures = get_journal(journal_id, repo).get("briefing", {}).get("figures", [])
    for f in figures:
        if f["digest"] != digest:
            continue
        path = _figure_path(f["path"], repo)
        if path is not None and path.is_file():
            data = path.read_bytes()
            if hashlib.sha256(data).hexdigest().startswith(digest):
                return data, _IMAGE_TYPES[path.suffix.lower()]
    raise JobError("Screened figure unavailable or its contents have changed", 404)


def get_journal(journal_id: str, repo: Path | None = None) -> dict:
    path, journal = _find(journal_id, repo)
    root = repo or repo_root()
    if path.parent == root / PAPERS_REL:
        journal["briefing"] = _briefing(journal, root)
    return journal


def check_all(repo: Path | None = None) -> dict:
    """Validate every journal; the CI ``journals`` check requires 0 errors."""
    report = []
    for path in _journal_files(repo):
        j = parse_file(path, repo)
        report.append({"id": j["id"], "path": j["path"], "errors": j["errors"], "warnings": j["warnings"],
                       "rows": sum(len(s["rows"]) for s in j["sessions"])})
    return {"journals": report, "errors": sum(len(r["errors"]) for r in report)}


# Sibling imports come last so the modules can import each other in any order.
from .parse import (
    _ID_SAFE,
    PAPERS_REL,
    _is_separator,
    _strip_emphasis,
    journals_dir,
    parse_text,
    split_row,
)
