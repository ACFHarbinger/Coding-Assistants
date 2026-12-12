"""Named terminal grid layouts (``src-tauri/src/commands/terminal_grid.rs`` and
``terminal_grid_io.rs``, #300 / U15).

Layouts are files, not ``hub.db`` rows: ``<data root>/terminal-grids/<name>.json``, written
atomically (temp file, fsync, rename) with mode 0600. Export writes the same format to a path
the caller names, with the process umask; import reads that format or an Ubuntu-terminal
alignment file (``Orientation`` / ``Widgets`` containers) and converts the latter.

The file is ``serde_json::to_string_pretty`` of ``TerminalGridLayoutFile``:
``{version, name, savedAt, canvas, layout}`` in that order, ``canvas`` ``{width, height}`` as
f64 (``1280.0``), and ``layout`` a ``serde_json::Value`` (keys sorted). Reading follows the
serde rules of that struct: ``version`` a u32, ``name`` and ``savedAt`` strings, ``canvas``
missing or null or an object of two numbers, ``layout`` required, unknown keys ignored.

Errors keep Rust's text, except that a parse error names the problem without serde's
``at line L column C`` suffix.
"""

from __future__ import annotations

import math
import os
import time
from pathlib import Path

from src.agents import paths
from src.agents.providers.values import io_error_text
from src.agents.serde_json import loads
from src.agents.store.clock import now_rfc3339
from src.agents.store.jsontext import string_text, to_compact, to_fixture_text
from src.agents.store.text import trim
from src.agents.workspace import rustpath
from src.shared.errors import JobError

MAX_LAYOUT_BYTES = 256 * 1024
U32_MAX = 2**32 - 1
UBUNTU_IMPORT_HARNESS = "claude"
UNRECOGNIZED = ("Unrecognized layout file format (expected an Agent Assistants grid layout or an "
                "Ubuntu terminal alignment)")
_NAME_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-_ ")


class LayoutFileError(ValueError):
    """A file that does not deserialize as ``TerminalGridLayoutFile``."""


def layouts_dir() -> Path:
    return paths.data_root() / "terminal-grids"


# ---------------------------------------------------------------------------- checks


def validate_layout_name(name: str) -> str:
    """The trimmed name, or a refusal: 1-64 bytes of letters, digits, space, ``.``, ``-``, ``_``."""
    trimmed = trim(name)
    if not trimmed:
        raise JobError("Layout name cannot be empty")
    if len(trimmed.encode("utf-8")) > 64:
        raise JobError("Layout name cannot exceed 64 characters")
    if "/" in trimmed or "\\" in trimmed or ".." in trimmed or "\0" in trimmed:
        raise JobError("Layout name contains invalid path characters")
    if not all(c in _NAME_CHARS for c in trimmed):
        raise JobError("Layout name must contain only letters, numbers, spaces, dots, hyphens, and underscores")
    return trimmed


def _number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def pane_count(layout: object) -> int | None:
    """Leaves in a well-formed binary split tree, or None."""
    if not isinstance(layout, dict):
        return None
    kind = layout.get("type")
    if kind == "leaf" and isinstance(layout.get("id"), str) and isinstance(layout.get("harness"), str):
        return 1
    if (kind == "split" and isinstance(layout.get("id"), str) and layout.get("direction") in ("row", "col")
            and _number(layout.get("ratio")) and "first" in layout and "second" in layout):
        first = pane_count(layout["first"])
        second = pane_count(layout["second"]) if first is not None else None
        return None if second is None else first + second
    return None


def canvas_arg(value: object, where: str = "canvas") -> dict | None:
    """``Option<TerminalGridCanvas>`` from JSON: null or ``{width, height}`` numbers, as floats."""
    if value is None:
        return None
    if not isinstance(value, dict):
        raise LayoutFileError(f"{where} must be an object or null")
    canvas = {}
    for key in ("width", "height"):
        if key not in value:
            raise LayoutFileError(f"{where}: missing field `{key}`")
        if not _number(value[key]):
            raise LayoutFileError(f"{where}.{key} must be a number")
        canvas[key] = float(value[key])
    return canvas


