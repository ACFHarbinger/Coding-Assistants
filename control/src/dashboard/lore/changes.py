"""Read-only lore change feed for the atlas (#294, part 2).

Answers "what touched this lore entity last?" and "what changed since rev X?"
from git history — stdlib + ``git`` subprocess only, read-only, no GPU, no
job lock. Never writes to the repo or the docs.

Routes (registered in ``api.py``)::

    GET /lore/changes
        → {"head", "entities": [{"id", "kind", "source_file",
                                  "last_commit": {"sha","date","author","subject"}}]}
        per-entity last-touch provenance, per-file granularity
    GET /lore/changes?since=<rev>
        → {"since", "head", "changes": [{"commit","date","author","subject",
                                          "files", "entities": [{"id","kind"}]}]}
        commits in ``since..HEAD`` touching lore source files, mapped to entities
    GET /lore/changes/<sha>/diff   (#316)
        → {"commit","date","author","subject","truncated",
           "files": [{"path","added","removed","truncated",
                      "hunks": [{"header","old_start","old_count","new_start",
                                 "new_count",
                                 "lines": [{"op","old_line","new_line","text"}]}]}]}
        unified diff of one commit restricted to the lore source files, with
        old/new line numbers per line. Non-hex sha → 400, unknown hex sha →
        404, merge / non-lore commit → 200 with ``files: []``.

CLI twin (from ``control/`` with ``PYTHONPATH=.``)::

    python3 -m src.dashboard.lore.changes [--repo PATH] [--since REV] [--diff SHA]

Performance: one ``git log --name-only`` call per computation, then results
are cached under ``$ROGUE_PLAY_DATA/lore/changes-<headsha>-<since>.json`` and
invalidated purely by the HEAD sha, so repeat calls are instant.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from common.paths import repo_root

from src.dashboard.lore.index import (
    LORE_BIBLE_REL,
    WORLD_MAP_REL,
    build_index,
)

REPO_ROOT = repo_root()

# How much history to scan for per-entity last-touch (newest first).
LOG_LIMIT = 2000


class LoreChangesError(Exception):
    """Bad revision or git failure — surfaced as a 400, never a stale feed."""


class CommitNotFoundError(LoreChangesError):
    """Hex sha that git does not know — surfaced as a 404 (#316)."""


# --- #316: GET /lore/changes/<sha>/diff --------------------------------------

_SHA_RE = re.compile(r"^[0-9a-fA-F]{4,40}$")
_HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
_DIFF_GIT_RE = re.compile(r"^diff --git a/(.*?) b/(.*)$")
# Size caps: raw patch text and per-file hunk count. Past the cap the response
# is cut and flagged "truncated" so a giant commit can never blow up the desk.
MAX_DIFF_BYTES = 256 * 1024
MAX_HUNKS_PER_FILE = 200


def _parse_unified_diff(diff_text: str,
                        max_bytes: int = MAX_DIFF_BYTES,
                        max_hunks: int = MAX_HUNKS_PER_FILE
                        ) -> tuple[list[dict], bool]:
    """Parse unified-diff text into the #314 contract shape.

    Returns (files, truncated). Line numbers: context lines advance both
    counters, "add" only new_line, "remove" only old_line.
    """
    truncated = len(diff_text) > max_bytes
    if truncated:
        diff_text = diff_text[:max_bytes]
    files: list[dict] = []
    cur_file: dict | None = None
    cur_hunk: dict | None = None
    old_line = new_line = 0
    for line in diff_text.splitlines():
        if line.startswith("diff --git "):
            m = _DIFF_GIT_RE.match(line)
            path = m.group(2) if m else line[len("diff --git "):]
            cur_file = {"path": path, "added": 0, "removed": 0,
                        "truncated": False, "hunks": []}
            files.append(cur_file)
            cur_hunk = None
            continue
        if cur_file is None:
            continue
        if line.startswith("@@"):
            m = _HUNK_RE.match(line)
            if not m:
                continue
            old_start = int(m.group(1))
            old_count = int(m.group(2)) if m.group(2) is not None else 1
            new_start = int(m.group(3))
            new_count = int(m.group(4)) if m.group(4) is not None else 1
            cur_hunk = {"header": line, "old_start": old_start,
                         "old_count": old_count, "new_start": new_start,
                         "new_count": new_count, "lines": []}
            cur_file["hunks"].append(cur_hunk)
            old_line, new_line = old_start, new_start
            continue
        if cur_hunk is None:
            continue  # file headers: index/---/+++ lines
        if line.startswith(("+++", "---", "index ", "\\")):
            continue
        op = line[:1]
        if op == "+":
            cur_hunk["lines"].append({"op": "add", "old_line": None,
                                      "new_line": new_line, "text": line[1:]})
            new_line += 1
            cur_file["added"] += 1
        elif op == "-":
            cur_hunk["lines"].append({"op": "remove", "old_line": old_line,
                                      "new_line": None, "text": line[1:]})
            old_line += 1
            cur_file["removed"] += 1
        else:  # context (a truly empty line arrives as "")
            cur_hunk["lines"].append({"op": "context", "old_line": old_line,
                                      "new_line": new_line,
                                      "text": line[1:] if line else ""})
            old_line += 1
            new_line += 1
    for f in files:
        if len(f["hunks"]) > max_hunks:
            f["hunks"] = f["hunks"][:max_hunks]
            f["truncated"] = True
    return files, truncated


def commit_diff(repo: Path, sha: str) -> dict:
    """#316: unified diff of one commit restricted to the lore source files.

    Non-hex sha → LoreChangesError (400). Unknown hex sha →
    CommitNotFoundError (404). Merge or non-lore commit → files: [].
    """
    repo = Path(repo)
    sha = (sha or "").strip()
    if not _SHA_RE.fullmatch(sha):
        raise LoreChangesError(f"not a hex sha: {sha!r}")
    index = build_index(repo)  # live index: never a hand-made fixture
    lore_files = sorted({f for _, f in entity_files(index).values()})
    head = head_sha(repo)

    cache = _cache_dir() / f"diff-{sha.lower()}-{head}.json"
    cached = _load_cache(cache)
    if cached is not None and cached.get("commit", "").lower() == sha.lower():
        return cached

    try:
        meta = _git(repo, "show", "-s", "--format=%H%x1f%cI%x1f%an%x1f%s",
                    sha).splitlines()[0]
    except LoreChangesError as exc:
        raise CommitNotFoundError(f"unknown commit: {sha}") from exc
    full_sha, date, author, subject = meta.split("\x1f", 3)
    # No -m/--cc: merge commits produce an empty patch → files: [].
    out = _git(repo, "show", "--no-color", "--format=%H%x1f%cI%x1f%an%x1f%s",
               sha, "--", *lore_files)
    lines = out.splitlines()
    patch = "\n".join(lines[1:]) if lines else ""  # first line = meta
    files, truncated = _parse_unified_diff(patch)
    result = {"commit": full_sha, "date": date, "author": author,
              "subject": subject, "truncated": truncated, "files": files}
    _save_cache(cache, result)
    return result


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(repo), *args],
                          capture_output=True, text=True)
    if proc.returncode != 0:
        raise LoreChangesError(proc.stderr.strip() or "git failed")
    return proc.stdout


