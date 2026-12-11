"""The Python side of the golden-fixture harness (plan §7, lane P1 fixtures).

Every port lane checks its Python code against ``fixtures/golden/<area>/`` with these helpers.
They are faithful ports of the Rust recorder code, so a byte compare means what it says:

* ``fixture_path`` / ``load_fixture`` / ``fixture_text``: read a fixture (read-only; never write).
* ``to_fixture_text`` / ``to_compact``: serde_json's pretty and compact output (sorted keys,
  two-space indent, non-ASCII unescaped, serde's float layout, trailing newline for the pretty
  form). Port of ``hub::golden::to_fixture_text``.
* ``Normalizer``: port of ``hub::golden::Normalizer`` (``crates/hub/src/golden.rs``). UUIDs
  anywhere in a string become ``<uuid:N>``; a string that is a whole RFC 3339 timestamp
  becomes ``<ts:N>``; registered path prefixes become their label, longest first. Numbers are
  given in first-seen order and objects are walked in sorted key order, key before value.
* ``is_rfc3339`` / ``parse_rfc3339``: chrono 0.4.45's ``DateTime::parse_from_rfc3339``.
* ``reassemble_seeded_db``: rebuild ``schema/seeded-hub.db`` from its parts into a temp dir,
  checking every size and SHA-256 in the manifest.
* ``master_rows`` / ``columns_fixture`` / ``seeded_rows``: the schema recorder's dumps
  (``crates/hub/src/golden_rec/schema.rs``), for a stdlib ``sqlite3`` connection.
* ``StoreWorkReplay``: replays ``store_work/_script.json`` the way
  ``crates/hub/src/golden_rec/store_work.rs`` does and yields normalised cases.
* ``TempCaHome``: a unittest mixin that points ``CA_HOME`` at a fresh temp dir per test, so
  a route under test never opens the real data root.

The ``store_memory`` recorder (``golden_rec/store_memory.rs``: symbols, ``${p8:}`` prefixes,
time and ``*_hash`` masking, cleaning order) is ``golden_rec.StoreMemoryRec``, kept in its own
file so this one stays short; the messages, journal and memory replays subclass it.

Import it as ``golden_support``: ``unittest discover -s test`` puts ``control/test`` on
``sys.path``.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import tempfile
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from unittest import mock

from src.agents.store.clock import Rfc3339Error, is_rfc3339, parse_rfc3339
from src.agents.store.jsontext import to_compact, to_fixture_text

REPO_ROOT = Path(__file__).resolve().parents[2]
GOLDEN_ROOT = REPO_ROOT / "fixtures" / "golden"

SEEDED_MANIFEST = "seeded-hub.db.manifest.json"
PART_MAX = 1_000_000  # largest seeded-hub.db part, bytes (golden_rec/schema.rs)
INLINE_BLOB_MAX = 2048  # blobs up to this size are hex in seeded-rows.json

# ---------------------------------------------------------------------------- fixtures


def _is_plain_segment(name: str) -> bool:
    return bool(name) and name not in {".", ".."} and "/" not in name and "\\" not in name


def fixture_path(area: str, name: str) -> Path:
    """``fixtures/golden/<area>/<name>``; both parts must be plain file names."""
    if not (_is_plain_segment(area) and _is_plain_segment(name)):
        raise ValueError(f"fixture area and name must be plain file names: {area}/{name}")
    return GOLDEN_ROOT / area / name


def fixture_text(area: str, name: str) -> str:
    return fixture_path(area, name).read_text(encoding="utf-8")


def load_fixture(area: str, name: str) -> object:
    return json.loads(fixture_text(area, name))


# ---------------------------------------------------------------------------- Normalizer

_HEX = frozenset("0123456789abcdefABCDEF")


def _is_uuid(window: str) -> bool:
    return len(window) == 36 and all(
        c == "-" if i in (8, 13, 18, 23) else c in _HEX for i, c in enumerate(window)
    )


@dataclass
class Normalizer:
    """Port of ``hub::golden::Normalizer``. ``Normalizer.new()`` also maps ``$HOME``."""

    uuids: dict[str, str] = field(default_factory=dict)
    timestamps: dict[str, str] = field(default_factory=dict)
    paths: list[tuple[str, str]] = field(default_factory=list)

    @classmethod
    def new(cls) -> Normalizer:
        n = cls()
        home = os.environ.get("HOME", "")
        if home:
            n.add_path(home, "<home>")
        return n

    def add_path(self, prefix: str, label: str) -> None:
        """Replace ``prefix`` with ``label`` in every string. Longer prefixes win."""
        self.paths.append((prefix, label))
        # Rust sorts by byte length, longest first; the sort is stable.
        self.paths.sort(key=lambda pair: -len(pair[0].encode("utf-8")))

    def normalize(self, value: object) -> object:
        if isinstance(value, str):
            return self.normalize_str(value)
        if isinstance(value, list):
            return [self.normalize(item) for item in value]
        if isinstance(value, dict):
            out: dict[str, object] = {}
            for key in sorted(value):
                new_key = self.normalize_str(key)
                out[new_key] = self.normalize(value[key])
            return out
        return value

    def normalize_str(self, s: str) -> str:
        if is_rfc3339(s):
            if s not in self.timestamps:
                self.timestamps[s] = f"<ts:{len(self.timestamps) + 1}>"
            return self.timestamps[s]
        out = s
        for prefix, label in self.paths:
            if prefix:
                out = out.replace(prefix, label)
        return self._replace_uuids(out)

    def _replace_uuids(self, s: str) -> str:
        out: list[str] = []
        i = 0
        while i < len(s):
            window = s[i : i + 36]
            if _is_uuid(window):
                key = window.lower()
                if key not in self.uuids:
                    self.uuids[key] = f"<uuid:{len(self.uuids) + 1}>"
                out.append(self.uuids[key])
                i += 36
            else:
                out.append(s[i])
                i += 1
        return "".join(out)

    def absorb(self, recorded: object) -> None:
        """Advance the counters past every placeholder in an already-normalised value.

        Used when a replay skips a step another lane has not ported yet: the recorded case
        shows which numbers that step used, so later steps keep the recorder's numbering.
        A raw value from a skipped step that reappears later cannot be mapped; the byte
        compare then fails and says so.
        """
        for kind, table in (("uuid", self.uuids), ("ts", self.timestamps)):
            highest = max(
                (int(n) for text in _strings(recorded) for n in re.findall(rf"<{kind}:(\d+)>", text)),
                default=0,
            )
            while len(table) < highest:
                table[f"\0absorbed-{kind}-{len(table) + 1}"] = f"<{kind}:{len(table) + 1}>"


def _strings(value: object) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)
    elif isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from _strings(item)


# ---------------------------------------------------------------------------- schema dumps


def reassemble_seeded_db(dest_dir: Path) -> Path:
    """Write ``<dest_dir>/hub.db`` from ``schema/seeded-hub.db.part-NN`` and check the manifest."""
    manifest = load_fixture("schema", SEEDED_MANIFEST)
    assert isinstance(manifest, dict)
    chunks: list[bytes] = []
    for part in manifest["parts"]:
        chunk = fixture_path("schema", part["name"]).read_bytes()
        if len(chunk) > PART_MAX:
            raise ValueError(f"{part['name']} is larger than {PART_MAX} bytes")
        if len(chunk) != part["len"]:
            raise ValueError(f"{part['name']} is {len(chunk)} bytes; the manifest says {part['len']}")
        if hashlib.sha256(chunk).hexdigest() != part["sha256"]:
            raise ValueError(f"{part['name']} does not match its manifest sha256")
        chunks.append(chunk)
    data = b"".join(chunks)
    if len(data) != manifest["len"] or hashlib.sha256(data).hexdigest() != manifest["sha256"]:
        raise ValueError("seeded-hub.db parts do not match their manifest")
    dest = Path(dest_dir) / "hub.db"
    dest.write_bytes(data)
    return dest


def _lossy_text(raw: bytes) -> str:
    return raw.decode("utf-8", errors="replace")  # String::from_utf8_lossy


def read_connection(db: Path) -> sqlite3.Connection:
    """A read-only connection that returns TEXT the way the recorder does."""
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    conn.text_factory = _lossy_text
    return conn


def _cell(value: object) -> object:
    """``value_ref_to_json`` in golden_rec/schema.rs."""
    if isinstance(value, (bytes, memoryview)):
        blob = bytes(value)
        if len(blob) <= INLINE_BLOB_MAX:
            return {"blob_hex": blob.hex()}
        return {"blob_len": len(blob), "blob_sha256": hashlib.sha256(blob).hexdigest()}
    return value


def query_objects(conn: sqlite3.Connection, sql: str) -> list[dict[str, object]]:
    cur = conn.execute(sql)
    names = [d[0] for d in cur.description]
    return [{name: _cell(v) for name, v in zip(names, row)} for row in cur.fetchall()]


def _quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def table_names(conn: sqlite3.Connection) -> list[str]:
    return [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]


def master_rows(conn: sqlite3.Connection) -> list[dict[str, object]]:
    return query_objects(conn, "SELECT type, name, tbl_name, sql FROM sqlite_master ORDER BY type, name")


def columns_fixture(conn: sqlite3.Connection, skip: frozenset[str] = frozenset()) -> dict[str, object]:
    """``columns_fixture`` in golden_rec/schema.rs (PRAGMA dumps per table)."""
    tables: dict[str, object] = {}
    for table in table_names(conn):
        if table in skip:
            continue
        q = _quote_ident(table)
        indexes = sorted(query_objects(conn, f"PRAGMA index_list({q})"), key=lambda i: str(i["name"]))
        tables[table] = {
            "table_info": query_objects(conn, f"PRAGMA table_info({q})"),
            "table_xinfo": query_objects(conn, f"PRAGMA table_xinfo({q})"),
            "index_list": indexes,
            "index_xinfo": {
                str(i["name"]): query_objects(conn, f"PRAGMA index_xinfo({_quote_ident(str(i['name']))})")
                for i in indexes
            },
            "foreign_key_list": query_objects(conn, f"PRAGMA foreign_key_list({q})"),
        }
    return tables


def seeded_rows(conn: sqlite3.Connection, skip: frozenset[str] = frozenset({"memory_vectors"})) -> dict[str, object]:
    """``seeded_rows`` in golden_rec/schema.rs: every row of every table, normalised.

    ``memory_vectors`` is skipped by default: it is a vec0 table, which stdlib sqlite3
    cannot read. Its shadow tables are plain tables and are read.
    """
    raw: dict[str, object] = {}
    for table in table_names(conn):
        if table in skip:
            continue
        try:
            rows = query_objects(conn, f"SELECT rowid AS _rowid, * FROM {_quote_ident(table)}")
        except sqlite3.OperationalError:  # WITHOUT ROWID tables have no rowid column
            rows = query_objects(conn, f"SELECT * FROM {_quote_ident(table)}")
        rows.sort(key=to_compact)
        raw[table] = rows
    normalized = Normalizer.new().normalize(raw)
    assert isinstance(normalized, dict)
    return normalized


# ---------------------------------------------------------------------------- store_work replay

STORE_WORK = "store_work"
VOLATILE_NUMBERS = frozenset({"age_seconds", "duration_seconds"})
HASH_KEYS = frozenset({"content_hash", "event_hash", "previous_hash"})


class CommandError(Exception):
    """A command's ``Err(String)``; ``str()`` is the text the fixture records."""


