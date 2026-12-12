"""The local-only network-sample ring (``crates/hub/src/net_samples.rs``, Team Scorecard T6).

``network.py`` samples the sockets of registered harness sessions on every ``system_snapshot``;
this module keeps what it finds and serves the read contract:

* **Local only.** The ring is ``<data root>/cache/network-samples.json``, never ``hub.db``.
* **Capped.** The last 24 hours, and at most 300 rows per session. Scan records expire on the
  same clock, on idle polls too; the read view applies the same cutoff.
* **Trusted identities** (the last good ``(pid, start_time)`` per session) live a week, so the
  PID-reuse guard outlives the coverage window.
* **Versioned.** ``network_samples_view`` is the read contract; ``NETWORK_SAMPLES_VERSION`` bumps
  only on a breaking change.

Records are dicts with the Rust struct's fields, in its order. The file is read as serde reads
it into the typed struct: a wrong type, an integer out of range or a missing field makes the whole
file the empty ring (only ``identities`` may be missing). Each write goes through a unique
``create_new`` temp file renamed into place, so a reader sees an old or a new complete file.
"""

from __future__ import annotations

import json
import os
import sys
import uuid
from pathlib import Path

from src.agents import serde_json

NETWORK_SAMPLES_VERSION = 1
RETENTION_SECS = 24 * 60 * 60
IDENTITY_RETENTION_SECS = 7 * 24 * 60 * 60
MAX_ROWS_PER_SESSION = 300
RING_RELATIVE_PATH = "cache/network-samples.json"

SAMPLED = "sampled"
PID_REUSED = "pid_reused"
SCAN_STATUSES = (SAMPLED, PID_REUSED)

_U16 = (0, 2**16 - 1)
_U32 = (0, 2**32 - 1)
_U64 = (0, 2**64 - 1)
_I64 = (-(2**63), 2**63 - 1)
_STATUS = "status"

# (field, kind): str, bool, an integer range, or _STATUS (NetworkScanStatus).
SAMPLE_FIELDS = (
    ("harness", str), ("workspace", str), ("session_id", str), ("mode", str), ("pid", _U32),
    ("pid_start_time", _U64), ("protocol", str), ("dest_ip", str), ("dest_port", _U16),
    ("sampled_at", _I64), ("fds_unreadable", bool),
)
SCAN_FIELDS = (
    ("harness", str), ("workspace", str), ("session_id", str), ("mode", str), ("pid", _U32),
    ("pid_start_time", _U64), ("scanned_at", _I64), ("fds_unreadable", bool),
    ("socket_count", _U32), ("status", _STATUS),
)
IDENTITY_FIELDS = (
    ("harness", str), ("workspace", str), ("session_id", str), ("pid", _U32),
    ("pid_start_time", _U64), ("updated_at", _I64),
)


class _Shape(ValueError):
    """The file does not deserialize into ``NetworkSamplesFile``."""


def session_key(record: dict) -> str:
    """``(harness, workspace, session_id)`` joined with U+0001, as Rust keys a session."""
    return f"{record['harness']}\x01{record['workspace']}\x01{record['session_id']}"


def empty_file() -> dict:
    """``NetworkSamplesFile::default()``."""
    return {"version": NETWORK_SAMPLES_VERSION, "samples": [], "scans": [], "identities": []}


def samples_path(home: Path) -> Path:
    return Path(home) / RING_RELATIVE_PATH


def _typed(value: object, kind: object) -> object:
    if kind is str:
        ok = isinstance(value, str)
    elif kind is bool:
        ok = isinstance(value, bool)
    elif kind == _STATUS:
        ok = value in SCAN_STATUSES and isinstance(value, str)
    else:
        low, high = kind  # type: ignore[misc]
        ok = isinstance(value, int) and not isinstance(value, bool) and low <= value <= high
    if not ok:
        raise _Shape()
    return value


def _record(value: object, fields: tuple) -> dict:
    if not isinstance(value, dict):
        raise _Shape()
    out = {}
    for name, kind in fields:
        if name not in value:
            raise _Shape()
        out[name] = _typed(value[name], kind)
    return out


def _records(value: object, fields: tuple) -> list[dict]:
    if not isinstance(value, list):
        raise _Shape()
    return [_record(item, fields) for item in value]


def parse_file(text: str) -> dict:
    """``serde_json::from_str::<NetworkSamplesFile>``; ``ValueError`` when it would fail."""
    value = serde_json.loads(text)
    if not isinstance(value, dict):
        raise _Shape()
    for name in ("version", "samples", "scans"):
        if name not in value:
            raise _Shape()
    return {
        "version": _typed(value["version"], _U32),
        "samples": _records(value["samples"], SAMPLE_FIELDS),
        "scans": _records(value["scans"], SCAN_FIELDS),
        "identities": _records(value["identities"], IDENTITY_FIELDS) if "identities" in value else [],
    }


def read_samples(home: Path) -> dict:
    """The ring, or the empty ring when the file is missing or does not parse (never an error)."""
    try:
        text = samples_path(home).read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return empty_file()
    try:
        return parse_file(text)
    except ValueError:
        return empty_file()


