"""Research journals (docs/design/journals/*.md): parse, list, validate and append.

The format is described in ``docs/design/journals/README.md``. The dashboard reads a
journal as front matter, level-2 sections, dated log sessions and one 8-column
experiment table per session. Appends splice new lines into the file and leave every
other byte as it was; the write goes to a temp file that is renamed over the journal.

Routes (control/src/dashboard/api.py): ``GET /research/journals``,
``GET /research/journals/<id>``, ``POST /research/journals/<id>/sessions`` and
``POST /research/journals/<id>/rows`` (the two POSTs are overseer routes).
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import re
import sys
import tempfile
import threading
import unicodedata
from pathlib import Path

from src.artlab.jobs import JobError, repo_root

JOURNALS_REL = Path("docs/design/journals")
PAPERS_REL = Path("docs/moon/research")
COLUMNS = ("ID", "Base", "Shots", "Change", "DEV", "EVAL", "Verdict", "Run")
VERDICTS = ("keep", "drop", "candidate", "locked", "invalid", "pending", "superseded")
EM_DASH = "—"
_MINUS = "−"

_FENCE = re.compile(r"^\s*(```|~~~)")
_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_SESSION = re.compile(r"^(\d{4}-\d{2}-\d{2})\s*·\s*(.+)$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_SCORE = re.compile(
    r"^\s*([+\-−]?\d+(?:\.\d+)?)\s*(?:\(\s*([+\-−±]?\s*\d+(?:\.\d+)?)\s*\))?\s*$")
_EMPTY_CELL = {"", EM_DASH, "-", "–"}
_WORD = re.compile(r"[a-z]+")
_ID_SAFE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")

_WRITE_LOCK = threading.Lock()


# --------------------------------------------------------------------- helpers

def journals_dir(repo: Path | None = None) -> Path:
    return (repo or repo_root()) / JOURNALS_REL


def _strip_emphasis(text: str) -> str:
    """Drop markdown bold/italic markers and backticks around a cell value."""
    out = text.strip()
    out = out.replace("`", "")
    out = re.sub(r"(\*\*|__)(.*?)\1", r"\2", out)
    out = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"\1", out)
    return out.strip()


def slug(text: str) -> str:
    """GitHub-style heading anchor (lowercase, punctuation dropped, spaces to dashes)."""
    text = _strip_emphasis(text).lower()
    kept = []
    for ch in text:
        if ch in "-_ " or ch.isalnum() or unicodedata.category(ch).startswith(("L", "N", "M")):
            kept.append(ch)
    return "".join(kept).replace(" ", "-")


def split_row(line: str) -> list[str]:
    """Split a markdown table row on unescaped pipes outside code spans."""
    body = line.strip()
    body = body.removeprefix("|")
    if body.endswith("|") and not body.endswith("\\|"):
        body = body[:-1]
    cells, buf, in_code, i = [], [], False, 0
    while i < len(body):
        ch = body[i]
        if ch == "\\" and i + 1 < len(body) and body[i + 1] == "|":
            buf.append("|")
            i += 2
            continue
        if ch == "`":
            in_code = not in_code
        if ch == "|" and not in_code:
            cells.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
        i += 1
    cells.append("".join(buf).strip())
    return cells


def _is_separator(cells: list[str]) -> bool:
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", c.strip() or "x") for c in cells)


def _number(raw: str) -> float:
    return float(raw.replace(_MINUS, "-").replace(" ", "").replace("±", ""))


def parse_score(cell: str) -> tuple[dict | None, str | None]:
    """Return ``({value, delta, text}, None)``, ``(None, None)`` for ``—``, or ``(None, error)``."""
    plain = _strip_emphasis(cell)
    if plain in _EMPTY_CELL:
        return None, None
    m = _SCORE.match(plain)
    if not m:
        return None, f"score {cell!r} is not a number with an optional (delta), or {EM_DASH}"
    value = _number(m.group(1))
    delta = _number(m.group(2)) if m.group(2) is not None else None
    return {"value": value, "delta": delta, "text": cell}, None


def parse_verdict(cell: str) -> str | None:
    for word in _WORD.findall(_strip_emphasis(cell).lower()):
        if word in VERDICTS:
            return word
    return None


def _scalar(raw: str):
    value = re.sub(r"\s+#.*$", "", raw).strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    if value in {"", "~", "null", "Null", "NULL"}:
        return None
    return value


# --------------------------------------------------------------------- parsing

def parse_text(text: str, path: str = "") -> dict:
    """Parse one journal. Never raises on content; problems go to ``errors``."""
    lines = text.splitlines()
    errors: list[dict] = []
    warnings: list[dict] = []

    def err(line: int, message: str) -> None:
        errors.append({"line": line, "message": message})

    front: dict = {}
    start = 0
    if lines and lines[0].strip() == "---":
        end = None
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                end = i
                break
        if end is None:
            err(1, "front matter is not closed with ---")
        else:
            for i in range(1, end):
                raw = lines[i]
                if not raw.strip() or raw.lstrip().startswith("#"):
                    continue
                key, sep, value = raw.partition(":")
                if not sep or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*", key.strip()):
                    err(i + 1, f"front matter line is not 'key: value': {raw.strip()!r}")
                    continue
                front[key.strip()] = _scalar(value)
            start = end + 1
    else:
        err(1, "journal must start with a --- front matter block")
    jid = front.get("journal")
    if lines and not errors:
        if not jid:
            err(1, "front matter has no 'journal' id")
        elif not _ID_SAFE.fullmatch(str(jid)):
            err(1, f"journal id {jid!r} must be kebab-case")
        if not front.get("title"):
            err(1, "front matter has no 'title'")
        if front.get("updated") and not _DATE.fullmatch(str(front["updated"])):
            err(1, "front matter 'updated' must be YYYY-MM-DD")

    # Headings outside code fences.
    headings: list[tuple[int, int, str]] = []  # (index, level, text)
    in_fence = False
    for i in range(start, len(lines)):
        if _FENCE.match(lines[i]):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = _HEADING.match(lines[i])
        if m:
            headings.append((i, len(m.group(1)), m.group(2)))

    used: dict[str, int] = {}

    def anchor_for(text_: str) -> str:
        base = slug(text_)
        n = used.get(base, 0)
        used[base] = n + 1
        return base if n == 0 else f"{base}-{n}"

    anchors = {idx: anchor_for(t) for idx, _lvl, t in headings}

    sections = []
    level2 = [(idx, t) for idx, lvl, t in headings if lvl == 2]
    for n, (idx, title) in enumerate(level2):
        nxt = next((h for h, lvl, _ in headings if h > idx and lvl <= 2), len(lines))
        body = "\n".join(lines[idx + 1:nxt]).strip("\n")
        sections.append({"heading": title, "anchor": anchors[idx], "level": 2,
                         "line": idx + 1, "markdown": body, "_start": idx, "_end": nxt})

    sessions = []
    log = next((s for s in sections if s["heading"].strip().lower() == "log"), None)
    seen_ids: dict[str, int] = {}
    if log is None and lines and front:
        err(1, "journal has no '## Log' section")
    if log is not None:
        subs = [(idx, lvl, t) for idx, lvl, t in headings
                if log["_start"] < idx < log["_end"] and lvl == 3]
        for k, (idx, _lvl, title) in enumerate(subs):
            end = subs[k + 1][0] if k + 1 < len(subs) else log["_end"]
            m = _SESSION.match(title.strip())
            if not m:
                err(idx + 1, f"log session heading must be '### YYYY-MM-DD · title': {title!r}")
            elif not _valid_date(m.group(1)):
                err(idx + 1, f"log session date {m.group(1)} is not a real date")
            session = _parse_session(lines, idx, end, title, anchors[idx], m, err, warnings, seen_ids)
            sessions.append(session)

    for s in sections:
        s.pop("_start")
        s.pop("_end")
    return {"id": str(jid) if jid else _id_from_path(path), "path": path, "front_matter": front,
            "sections": sections, "sessions": sessions, "errors": errors, "warnings": warnings}


def _valid_date(value: str) -> bool:
    try:
        _dt.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _parse_session(lines, idx, end, title, anchor, m, err, warnings, seen_ids) -> dict:
    rows = []
    table_start = None  # line index of the experiment table header
    narrative_lines = []
    in_fence = False
    i = idx + 1
    while i < end:
        line = lines[i]
        if _FENCE.match(line):
            in_fence = not in_fence
        if not in_fence and line.lstrip().startswith("|"):
            # A table: is it the experiment table?
            j = i
            while j < end and lines[j].lstrip().startswith("|"):
                j += 1
            header = [c.strip() for c in split_row(lines[i])]
            if [c.lower() for c in header] == [c.lower() for c in COLUMNS]:
                if table_start is not None:
                    err(i + 1, "a log session has a second experiment table; keep one per session")
                else:
                    table_start = i
                    if j <= i + 1 or not _is_separator(split_row(lines[i + 1])):
                        err(i + 2, "experiment table header is not followed by a --- separator row")
                    for r in range(i + 2, j):
                        row = _parse_row(lines[r], r + 1, err, warnings, seen_ids)
                        if row is not None:
                            rows.append(row)
            elif "id" in [c.lower() for c in header] and "verdict" in [c.lower() for c in header]:
                err(i + 1, "experiment table must have exactly the columns " + " | ".join(COLUMNS))
                narrative_lines.extend(lines[i:j])
            else:
                narrative_lines.extend(lines[i:j])
            i = j
            continue
        narrative_lines.append(line)
        i += 1
    date, short = (m.group(1), m.group(2).strip()) if m else (None, title.strip())
    return {"date": date, "title": short, "heading": title, "anchor": anchor, "line": idx + 1,
            "table_line": (table_start + 1) if table_start is not None else None,
            "narrative": "\n".join(narrative_lines).strip("\n"), "rows": rows}


def _parse_row(line: str, lineno: int, err, warnings, seen_ids) -> dict | None:
    cells = split_row(line)
    if len(cells) != len(COLUMNS):
        err(lineno, f"experiment row has {len(cells)} cells, expected {len(COLUMNS)}")
        return None
    rid, base, shots, change, dev, evl, verdict, run = cells
    rid_plain = _strip_emphasis(rid)
    if not rid_plain:
        err(lineno, "experiment row has an empty ID")
    elif rid_plain in seen_ids:
        err(lineno, f"duplicate experiment ID {rid_plain!r} (first on line {seen_ids[rid_plain]})")
    else:
        seen_ids[rid_plain] = lineno
    dev_v, dev_e = parse_score(dev)
    eval_v, eval_e = parse_score(evl)
    if dev_e:
        err(lineno, "DEV " + dev_e)
    if eval_e:
        err(lineno, "EVAL " + eval_e)
    v = parse_verdict(verdict)
    if v is None:
        warnings.append({"line": lineno, "message": f"verdict {verdict!r} has no word from "
                                                     + ", ".join(VERDICTS)})
    run_plain = _strip_emphasis(run)
    return {"id": rid_plain, "base": _strip_emphasis(base), "shots": _strip_emphasis(shots),
            "change": change, "dev": dev_v, "eval": eval_v, "verdict": v, "verdict_text": verdict,
            "run": None if run_plain in _EMPTY_CELL else run_plain, "line": lineno}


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
        from src.dashboard.research_runs import runs_root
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


# --------------------------------------------------------------------- writing

def _newline(text: str) -> str:
    return "\r\n" if "\r\n" in text else "\n"


def _atomic_write(path: Path, data: bytes) -> None:
    mode = path.stat().st_mode & 0o777 if path.exists() else 0o644
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _clean_line(value, field: str, *, required: bool = True, limit: int = 2000) -> str:
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise JobError(f"{field} must be a string", 400)
    value = value.strip()
    if required and not value:
        raise JobError(f"{field} is required", 400)
    if "\n" in value or "\r" in value:
        raise JobError(f"{field} must be one line", 400)
    if len(value) > limit:
        raise JobError(f"{field} is too long", 400)
    return value


def _cell(value: str) -> str:
    return value.replace("\\|", "|").replace("|", "\\|")


def _header_lines(nl: str) -> list[str]:
    return ["| " + " | ".join(COLUMNS) + " |" + nl,
            "| " + " | ".join("---" for _ in COLUMNS) + " |" + nl]


def _refuse_damage(before: dict, new_text: str, *, sessions: int = 0, rows: int = 0) -> None:
    """Raise 400 unless ``new_text`` parses to ``before`` plus exactly what is being appended.

    An unpaired backtick in a cell swallows the row's pipes, and an unclosed code fence in
    a narrative hides every later heading. Neither may reach the file: it is append-only.
    """
    after = parse_text(new_text, before["path"])

    def n_rows(journal: dict) -> int:
        return sum(len(s["rows"]) for s in journal["sessions"])

    if (len(after["errors"]) > len(before["errors"])
            or len(after["sessions"]) != len(before["sessions"]) + sessions
            or n_rows(after) != n_rows(before) + rows
            or [s["heading"] for s in after["sections"]] != [s["heading"] for s in before["sections"]]):
        known = [e["message"] for e in before["errors"]]  # line numbers shift, messages do not
        new = [e["message"] for e in after["errors"] if e["message"] not in known]
        raise JobError("this text would break the journal's layout"
                       + (f": {new[0]}" if new else " (check backticks and code fences)"), 400)


def append_session(journal_id: str, payload: dict, repo: Path | None = None) -> dict:
    """Insert a new ``### date · title`` session with an empty table at the top of ``## Log``."""
    payload = payload or {}
    date = _clean_line(payload.get("date"), "date")
    if not _DATE.fullmatch(date) or not _valid_date(date):
        raise JobError("date must be YYYY-MM-DD", 400)
    title = _clean_line(payload.get("title"), "title", limit=200)
    narrative = payload.get("narrative") or ""
    if not isinstance(narrative, str):
        raise JobError("narrative must be a string", 400)
    narrative = narrative.replace("\r\n", "\n").strip("\n")
    if len(narrative) > 20000:
        raise JobError("narrative is too long", 400)
    for k, line in enumerate(narrative.split("\n"), 1):
        if re.match(r"^\s{0,3}#{1,3}\s", line):
            raise JobError(f"narrative line {k}: headings of level 1-3 would break the journal layout", 400)
        if line.lstrip().startswith("|"):
            raise JobError(f"narrative line {k}: tables are not allowed in the narrative", 400)
    with _WRITE_LOCK:
        path, journal = _find(journal_id, repo)
        text = path.read_bytes().decode("utf-8")
        journal = parse_text(text, journal["path"])  # line numbers of the bytes we rewrite
        nl = _newline(text)
        lines = text.splitlines(keepends=True)
        log = next((s for s in journal["sections"] if s["heading"].strip().lower() == "log"), None)
        if log is None:
            raise JobError("journal has no '## Log' section", 409)
        block = [f"### {date} · {title}{nl}", nl]
        if narrative:
            block += [ln + nl for ln in narrative.split("\n")] + [nl]
        block += _header_lines(nl) + [nl]
        if journal["sessions"]:
            # Newest first: the new session goes right above the current newest one.
            at = journal["sessions"][0]["line"] - 1
        else:
            # Empty log: after any intro text, before the next section.
            at = _section_end(journal, lines)
            while at - 1 > log["line"] - 1 and not lines[at - 1].strip():
                at -= 1
            if at > 0 and not lines[at - 1].endswith(("\n", "\r")):
                lines[at - 1] = lines[at - 1] + nl
            block = [nl] + block
        new = lines[:at] + block + lines[at:]
        _refuse_damage(journal, "".join(new), sessions=1)
        _atomic_write(path, "".join(new).encode("utf-8"))
        after = parse_file(path, repo)
    return {"session": after["sessions"][0]}