def head_sha(repo: Path) -> str:
    return _git(repo, "rev-parse", "HEAD").strip()


def entity_files(index: dict) -> dict[str, tuple[str, str]]:
    """Map every index entity to (kind, source file), per-file granularity."""
    out: dict[str, tuple[str, str]] = {}
    for c in index.get("characters", []):
        f = (c.get("brief") or {}).get("file") or (c.get("lore") or {}).get("file") or LORE_BIBLE_REL
        out[c["id"]] = ("character", f)
    for r in index.get("regions", []):
        out[r["id"]] = ("region", WORLD_MAP_REL)
        for b in r.get("buildings") or []:
            if b.get("id"):
                out[b["id"]] = ("building", WORLD_MAP_REL)
    for f in index.get("factions", []):
        src = (f.get("source") or {}).get("file") or LORE_BIBLE_REL
        out[f["id"]] = ("faction", src)
    return out


def _parse_log(out: str) -> list[dict]:
    """Parse ``git log --format=%H%x1f%cI%x1f%an%x1f%s --name-only`` output."""
    entries: list[dict] = []
    current: dict | None = None
    for line in out.splitlines():
        if "\x1f" in line and line.count("\x1f") >= 3:
            sha, date, author, subject = line.split("\x1f", 3)
            current = {"sha": sha, "date": date, "author": author,
                       "subject": subject, "files": []}
            entries.append(current)
        elif line.strip() and current is not None:
            current["files"].append(line.strip())
    return entries