def validate_layout(layout: object, canvas: dict | None) -> None:
    if not isinstance(layout, dict):
        raise JobError("Terminal grid layout must be a JSON object")
    if len(to_compact(layout).encode("utf-8")) > MAX_LAYOUT_BYTES:
        raise JobError("Terminal grid layout cannot exceed 256 KiB")
    if canvas is not None:
        width, height = canvas["width"], canvas["height"]
        if not (math.isfinite(width) and math.isfinite(height)) or width <= 0.0 or height <= 0.0:
            raise JobError("Terminal grid canvas dimensions must be finite positive numbers")


# ---------------------------------------------------------------------------- the file format


def as_value(layout: object) -> object:
    """``layout`` as a ``serde_json::Value`` holds it: every object's keys sorted bytewise (Rust's
    serde_json is built without ``preserve_order``), so answers match what the file stores."""
    return loads(to_compact(layout))


def layout_file(name: str, canvas: dict | None, layout: object, saved_at: str | None = None) -> dict:
    return {"version": 1, "name": name, "savedAt": saved_at or now_rfc3339(), "canvas": canvas,
            "layout": as_value(layout)}


def _indent(text: str) -> str:
    return text.replace("\n", "\n  ")


def file_text(data: dict) -> str:
    """``serde_json::to_string_pretty(&TerminalGridLayoutFile)``: struct order, no final newline."""
    canvas = data["canvas"]
    if canvas is None:
        canvas_text = "null"
    else:
        width, height = to_compact(canvas["width"]), to_compact(canvas["height"])  # serde's f64 text
        canvas_text = f'{{\n    "width": {width},\n    "height": {height}\n  }}'
    layout_text = _indent(to_fixture_text(data["layout"]).rstrip("\n"))
    return (
        "{\n"
        f'  "version": {data["version"]},\n'
        f'  "name": {string_text(data["name"])},\n'
        f'  "savedAt": {string_text(data["savedAt"])},\n'
        f'  "canvas": {canvas_text},\n'
        f'  "layout": {layout_text}\n'
        "}"
    )


def parse_layout_file(text: str) -> dict:
    """``serde_json::from_str::<TerminalGridLayoutFile>``; raises ``LayoutFileError``."""
    try:
        value = loads(text)
    except ValueError as err:
        raise LayoutFileError(str(err)) from err
    return layout_file_from_value(value)


def layout_file_from_value(value: object) -> dict:
    if not isinstance(value, dict):
        raise LayoutFileError("invalid type: expected struct TerminalGridLayoutFile")
    for key in ("version", "name", "savedAt", "layout"):
        if key not in value:
            raise LayoutFileError(f"missing field `{key}`")
    version = value["version"]
    if isinstance(version, bool) or not isinstance(version, int) or not 0 <= version <= U32_MAX:
        raise LayoutFileError("version must be an integer from 0 to 4294967295")
    for key in ("name", "savedAt"):
        if not isinstance(value[key], str):
            raise LayoutFileError(f"{key} must be a string")
    canvas = canvas_arg(value.get("canvas"))
    return {"version": version, "name": value["name"], "savedAt": value["savedAt"], "canvas": canvas,
            "layout": as_value(value["layout"])}