class NotPorted(Exception):
    """Raised by a dispatcher for a command no lane has ported yet; the step is skipped."""


@dataclass
class ReplayContext:
    root: Path  # T
    home: Path  # T/hub, the hub data directory


def _ts_at(text: str, at: int) -> tuple[int, str] | None:
    """``ts_at`` in store_work.rs: an RFC 3339 time (or the handoff file-name form) at ``at``."""
    t = text[at:]

    def is_digit(k: int) -> bool:
        return k < len(t) and t[k] in "0123456789"

    def is_(k: int, c: str) -> bool:
        return k < len(t) and t[k] == c

    sep = "-" if is_(13, "-") else ":"
    if not all(is_digit(k) for k in (0, 1, 2, 3, 5, 6, 8, 9, 11, 12, 14, 15, 17, 18)):
        return None
    if not all(is_(k, c) for k, c in ((4, "-"), (7, "-"), (10, "T"), (13, sep), (16, sep))):
        return None
    out = f"{t[:13]}:{t[14:16]}:{t[17:19]}"
    end = 19
    if is_(end, "-" if sep == "-" else ".") and is_digit(end + 1):
        start = end + 1
        end = start
        while is_digit(end):
            end += 1
        out = f"{out}.{t[start:end]}"
    zone = all(is_digit(end + k) for k in (1, 2, 4, 5)) and is_(end + 3, sep)
    if is_(end, "Z"):
        out, end = out + "Z", end + 1
    elif (is_(end, "+") or is_(end, "-")) and zone:
        out = f"{out}{t[end:end + 3]}:{t[end + 4:end + 6]}"
        end += 6
    else:
        return None
    if not is_rfc3339(out):
        return None
    return at + end, out