def _cache_dir() -> Path:
    base = os.environ.get("ROGUE_PLAY_DATA", "").strip() or str(Path.home() / "RoguePlay-Data")
    return Path(base) / "lore"


def _load_cache(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _save_cache(path: Path, data: dict) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, sort_keys=True), encoding="utf-8")
    except OSError:
        pass  # cache is best-effort; never fail the feed on it


def change_feed(repo: Path, since: str | None = None) -> dict:
    """Build the change feed for ``repo``. Raises LoreChangesError on bad revs."""
    repo = Path(repo)
    index = build_index(repo)  # reuse the live index: never a hand-made fixture
    ents = entity_files(index)
    files = sorted({f for _, f in ents.values()})
    head = head_sha(repo)

    cache = _cache_dir() / f"changes-{head}-{'all' if since is None else since}.json"
    cached = _load_cache(cache)
    if cached is not None and cached.get("head") == head:
        return cached

    if since is None:
        entries = _parse_log(_git(repo, "log",
                                  "--format=%H%x1f%cI%x1f%an%x1f%s",
                                  f"-n{LOG_LIMIT}", "--name-only", "--", *files))
        last_by_file: dict[str, dict] = {}
        for e in entries:  # newest first: first hit wins
            for f in e["files"]:
                last_by_file.setdefault(f, e)
        feed = {
            "head": head,
            "entities": [
                {"id": eid, "kind": kind, "source_file": f,
                 "last_commit": ({"sha": last_by_file[f]["sha"],
                                  "date": last_by_file[f]["date"],
                                  "author": last_by_file[f]["author"],
                                  "subject": last_by_file[f]["subject"]}
                                 if f in last_by_file else None)}
                for eid, (kind, f) in sorted(ents.items())
            ],
        }
    else:
        entries = _parse_log(_git(repo, "log",
                                  "--format=%H%x1f%cI%x1f%an%x1f%s",
                                  f"{since}..HEAD", "--name-only", "--", *files))
        feed = {
            "since": since,
            "head": head,
            "changes": [
                {"commit": e["sha"], "date": e["date"], "author": e["author"],
                 "subject": e["subject"], "files": e["files"],
                 "entities": [{"id": eid, "kind": kind}
                              for eid, (kind, f) in sorted(ents.items())
                              if f in e["files"]]}
                for e in entries
            ],
        }
    _save_cache(cache, feed)
    return feed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lore change feed (#294, read-only)")
    parser.add_argument("--repo", default=str(REPO_ROOT))
    parser.add_argument("--since", default=None, help="revision range start (since..HEAD)")
    parser.add_argument("--diff", default=None, metavar="SHA",
                        help="#316: print the lore-restricted commit diff as JSON")
    args = parser.parse_args(argv)

    repo = Path(args.repo).resolve()
    t0 = time.perf_counter()
    if args.diff is not None:
        try:
            diff = commit_diff(repo, args.diff)
        except CommitNotFoundError as exc:
            print(f"lore-changes: {exc}", file=sys.stderr)
            return 3
        except LoreChangesError as exc:
            print(f"lore-changes: {exc}", file=sys.stderr)
            return 2
        dt = (time.perf_counter() - t0) * 1000
        print(json.dumps(diff, indent=2))
        print(f"# {diff['commit'][:12]} {len(diff['files'])} lore file(s), "
              f"truncated={diff['truncated']} ({dt:.0f} ms)", file=sys.stderr)
        return 0
    try:
        feed = change_feed(repo, since=args.since)
    except LoreChangesError as exc:
        print(f"lore-changes: {exc}", file=sys.stderr)
        return 2
    dt = (time.perf_counter() - t0) * 1000
    if args.since is None:
        n = len(feed["entities"])
        with_commit = sum(1 for e in feed["entities"] if e["last_commit"])
        print(f"lore changes @ {feed['head'][:12]}: {n} entities, "
              f"{with_commit} with a last commit ({dt:.0f} ms)")
        for e in feed["entities"][:5]:
            lc = e["last_commit"]
            print(f"  {e['kind']:9s} {e['id']:22s} {e['source_file']}  "
                  f"{(lc['sha'][:12] + ' ' + lc['subject'][:60]) if lc else '(no commit)'}")
    else:
        print(f"lore changes since {args.since} @ {feed['head'][:12]}: "
              f"{len(feed['changes'])} commits ({dt:.0f} ms)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
