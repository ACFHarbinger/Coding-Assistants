"""Atomic journal edits: appending sessions and rows, and the CLI.

Part of :mod:`src.dashboard.research.journals` (split from one module; the package re-exports every name)."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from pathlib import Path

from src.shared.errors import JobError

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
    parser = argparse.ArgumentParser(prog="python -m src.dashboard.research.journals")
    parser.add_argument("--check", action="store_true", help="validate every journal (default)")
    parser.add_argument("--repo", help="repository root (default: this checkout)")
    args = parser.parse_args(argv)
    return _check_main(Path(args.repo) if args.repo else None)


# Sibling imports come last so the modules can import each other in any order.
from .files import _find, check_all, get_journal, list_journals, parse_file
from .parse import (
    _DATE,
    _EMPTY_CELL,
    _WORD,
    _WRITE_LOCK,
    COLUMNS,
    EM_DASH,
    VERDICTS,
    _strip_emphasis,
    _valid_date,
    parse_score,
    parse_text,
    parse_verdict,
)