def _scrub(norm: Normalizer, text: str, output: bool) -> str:
    if not output and is_rfc3339(text):
        return text
    out: list[str] = []
    at = 0
    while at < len(text):
        found = _ts_at(text, at) if output else None
        if found:
            end, ts = found
            out.append(norm.normalize_str(ts))
            at = end
        else:
            out.append(text[at])
            at += 1
    return norm.normalize_str("".join(out))


def walk(norm: Normalizer, value: object, output: bool) -> object:
    """``walk`` in store_work.rs."""
    if isinstance(value, str):
        return _scrub(norm, value, output)
    if isinstance(value, list):
        return [walk(norm, item, output) for item in value]
    if isinstance(value, dict):
        out: dict[str, object] = {}
        for key in sorted(value):
            item = value[key]
            is_number = isinstance(item, (int, float)) and not isinstance(item, bool)
            if output and is_number and key in VOLATILE_NUMBERS:
                out[key] = 0
            elif output and isinstance(item, str) and len(item.encode()) == 64 and key in HASH_KEYS:
                out[key] = "<sha256>"
            else:
                out[_scrub(norm, key, output)] = walk(norm, item, output)
        return out
    return value


def _subst(value: object, bound: dict[str, object], cx: ReplayContext) -> object:
    text = to_compact(value).replace("@hub", str(cx.home)).replace("@tmp", str(cx.root))
    for name in sorted(bound):
        text = text.replace(f'"${name}"', to_compact(bound[name]))
    if '"$' in text:
        raise ValueError(f"unbound variable in {text}")
    return json.loads(text)