def append_row(journal_id: str, payload: dict, repo: Path | None = None) -> dict:
    """Append one experiment row to the end of a session's table."""
    payload = payload or {}
    fields = {}
    for key in ("id", "base", "shots", "change", "verdict", "run"):
        fields[key] = _clean_line(payload.get(key), key)
    for key in ("dev", "eval"):
        if key not in payload:
            raise JobError(f"{key} is required (use {EM_DASH} when not scored)", 400)
        fields[key] = _clean_line(payload.get(key), key, required=False) or EM_DASH
        _score, problem = parse_score(fields[key])
        if problem:
            raise JobError(f"{key}: {problem}", 400)
    if parse_verdict(fields["verdict"]) is None:
        raise JobError("verdict must start with one of: " + ", ".join(VERDICTS), 400)
    first = _WORD.findall(_strip_emphasis(fields["verdict"]).lower())
    if not first or first[0] not in VERDICTS:
        raise JobError("verdict must start with one of: " + ", ".join(VERDICTS), 400)
    run = fields["run"]
    if not run.startswith("`") and run not in _EMPTY_CELL:
        run = f"`{run}`"
    anchor = payload.get("session_anchor")
    with _WRITE_LOCK:
        path, journal = _find(journal_id, repo)
        text = path.read_bytes().decode("utf-8")
        journal = parse_text(text, journal["path"])  # line numbers of the bytes we rewrite
        if not journal["sessions"]:
            raise JobError("journal has no log session; add a session first", 409)
        if anchor:
            session = next((s for s in journal["sessions"] if s["anchor"] == anchor), None)
            if session is None:
                raise JobError(f"no session with anchor {anchor!r}", 404)
        else:
            session = journal["sessions"][0]
        rid = _strip_emphasis(fields["id"])
        for s in journal["sessions"]:
            if any(r["id"] == rid for r in s["rows"]):
                raise JobError(f"experiment ID {rid!r} already exists", 409)
        nl = _newline(text)
        lines = text.splitlines(keepends=True)
        row_line = "| " + " | ".join(_cell(fields[k]) for k in ("id", "base", "shots", "change", "dev", "eval",
                                                                  "verdict")) + f" | {_cell(run)} |" + nl
        if session["table_line"] is not None:
            at = session["table_line"] - 1
            while at < len(lines) and lines[at].lstrip().startswith("|"):
                at += 1
            if at > 0 and not lines[at - 1].endswith(("\n", "\r")):
                lines[at - 1] = lines[at - 1] + nl
            insert = [row_line]
        else:
            # Session without a table: add header + row at the end of the session body.
            following = [s["line"] for s in journal["sessions"] if s["line"] > session["line"]]
            at = (min(following) - 1) if following else _section_end(journal, lines)
            while at - 1 > session["line"] - 1 and not lines[at - 1].strip():
                at -= 1
            if at > 0 and not lines[at - 1].endswith(("\n", "\r")):
                lines[at - 1] = lines[at - 1] + nl
            insert = [nl] + _header_lines(nl) + [row_line]
        new = lines[:at] + insert + lines[at:]
        _refuse_damage(journal, "".join(new), rows=1)
        _atomic_write(path, "".join(new).encode("utf-8"))
        after = parse_file(path, repo)
    for s in after["sessions"]:
        for r in s["rows"]:
            if r["id"] == rid:
                return {"row": r}
    raise JobError("row was written but could not be read back", 500)