def write_layout_file_atomic(target: Path, serialized: str, private: bool) -> None:
    """Temp file beside ``target``, fsync, rename; ``private`` forces mode 0600."""
    name = target.name
    if not name:
        raise JobError("Layout file path has no file name")
    temp = target.parent / f".{name}.tmp.{os.getpid()}.{time.time_ns()}"
    try:
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_CLOEXEC", 0)
        fd = os.open(temp, flags, 0o600 if private else 0o666)
        with os.fdopen(fd, "wb") as handle:
            handle.write(serialized.encode("utf-8"))
            handle.flush()
            os.fsync(handle.fileno())
    except OSError as err:
        temp.unlink(missing_ok=True)
        raise JobError(f"failed to write temporary layout file: {io_error_text(err)}", 500) from err
    try:
        os.replace(temp, target)
    except OSError as err:
        temp.unlink(missing_ok=True)
        raise JobError(f"failed to commit layout file: {io_error_text(err)}", 500) from err
    if private:
        try:
            os.chmod(target, 0o600)
        except OSError as err:
            raise JobError(f"failed to secure layout file permissions: {io_error_text(err)}", 500) from err


def _read(path: Path) -> str:
    try:
        raw = path.read_bytes()
    except OSError as err:
        raise JobError(f"failed to read layout file: {io_error_text(err)}", 500) from err
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as err:
        raise JobError("failed to read layout file: stream did not contain valid UTF-8") from err


# ---------------------------------------------------------------------------- named layouts


def save_layout(name: str, layout: object, canvas: dict | None) -> dict:
    """``hub_save_terminal_grid_layout``: write ``<name>.json`` and return what was written."""
    valid_name = validate_layout_name(name)
    validate_layout(layout, canvas)
    directory = layouts_dir()
    try:
        directory.mkdir(parents=True, exist_ok=True)
    except OSError as err:
        raise JobError(f"failed to create terminal-grids directory: {io_error_text(err)}", 500) from err
    data = layout_file(valid_name, canvas, layout)
    write_layout_file_atomic(directory / f"{valid_name}.json", file_text(data), True)
    return data


def _named_path(name: str) -> Path:
    return layouts_dir() / f"{validate_layout_name(name)}.json"


def load_layout(name: str) -> dict:
    """``hub_load_terminal_grid_layout``."""
    target = _named_path(name)
    if not target.exists():
        raise JobError(f"Layout '{trim(name)}' not found", 404)
    try:
        return parse_layout_file(_read(target))
    except LayoutFileError as err:
        raise JobError(f"failed to parse layout JSON: {err}", 500) from err


def list_layouts() -> list[dict]:
    """``hub_list_terminal_grid_layouts``: ``{name, savedAt, paneCount}`` by name; bad files skipped."""
    directory = layouts_dir()
    if not directory.exists():
        return []
    try:
        names = os.listdir(directory)
    except OSError as err:
        raise JobError(f"failed to read terminal-grids directory: {io_error_text(err)}", 500) from err
    summaries = []
    for entry in names:
        if not os.fsencode(entry).decode("utf-8", errors="replace").endswith(".json"):
            continue
        try:
            data = parse_layout_file((directory / entry).read_bytes().decode("utf-8"))
            name = validate_layout_name(data["name"])
        except (OSError, UnicodeDecodeError, LayoutFileError, JobError):
            continue
        count = pane_count(data["layout"])
        if count is None:
            continue
        summaries.append({"name": name, "savedAt": data["savedAt"], "paneCount": count})
    summaries.sort(key=lambda summary: summary["name"])
    return summaries


def delete_layout(name: str) -> None:
    """``hub_delete_terminal_grid_layout``."""
    target = _named_path(name)
    if not target.exists():
        raise JobError(f"Layout '{trim(name)}' not found", 404)
    try:
        target.unlink()
    except OSError as err:
        raise JobError(f"failed to delete layout file: {io_error_text(err)}", 500) from err


# ---------------------------------------------------------------------------- export and import