def _pointer(value: object, pointer: str) -> object:
    """RFC 6901 lookup as ``serde_json::Value::pointer``; raises KeyError when missing."""
    if pointer == "":
        return value
    if not pointer.startswith("/"):
        raise KeyError(pointer)
    for token in pointer[1:].split("/"):
        token = token.replace("~1", "/").replace("~0", "~")
        if isinstance(value, dict):
            value = value[token]
        elif isinstance(value, list):
            if not token.isdigit() or (token.startswith("0") and len(token) > 1):
                raise KeyError(token)
            value = value[int(token)]
        else:
            raise KeyError(token)
    return value


def bind(out: object, pointer: str) -> object:
    """``/outer#/inner`` reads ``inner`` from the JSON text found at ``outer``."""
    outer, _, inner = pointer.partition("#")
    found = _pointer(out, outer)
    if not inner:
        return found
    if not isinstance(found, str):
        raise KeyError(pointer)
    return _pointer(json.loads(found), inner)


def recorded_cases() -> dict[tuple[str, int], tuple[str, dict]]:
    """Every case in ``store_work/<command>.json``, keyed by (family, step)."""
    cases: dict[tuple[str, int], tuple[str, dict]] = {}
    for path in sorted((GOLDEN_ROOT / STORE_WORK).glob("*.json")):
        if path.name.startswith("_"):
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        for case in data["cases"]:
            cases[(case["family"], case["step"])] = (data["command"], case)
    return cases


Dispatch = Callable[[ReplayContext, str, dict], object]


@dataclass
class ReplayResult:
    family: str
    replayed: dict[str, list[dict]]  # command -> normalised cases this replay produced
    skipped: list[tuple[int, str]]  # (step, command) absorbed from the fixtures


