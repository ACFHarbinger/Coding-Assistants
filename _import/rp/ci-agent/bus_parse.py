"""Tolerant reader for the agent bus (``.agent/cache/AGENT_BUS.md``). Stdlib only, no I/O side effects.

The bus is append-only free-form markdown written by many agents. Two header shapes exist:

* standard (what ``bus.py post`` writes)::

      ### 2026-12-02 00:07 · rogueplay · CLAIM GPU slot 1
      body ...
      — Rogue Play Cross

* older free-form shapes, still parsed::

      ## main · Rogue Play Cross — 2026-12-01 16:35 — CLAIM: GPU slot 0, `_agent_x` (...)
      ## Rogue Play Cross — 2026-12-01 — OPEN CALL: ...
      ### [2026-11-30 12:00 WET] Rogue Play Cross — title

Only lines that look like one of those headers start a post; every other ``##``/``###`` line
(``### Journal rows``) is body text. Fenced code blocks are skipped when looking for headers.

``analyze`` pairs CLAIMs with later RELEASE/RESULT/DONE posts **in file order** (timestamps are not
always monotone): same GPU slot closes a claim whatever the agent; otherwise same agent and a
similar topic closes it. See ``analyze`` for the exact rules.
"""

from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from pathlib import Path

BUS_RELATIVE = Path(".agent") / "cache" / "AGENT_BUS.md"
ENV_BUS = "ROGUE_PLAY_BUS"
STALE_AFTER = timedelta(hours=2)
DEFAULT_GPU_SLOTS = (0, 1)  # the bus runs two ComfyUI slots; more are added when a post names them

KINDS = ("CLAIM", "RELEASE", "REQUEST", "RESULT", "NOTE")
CLOSERS = {"RELEASE", "RESULT", "DONE"}

_DATE = r"\d{4}-\d{2}-\d{2}"
_STD = re.compile(rf"^###\s+(?P<date>{_DATE})\s+(?P<time>\d{{2}}:\d{{2}})\s+·\s+(?P<agent>[^·]+?)\s+·\s+(?P<rest>.+?)\s*$")
_BRACKET = re.compile(rf"^###\s+\[(?P<date>{_DATE})(?:\s+(?P<time>\d{{2}}:\d{{2}}))?[^\]]*\]\s+(?P<name>.+?)\s*$")
_OLD = re.compile(
    rf"^##\s+(?:(?P<branch>[^·—]+?)\s+·\s+)?(?P<name>.+?)\s+—\s+(?P<date>{_DATE})(?:\s+(?P<time>\d{{2}}:\d{{2}}))?\s+—\s+(?P<rest>.+?)\s*$"
)
_KIND = re.compile(r"\b(CLAIM|RELEASE|RESULT|REQUEST|DONE|NOTE)S?\b")
_SLOTS = re.compile(r"\bslots?\s+(\d+(?:\s*(?:,|and|&|/)\s*\d+)*)", re.IGNORECASE)
_STOP = frozenset(
    ["claim", "release", "result", "request", "requests", "done", "note", "gpu", "slot", "slots", "lane", "branch", "agent", "answers", "cross", "approved", "the", "and", "for", "with", "from", "into", "on", "of", "to", "in", "a", "an", "is", "by", "at", "new"]
)


@dataclass
class Post:
    line: int  # 1-based line of the header
    ts: datetime | None
    time_known: bool
    agent_key: str  # canonical, e.g. "rogueplay", "claude"
    agent_label: str  # as written
    kind: str  # CLAIM RELEASE REQUEST RESULT NOTE DONE or OTHER
    title: str
    header: str
    slots: tuple[int, ...] = ()
    body: list[str] = field(default_factory=list)


def default_bus_path(start: Path | None = None) -> Path:
    """The main checkout's bus, found through ``git rev-parse --git-common-dir`` (works from any worktree)."""
    start = Path(start) if start else Path.cwd()
    if start.is_file():
        start = start.parent
    out = subprocess.run(
        ["git", "-C", str(start), "rev-parse", "--path-format=absolute", "--git-common-dir"],
        check=True, capture_output=True, text=True, timeout=10,
    ).stdout.strip()
    return Path(out).parent / BUS_RELATIVE