def layout_file_path(raw: str, for_export: bool) -> str:
    """``validate_layout_file_path``: absolute; an export gets ``.json`` and needs its folder."""
    path = trim(raw)
    if not path:
        raise JobError("Layout file path cannot be empty")
    if "\0" in path:
        raise JobError("Layout file path contains invalid characters")
    if not path.startswith("/"):
        raise JobError("Layout file path must be absolute")
    if for_export:
        ext = rustpath.extension(path)
        if ext is None or ext.lower() != "json" or not ext.isascii():
            path = rustpath.with_extension(path, "json")
        parent = rustpath.parent(path)
        if parent is None:
            raise JobError("Layout file path has no parent directory")
        if not Path(parent).is_dir():
            raise JobError(f"Directory '{parent}' does not exist")
    elif not Path(path).is_file():
        raise JobError(f"Layout file '{path}' not found", 404)
    return path


def export_layout(path: str, layout: object, canvas: dict | None) -> dict:
    """``hub_export_terminal_grid_layout``: the file stem becomes the name."""
    target = layout_file_path(path, True)
    validate_layout(layout, canvas)
    stem = rustpath.file_stem(target)
    name = trim(stem) if stem is not None else ""
    if not name:
        raise JobError("Layout file path has no usable file name")
    data = layout_file(name, canvas, layout)
    write_layout_file_atomic(Path(target), file_text(data), False)
    return data


def _ubuntu_node(value: object, counter: list[int]) -> dict:
    if not isinstance(value, dict):
        raise JobError("Ubuntu layout widget must be a JSON object")
    if "Widgets" in value:
        orientation = value.get("Orientation")
        if not isinstance(orientation, str):
            raise JobError("Ubuntu layout container is missing 'Orientation'")
        directions = {"Horizontal": "row", "Vertical": "col"}
        if orientation not in directions:
            raise JobError(f"Ubuntu layout container has unknown Orientation '{orientation}'")
        widgets = value["Widgets"]
        if not isinstance(widgets, list):
            raise JobError("Ubuntu layout container 'Widgets' must be an array")
        if not widgets:
            raise JobError("Ubuntu layout container has no widgets")
        return _ubuntu_fold(widgets, directions[orientation], counter)
    cwd = value.get("WorkingDirectory")
    if not isinstance(cwd, str):
        raise JobError("Ubuntu layout widget is neither a container nor a terminal leaf (no 'WorkingDirectory')")
    counter[0] += 1
    return {"type": "leaf", "id": f"leaf-import-{counter[0]}", "harness": UBUNTU_IMPORT_HARNESS, "cwd": cwd}


def _ubuntu_fold(widgets: list, direction: str, counter: list[int]) -> dict:
    """An n-ary container as nested binary splits, each child an equal share (ratio 1/n)."""
    first = _ubuntu_node(widgets[0], counter)
    if len(widgets) == 1:
        return first
    counter[0] += 1
    split_id = f"split-import-{counter[0]}"
    second = _ubuntu_fold(widgets[1:], direction, counter)
    return {"type": "split", "id": split_id, "direction": direction, "ratio": 1.0 / len(widgets),
            "first": first, "second": second}


def import_layout(path: str) -> dict:
    """``hub_import_terminal_grid_layout``: a CA v1 file as stored, or a converted Ubuntu one."""
    source = layout_file_path(path, False)
    content = _read(Path(source))
    if len(content.encode("utf-8")) > MAX_LAYOUT_BYTES:
        raise JobError("Terminal grid layout file cannot exceed 256 KiB")
    stem = rustpath.file_stem(source)
    name = (trim(stem) if stem is not None else "") or "imported-layout"
    try:
        data = parse_layout_file(content)
    except LayoutFileError:
        data = None
    if data is not None:
        if pane_count(data["layout"]) is None:
            raise JobError("Saved layout has an invalid tree shape")
        return data
    try:
        parsed = loads(content)
    except ValueError as err:
        raise JobError(f"failed to parse layout JSON: {err}") from err
    if isinstance(parsed, dict) and "Widgets" in parsed:
        layout = _ubuntu_node(parsed, [0])
        if pane_count(layout) is None:
            raise JobError("Converted Ubuntu layout has an invalid tree shape")
        return layout_file(name, None, layout)
    raise JobError(UNRECOGNIZED)
