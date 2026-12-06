"""Journal markdown parsing: rows, scores, verdicts and sessions.

Part of :mod:`src.dashboard.research.journals` (split from one module; the package re-exports every name)."""

from __future__ import annotations

import datetime as _dt
import re
import threading
import unicodedata
from pathlib import Path

from src.artlab.jobs import repo_root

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


# Sibling imports come last so the modules can import each other in any order.
from .files import _id_from_path