def resolve_bus_path(explicit: str | os.PathLike | None = None, start: Path | None = None) -> Path:
    """``explicit`` path, else env ROGUE_PLAY_BUS, else the main checkout's bus."""
    if explicit:
        return Path(explicit)
    env = os.environ.get(ENV_BUS, "").strip()
    return Path(env) if env else default_bus_path(start)


def agent_key(name: str) -> str:
    """'Rogue Play Cross (x)' / 'rogue-play' / 'rogueplay' -> 'rogueplay'; 'Claude Cross (First Mate)' -> 'claude'."""
    text = name.split("→")[0].split("->")[0]
    text = re.sub(r"\(.*?\)|\[.*?\]|`", " ", text).replace("*", " ")
    text = re.sub(r"\bcross\b", " ", text, flags=re.IGNORECASE)
    key = re.sub(r"[^a-z0-9]", "", text.lower())
    return key or "unknown"


def _slots(text: str) -> tuple[int, ...]:
    found: list[int] = []
    for match in _SLOTS.finditer(text):
        found += [int(n) for n in re.findall(r"\d+", match.group(1))]
    return tuple(dict.fromkeys(found))


def _kind_title(rest: str) -> tuple[str, str]:
    match = _KIND.search(rest)
    if not match:
        return "OTHER", rest
    kind = match.group(1)
    title = rest[match.end():].lstrip(" :·—-").strip()
    return kind, title or rest


def _when(date: str, hhmm: str | None) -> tuple[datetime, bool]:
    day = datetime.strptime(date, "%Y-%m-%d")  # ValueError handled by parse_header
    if hhmm:
        hh, mm = hhmm.split(":")
        return datetime.combine(day.date(), time(int(hh), int(mm))), True
    return datetime.combine(day.date(), time(23, 59)), False


def parse_header(line: str) -> Post | None:
    """A ``Post`` (line number 0, empty body) when ``line`` is a post header, else None."""
    try:
        return _parse_header(line)
    except ValueError:  # impossible date or time such as 2026-13-40 25:61: not a header
        return None


def _parse_header(line: str) -> Post | None:
    match = _STD.match(line)
    if match:
        ts, known = _when(match["date"], match["time"])
        kind, title = _kind_title(match["rest"])
        return Post(0, ts, known, agent_key(match["agent"]), match["agent"].strip(), kind, title, line.strip(),
                    _slots(match["rest"]))
    match = _OLD.match(line)
    if match:
        ts, known = _when(match["date"], match["time"])
        kind, title = _kind_title(match["rest"])
        return Post(0, ts, known, agent_key(match["name"]), match["name"].strip(), kind, title, line.strip(),
                    _slots(match["rest"]))
    match = _BRACKET.match(line)
    if match:
        ts, known = _when(match["date"], match["time"])
        kind, title = _kind_title(match["name"])
        name = re.split(r"\s+(?:→|->|—|-)\s+", match["name"])[0]
        return Post(0, ts, known, agent_key(name), name.strip(), kind, title, line.strip(), _slots(match["name"]))
    return None


def is_post_header(line: str) -> bool:
    return parse_header(line) is not None


def parse_posts(text: str) -> list[Post]:
    """Split the bus text into posts. Never raises on odd input; unrecognised lines are body text."""
    posts: list[Post] = []
    in_fence = False
    for number, line in enumerate(text.splitlines(), start=1):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        elif not in_fence and line.startswith("##"):
            post = parse_header(line)
            if post:
                post.line = number
                posts.append(post)
                continue
        if posts:
            posts[-1].body.append(line)
    for post in posts:  # 'CLAIM GPU slot 0' carries the topic on the first body line
        if post.kind in {"CLAIM", "RELEASE"} and re.fullmatch(r"GPU slots?[\d\s,&/]*(?:and[\d\s,&/]*)*", post.title):
            first = next((ln.strip() for ln in post.body if ln.strip() and not ln.startswith("—")), "")
            post.title = first or post.title
    return posts


def _tokens(title: str) -> frozenset[str]:
    title = re.sub(r"\([^)]*\)", " ", title)  # parentheticals hold commit ids and asides, not the topic
    ticks = re.findall(r"`([^`]+)`", title)
    plain = re.sub(r"`[^`]*`", " ", title)
    words = {w for w in re.findall(r"[a-z0-9]+", plain.lower()) if w not in _STOP and (len(w) >= 3 or any(c.isdigit() for c in w))}
    return frozenset(words | {t.lower() for t in ticks})


