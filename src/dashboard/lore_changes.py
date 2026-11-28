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

CLI twin (from ``control/`` with ``PYTHONPATH=.``)::

    python3 -m src.dashboard.lore_changes [--repo PATH] [--since REV]

Performance: one ``git log --name-only`` call per computation, then results
are cached under ``$ROGUE_PLAY_DATA/lore/changes-<headsha>-<since>.json`` and
invalidated purely by the HEAD sha, so repeat calls are instant.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from src.dashboard.lore_index import (
    LORE_BIBLE_REL,
    WORLD_MAP_REL,
    build_index,
)

REPO_ROOT = Path(__file__).resolve().parents[3]

# How much history to scan for per-entity last-touch (newest first).
LOG_LIMIT = 2000


class LoreChangesError(Exception):
    """Bad revision or git failure — surfaced as a 400, never a stale feed."""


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
    args = parser.parse_args(argv)

    repo = Path(args.repo).resolve()
    t0 = time.perf_counter()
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