def trusted_identity_baseline(file: dict, now: int) -> dict[str, tuple[int, int]]:
    """The PID-reuse baseline: unexpired identities first, then scans inside the coverage window."""
    baseline: dict[str, tuple[int, int]] = {}
    for identity in file["identities"]:
        if identity["updated_at"] < now - IDENTITY_RETENTION_SECS:
            continue
        baseline[session_key(identity)] = (identity["pid"], identity["pid_start_time"])
    cutoff = now - RETENTION_SECS
    for scan in file["scans"]:
        if scan["scanned_at"] >= cutoff:
            baseline.setdefault(session_key(scan), (scan["pid"], scan["pid_start_time"]))
    return dict(sorted(baseline.items()))


def _identity_from_scan(scan: dict, now: int) -> dict:
    return {"harness": scan["harness"], "workspace": scan["workspace"], "session_id": scan["session_id"],
            "pid": scan["pid"], "pid_start_time": scan["pid_start_time"], "updated_at": now}


def _ordered(record: dict, fields: tuple) -> dict:
    return {name: record[name] for name, _ in fields}


def append_samples(home: Path, new_samples: list[dict], new_scans: list[dict], now: int) -> None:
    """Merge new rows into the ring, apply the caps and write it. Retention runs on idle polls too.

    Raises ``OSError`` when the ring cannot be written; callers degrade.
    """
    file = read_samples(home)
    if file["version"] != NETWORK_SAMPLES_VERSION:
        file = empty_file()  # a shape change resets the ring rather than misreading old rows
    cutoff = now - RETENTION_SECS

    scans = {session_key(s): s for s in file["scans"] if s["scanned_at"] >= cutoff}
    identities = {session_key(i): i for i in file["identities"]
                  if i["updated_at"] >= now - IDENTITY_RETENTION_SECS}
    for scan in new_scans:
        identities[session_key(scan)] = _identity_from_scan(scan, now)
    for scan in new_scans:
        scans[session_key(scan)] = scan

    per_session: dict[str, list[dict]] = {}
    for sample in [*file["samples"], *new_samples]:
        if sample["sampled_at"] < cutoff:
            continue
        per_session.setdefault(session_key(sample), []).append(sample)
    samples: list[dict] = []
    for key in sorted(per_session):
        rows = per_session[key]
        samples.extend(rows[-MAX_ROWS_PER_SESSION:])  # keep the newest rows, by position

    write_ring(home, {
        "version": NETWORK_SAMPLES_VERSION,
        "samples": [_ordered(s, SAMPLE_FIELDS) for s in samples],
        "scans": [_ordered(scans[k], SCAN_FIELDS) for k in sorted(scans)],
        "identities": [_ordered(identities[k], IDENTITY_FIELDS) for k in sorted(identities)],
    })


def write_ring(home: Path, file: dict) -> None:
    """Write through a unique ``create_new`` temp file, then rename; the temp never outlives a failure."""
    path = samples_path(home)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(file, ensure_ascii=False, separators=(",", ":"))
    tmp = path.with_name(f"{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        with open(tmp, "x", encoding="utf-8", errors="surrogateescape") as handle:
            handle.write(text)
            handle.flush()
        os.replace(tmp, path)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def platform_unavailable() -> str | None:
    """Only Linux has the ``/proc`` sampler; elsewhere the view says so rather than showing zero."""
    if sys.platform.startswith("linux"):
        return None
    return "network samples need Linux /proc; this platform has no sampler"


def network_samples_view(home: Path, now: int) -> dict:
    """``NetworkSamplesView``: per-session coverage and samples, sorted by session key, 24 h cutoff."""
    unavailable = platform_unavailable()
    cutoff = now - RETENTION_SECS
    file = read_samples(home)
    scans = {session_key(s): s for s in file["scans"] if s["scanned_at"] >= cutoff}
    grouped: dict[str, list[dict]] = {}
    for sample in file["samples"]:
        if sample["sampled_at"] < cutoff:
            continue
        grouped.setdefault(session_key(sample), []).append(sample)

    sessions = []
    for key in sorted(set(scans) | set(grouped)):
        scan = scans.get(key)
        if scan is None:
            last = grouped[key][-1]
            scan = {"harness": last["harness"], "workspace": last["workspace"],
                    "session_id": last["session_id"], "mode": last["mode"], "pid": last["pid"],
                    "pid_start_time": last["pid_start_time"], "scanned_at": last["sampled_at"],
                    "fds_unreadable": last["fds_unreadable"], "socket_count": 0, "status": SAMPLED}
        sessions.append({
            "harness": scan["harness"], "workspace": scan["workspace"], "session_id": scan["session_id"],
            "mode": scan["mode"], "pid": scan["pid"], "pid_start_time": scan["pid_start_time"],
            "last_scanned_at": scan["scanned_at"], "fds_unreadable": scan["fds_unreadable"],
            "socket_count": scan["socket_count"], "status": scan["status"],
            "samples": [_ordered(s, SAMPLE_FIELDS) for s in grouped.get(key, [])],
        })
    return {"version": NETWORK_SAMPLES_VERSION, "generated_at": now, "unavailable": unavailable,
            "sessions": sessions}