class StoreWorkReplay:
    """Replays one ``_script.json`` family like ``record_store_work`` (store_work.rs).

    ``dispatch(cx, cmd, input)`` runs a command and returns its JSON output, raises
    ``CommandError(text)`` for an ``Err``, or ``NotPorted`` for a command that has no Python
    port yet. A skipped step's recorded case is absorbed into the Normalizer (see
    ``Normalizer.absorb``); a skipped ``setup.*`` step, or a ported step that needs a value
    only a skipped step bound, is an error because the replay would no longer be faithful.

    Each family runs in a fresh temp dir ``T`` with the hub at ``T/hub``; ``prepare(cx)``
    runs before the first step (for example to point ``CA_HOME`` at ``cx.home``).
    """

    def __init__(self, dispatch: Dispatch, step_gap: float = 0.003) -> None:
        self.dispatch = dispatch
        self.step_gap = step_gap
        self.script = load_fixture(STORE_WORK, "_script.json")
        self.recorded = recorded_cases()

    def family(self, name: str) -> dict:
        for family in self.script["families"]:  # type: ignore[index]
            if family["name"] == name:
                return family
        raise KeyError(name)

    def run(self, name: str, prepare: Callable[[ReplayContext], object] | None = None) -> ReplayResult:
        family = self.family(name)
        with tempfile.TemporaryDirectory(prefix="ca-golden-") as tmp:
            cx = ReplayContext(root=Path(tmp), home=Path(tmp) / "hub")
            if prepare is not None:
                prepare(cx)
            norm = Normalizer.new()
            norm.add_path(str(cx.root), "<tmp>")
            norm.add_path(str(cx.home), "<hub>")
            bound: dict[str, object] = {}
            unbound: set[str] = set()  # names bound by skipped steps
            result = ReplayResult(name, {}, [])
            for step, item in enumerate(family["steps"]):
                time.sleep(self.step_gap)  # the recorder keeps steps on distinct milliseconds
                cmd = item["cmd"]
                needs = any(f'"${v}"' in to_compact(item["input"]) for v in unbound)
                try:
                    if needs:
                        raise NotPorted(f"step {step} uses a value bound by a skipped step")
                    payload = _subst(item["input"], bound, cx)
                    out, err = self.dispatch(cx, cmd, payload), None
                except CommandError as exc:
                    out, err = None, str(exc)
                except NotPorted:
                    if cmd.startswith("setup."):
                        raise  # a skipped setup step changes state the fixtures depend on
                    result.skipped.append((step, cmd))
                    unbound.update(item.get("bind", {}))
                    norm.absorb(self._recorded(name, step)[1])
                    continue
                failed = item.get("expect") == "error"
                if (err is not None) != failed:
                    raise AssertionError(f"{name} {step} {cmd}: expected {'an error' if failed else 'success'}, got {err or out!r}")
                for var, pointer in item.get("bind", {}).items():
                    bound[var] = bind(out, pointer)
                if cmd.startswith("setup."):
                    continue
                case: dict[str, object] = {"family": name, "step": step, "input": walk(norm, payload, False)}
                if err is None:
                    case["output"] = walk(norm, out, True)
                else:
                    case["error"] = walk(norm, err, True)
                result.replayed.setdefault(cmd, []).append(case)
            return result

    def _recorded(self, family: str, step: int) -> tuple[str, dict]:
        found = self.recorded.get((family, step))
        if found is None:
            raise KeyError(f"no recorded case for {family} step {step}")
        return found


# ---------------------------------------------------------------------------- test isolation


class TempCaHome:
    """unittest mixin: ``CA_HOME`` is a fresh temp dir (``self.ca_home``) for each test.

    Routes open ``paths.data_root()``; without this they would open the real data root.
    """

    def setUp(self) -> None:
        super().setUp()  # type: ignore[misc]
        tmp = tempfile.TemporaryDirectory(prefix="ca-test-")
        self.addCleanup(tmp.cleanup)  # type: ignore[attr-defined]
        self.tmp = Path(tmp.name)
        self.ca_home = self.tmp / "hub"
        patcher = mock.patch.dict(os.environ, {"CA_HOME": str(self.ca_home)})
        patcher.start()
        self.addCleanup(patcher.stop)  # type: ignore[attr-defined]