def _section_end(journal: dict, lines: list[str]) -> int:
    log = next(s for s in journal["sections"] if s["heading"].strip().lower() == "log")
    later = [s["line"] for s in journal["sections"] if s["line"] > log["line"]]
    return (min(later) - 1) if later else len(lines)


# --------------------------------------------------------------------- CLI

def add_cli_parser(sub) -> None:
    p = sub.add_parser("research-journals", help="List, show or validate research journals")
    p.add_argument("action", nargs="?", choices=("list", "show", "check"), default="list")
    p.add_argument("journal", nargs="?", help="journal id for 'show'")


def run_cli(args) -> int:
    if args.action == "show":
        if not args.journal:
            print("research-journals show needs a journal id", file=sys.stderr)
            return 2
        try:
            data = get_journal(args.journal)
        except JobError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0
    if args.action == "check":
        return _check_main()
    print(json.dumps(list_journals(), ensure_ascii=False, indent=2))
    return 0


def _check_main(repo: Path | None = None) -> int:
    report = check_all(repo)
    for j in report["journals"]:
        for e in j["errors"]:
            print(f"{j['path']}:{e['line']}: error: {e['message']}")
        for w in j["warnings"]:
            print(f"{j['path']}:{w['line']}: note: {w['message']}")
        print(f"journal {j['id']}: {j['rows']} rows, {len(j['errors'])} errors, {len(j['warnings'])} notes")
    if not report["journals"]:
        print("no journals found")
    return 1 if report["errors"] else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m src.dashboard.research_journals")
    parser.add_argument("--check", action="store_true", help="validate every journal (default)")
    parser.add_argument("--repo", help="repository root (default: this checkout)")
    args = parser.parse_args(argv)
    return _check_main(Path(args.repo) if args.repo else None)


if __name__ == "__main__":
    sys.exit(main())
