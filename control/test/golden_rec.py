"""The ``store_memory`` recorder shared by the replays (``crates/hub/src/golden_rec/store_memory.rs``).

Not a test module. ``StoreMemoryRec`` is ``Rec`` without its seed and dispatcher: a fresh
``CA_HOME`` per fixture file, symbols (``$sym`` and ``${sym}`` / ``${p8:sym}`` inside text),
and ``clean``, which masks embedded RFC 3339 times and ``*_hash`` values, then normalises
(uuids, times, paths), then puts back the 8-character id prefixes as ``<prefix8:...>``.
Each replay (messages, journal and wakes, memory) subclasses it with its own seed, setup
ops and command dispatch, and builds cases with ``add_setup`` and ``add_case``.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from unittest import mock

import golden_support as g

_DIGITS = "0123456789"


def ts_end(s: str, i: int) -> int | None:
    """``ts_end``: the end of an RFC 3339-looking run that starts at ``i`` (ASCII digits only)."""
    pattern = "dddd-dd-ddTdd:dd:dd"
    if i + len(pattern) > len(s):
        return None
    for k, p in enumerate(pattern):
        c = s[i + k]
        if not (c in _DIGITS if p == "d" else c == p):
            return None
    j = i + len(pattern)
    if j < len(s) and s[j] == ".":
        j += 1
        while j < len(s) and s[j] in _DIGITS:
            j += 1
    if j < len(s) and s[j] == "Z":
        return j + 1
    if (
        j + 6 <= len(s)
        and s[j] in "+-"
        and s[j + 1] in _DIGITS
        and s[j + 2] in _DIGITS
        and s[j + 3] == ":"
        and s[j + 4] in _DIGITS
        and s[j + 5] in _DIGITS
    ):
        return j + 6
    return None


class StoreMemoryRec:
    """One fresh hub per fixture file; subclasses add the seed and the dispatcher."""

    def __init__(self, command: str, *, prefix: str = "ca-golden-", env: dict[str, str] | None = None) -> None:
        self.command = command
        # The system temp dir: outside any Git work tree, which hub_export_markdown_git needs.
        self._tmp = tempfile.TemporaryDirectory(prefix=prefix)
        self.root = Path(self._tmp.name)
        self._env = mock.patch.dict(os.environ, {"CA_HOME": str(self.root), **(env or {})})
        self._env.start()
        self.norm = g.Normalizer.new()
        self.norm.add_path(str(self.root), "<hub>")
        canonical = os.path.realpath(self.root)
        if canonical != str(self.root):
            self.norm.add_path(canonical, "<hub>")
        self.syms: dict[str, str] = {}
        self.hashes: dict[str, str] = {}
        self.prefixes: list[tuple[str, str]] = []
        self.pending_setup: list[object] = []
        self.cases: list[dict] = []

    def close(self) -> None:
        self._env.stop()
        self._tmp.cleanup()

    # -- symbols

    def sym(self, name: str) -> str:
        return self.syms[name]

    def bind(self, name: str, result: object) -> None:
        if isinstance(result, str):
            self.syms[name] = result
        elif isinstance(result, list):
            for i, item in enumerate(result):
                self.bind(f"{name}.{i}", item)
        elif isinstance(result, dict):
            self.syms[name] = result["id"]
        else:
            raise ValueError(f"cannot bind {result!r}")

    def resolve(self, value: object) -> object:
        """``$name`` is a whole symbol; ``${name}`` / ``${p8:name}`` are spliced into text."""
        if isinstance(value, str):
            if value.startswith("$") and not value.startswith("${"):
                return self.sym(value[1:])
            out, rest = [], value
            while (start := rest.find("${")) != -1:
                out.append(rest[:start])
                end = rest.index("}", start)
                out.append(self.interpolate(rest[start + 2:end]))
                rest = rest[end + 1:]
            out.append(rest)
            return "".join(out)
        if isinstance(value, list):
            return [self.resolve(v) for v in value]
        if isinstance(value, dict):
            return {k: self.resolve(v) for k, v in value.items()}
        return value

    def interpolate(self, name: str) -> str:
        if name.startswith("p8:"):
            memory_id = self.sym(name[3:])
            prefix = memory_id[:8]
            label = self.norm.normalize_str(memory_id)
            if not any(p == prefix for p, _ in self.prefixes):
                self.prefixes.append((prefix, f"<prefix8:{label}>"))
            return prefix
        return self.sym(name)

    # -- cleaning: mask, then normalise, then prefixes

    def clean(self, value: object) -> object:
        return self._post(self.norm.normalize(self._prep(value)))

    def _prep(self, value: object) -> object:
        if isinstance(value, str):
            return self._mask_embedded_ts(value)
        if isinstance(value, list):
            return [self._prep(v) for v in value]
        if isinstance(value, dict):
            out = {}
            for key in sorted(value):  # serde_json::Map is a BTreeMap
                item = value[key]
                if key.endswith("_hash") and isinstance(item, str):
                    out[key] = self.hashes.setdefault(item, f"<hash:{len(self.hashes) + 1}>")
                else:
                    out[key] = self._prep(item)
            return out
        return value

    def _mask_embedded_ts(self, s: str) -> str:
        out, i, last = [], 0, 0
        while i < len(s):
            end = ts_end(s, i)
            if end is not None and g.is_rfc3339(s[i:end]):
                out.append(s[last:i])
                out.append(self.norm.normalize_str(s[i:end]))
                i = last = end
                continue
            i += 1
        out.append(s[last:])
        return "".join(out)

    def _post(self, value: object) -> object:
        if isinstance(value, str):
            for prefix, label in self.prefixes:
                value = value.replace(prefix, label)
            return value
        if isinstance(value, list):
            return [self._post(v) for v in value]
        if isinstance(value, dict):
            return {k: self._post(v) for k, v in value.items()}
        return value

    # -- cases

    def add_setup(self, op: dict, resolved: dict, result: object) -> None:
        """Record a setup step (without its ``bind``) for the next case; bind its result."""
        if "bind" in op:
            self.bind(op["bind"], result)
        self.pending_setup.append({k: v for k, v in resolved.items() if k != "bind"})

    def add_case(self, resolved: dict, output: object) -> None:
        case: dict[str, object] = {}
        if self.pending_setup:
            case["setup"] = self.clean(self.pending_setup)
            self.pending_setup = []
        case["input"] = self.clean(resolved)
        case["output"] = self.clean(output)
        self.cases.append(case)

    def effects(self, value: object) -> None:
        self.cases[-1]["effects"] = self.clean(value)

    def note(self, text: str) -> None:
        self.cases[-1]["note"] = text

    def text(self) -> str:
        assert not self.pending_setup, "setup without a case"
        return g.to_fixture_text(self.cases)