def topics_match(a: str, b: str) -> bool:
    """Same topic: equal token sets, or >= 2 shared tokens covering >= 50% of the smaller set."""
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return False
    common = len(ta & tb)
    if ta == tb:
        return True
    return common >= 2 and common / min(len(ta), len(tb)) >= 0.5


def _age_minutes(ts: datetime | None, now: datetime) -> int | None:
    if ts is None:
        return None
    return max(0, int((now - min(ts, now)).total_seconds() // 60))


def _claim_dict(post: Post, slots: tuple[int, ...], now: datetime, stale_after: timedelta) -> dict:
    age = _age_minutes(post.ts, now)
    return {
        "line": post.line,
        "ts": post.ts.isoformat(timespec="minutes") if post.ts else None,
        "time_known": post.time_known,
        "agent": post.agent_key,
        "agent_label": post.agent_label,
        "title": post.title,
        "gpu_slots": list(slots),
        "age_minutes": age,
        "stale": age is not None and age > stale_after.total_seconds() // 60,
    }


def analyze(posts: list[Post], now: datetime, stale_after: timedelta = STALE_AFTER) -> dict:
    """Open claims, GPU slot holders and stale claims. Rules, applied in file order:

    * CLAIM opens a claim; slots named in its header are held by it.
    * RELEASE/RESULT/DONE naming slots frees those slots for any agent and drops them from the
      claims that held them (a claim with no slot left is closed). When either side names no slot,
      it closes every open claim of the same agent with a similar topic (``topics_match``).
    * Date-only timestamps count as 23:59 of that day, capped at ``now``. A claim is stale when
      older than ``stale_after`` (default 2 h).
    """
    open_claims: list[tuple[Post, set[int]]] = []
    held: dict[int, Post] = {}
    seen_slots: set[int] = set(DEFAULT_GPU_SLOTS)
    counts: dict[str, int] = {}

    for post in posts:
        counts[post.kind] = counts.get(post.kind, 0) + 1
        seen_slots.update(post.slots)
        if post.kind == "CLAIM":
            open_claims.append((post, set(post.slots)))
            for slot in post.slots:
                held[slot] = post
        elif post.kind in CLOSERS:
            survivors: list[tuple[Post, set[int]]] = []
            for claim, slots in open_claims:
                closed = False
                if post.slots and slots:
                    slots = slots - set(post.slots)
                    closed = not slots
                elif claim.agent_key == post.agent_key and topics_match(claim.title, post.title):
                    closed = True
                if closed:
                    slots = set()
                if not closed:
                    survivors.append((claim, slots))
            open_claims = survivors
            for slot in post.slots:
                held.pop(slot, None)
            live = {id(c) for c, _ in open_claims}
            for slot in [s for s, c in held.items() if id(c) not in live]:
                del held[slot]

    claims = [_claim_dict(c, tuple(sorted(s)), now, stale_after) for c, s in open_claims]
    gpu = []
    for slot in sorted(seen_slots):
        holder = held.get(slot)
        row = {"slot": slot, "state": "held" if holder else "free", "holder": None, "holder_label": None,
               "since": None, "age_minutes": None, "title": None, "stale": False, "line": None}
        if holder:
            age = _age_minutes(holder.ts, now)
            row.update(holder=holder.agent_key, holder_label=holder.agent_label,
                       since=holder.ts.isoformat(timespec="minutes") if holder.ts else None, age_minutes=age,
                       title=holder.title, line=holder.line,
                       stale=age is not None and age > stale_after.total_seconds() // 60)
        gpu.append(row)
    return {
        "open_claims": claims,
        "gpu_slots": gpu,
        "stale": [c for c in claims if c["stale"]],
        "posts": len(posts),
        "counts": counts,
        "now": now.isoformat(timespec="minutes"),
        "stale_after_minutes": int(stale_after.total_seconds() // 60),
    }


def analyze_file(path: str | os.PathLike, now: datetime | None = None,
                 stale_after: timedelta = STALE_AFTER) -> dict:
    """Read ``path`` (read-only) and analyse it. Raises FileNotFoundError when missing."""
    p = Path(path)
    if p.suffix == ".jsonl":
        import bus_log

        return bus_log.analyze_log_file(p, now=now, stale_after=stale_after)
    text = p.read_text(encoding="utf-8", errors="replace")
    result = analyze(parse_posts(text), now or datetime.now(), stale_after)
    result["bus_path_name"] = p.name
    return result
