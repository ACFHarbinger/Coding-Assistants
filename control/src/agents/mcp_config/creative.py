"""The creative-tool MCP bridges (``crates/hub/src/mcp/creative.rs`` and
``src-tauri/src/commands/settings/creative_tools.rs``).

Each bridge is the ``coding-assistants-mcp`` binary with a tool name as its first argument.
Enabling one writes it, with ``--workspace <path>`` appended, into the workspace's Claude,
Gemini and opencode configs; a bridge whose binary cannot be found stays enabled in the
registry but is not written anywhere. Codex gets a copy-paste snippet instead, because its
config is user-global. The ``--allow-*`` flag of a bridge is reported, never set.

The binary is looked up on ``PATH`` first, as Rust does. The Rust bundle was deleted in lane
R2 and its last four servers in lane X2, so every tool falls back to the checkout's launcher
``mcp/bin/coding-assistants-mcp``, which takes the same arguments. The four headless Rogue Play
servers (inkscape, media, colab, comfyui) are catalog rows too: no editor to reach, so they have no
port and no ``--allow-*`` flag, and the launcher runs them like the nine editor bridges.
"""

from __future__ import annotations

from pathlib import Path
from typing import NamedTuple

from src.agents import mcp_config
from src.agents.mcp_config import McpServerEntry, registry, seams
from src.agents.routes._body import with_hub
from src.agents.store.hub import Hub
from src.agents.store.text import split_whitespace
from src.shared.errors import JobError

SUFFIX = "creative"
BINARY = "coding-assistants-mcp"
LAUNCHER = Path(__file__).resolve().parents[4] / "mcp" / "bin" / BINARY
EDITOR_BRIDGES = frozenset({"ableton", "aseprite", "blender", "clipstudio", "godot", "krita", "opentoonz", "unity",
                            "unreal"})  # the launcher's PORTED
ART_SERVERS = frozenset({"colab", "comfyui", "inkscape", "media"})  # the launcher's ART_SERVERS (from Rogue Play)
PYTHON_PORTS = EDITOR_BRIDGES | ART_SERVERS


class CreativeTool(NamedTuple):
    key: str
    display_name: str
    binary: str
    default_args: tuple[str, ...]
    transport: str
    port: int | None
    gated_flag: str | None
    app_process_names: tuple[str, ...]


def _tool(name: str, display: str, args: tuple[str, ...], transport: str, port: int | None,
          gated: str | None, processes: tuple[str, ...]) -> CreativeTool:
    return CreativeTool(f"coding-assistants-mcp-{name}", display, BINARY, args, transport, port, gated, processes)


CATALOG: tuple[CreativeTool, ...] = (
    _tool("blender", "Blender", ("blender", "--port", "9765"), "socket", 9765, "--allow-run-python", ("blender",)),
    _tool("krita", "Krita", ("krita", "--port", "9766"), "socket", 9766, "--allow-run-python", ("krita",)),
    _tool("godot", "Godot", ("godot", "--port", "9767"), "socket", 9767, "--allow-run-script", ("godot", "godot4")),
    _tool("aseprite", "Aseprite", ("aseprite",), "subprocess", None, "--allow-apply-script", ("aseprite",)),
    _tool("unreal", "Unreal Editor", ("unreal", "--port", "9768"), "socket", 9768, "--allow-run-python",
          ("UnrealEditor", "UE4Editor")),
    _tool("unity", "Unity Editor", ("unity", "--port", "9769"), "socket", 9769, "--allow-menu-exec",
          ("Unity", "unity-editor")),
    _tool("opentoonz", "OpenToonz", ("opentoonz",), "file-parse", None, "--allow-render", ("OpenToonz", "opentoonz")),
    _tool("ableton", "Ableton Live", ("ableton", "--port", "9770"), "socket", 9770, "--allow-run-lom",
          ("Live", "Ableton Live")),
    _tool("clipstudio", "CLIP STUDIO PAINT", ("clipstudio",), "stdio-host", None, None, ("CLIPStudioPaint",)),
    # Headless tools from Rogue Play: they run a CLI per call (Inkscape, FFmpeg, comfy-cli, the colab CLI),
    # so there is no app to detect, no port and no gated flag. colab is online.
    _tool("inkscape", "Inkscape", ("inkscape",), "subprocess", None, None, ()),
    _tool("media", "FFmpeg media tools", ("media",), "subprocess", None, None, ()),
    _tool("colab", "Google Colab", ("colab",), "subprocess", None, None, ()),
    _tool("comfyui", "ComfyUI node and build tools", ("comfyui",), "subprocess", None, None, ()),
)


def tool(key: str) -> CreativeTool | None:
    return next((t for t in CATALOG if t.key == key), None)


def owned_keys() -> list[str]:
    return [t.key for t in CATALOG]


def resolve(spec: CreativeTool) -> Path | None:
    """The bridge binary: ``PATH`` first, then the ``mcp/`` launcher for a Python-ported tool."""
    found = registry.resolve_binary(spec.binary)
    if found is not None:
        return found
    if spec.default_args[0] in PYTHON_PORTS and LAUNCHER.is_file():
        return LAUNCHER
    return None


def entry_for(spec: CreativeTool, binary_path: str) -> McpServerEntry:
    return McpServerEntry(spec.key, binary_path, spec.default_args)


def with_workspace_flag(entry: McpServerEntry, workspace: str) -> McpServerEntry:
    """Append ``--workspace <path>`` unless the entry already carries the flag."""
    if "--workspace" in entry.args:
        return entry
    return entry._replace(args=(*entry.args, "--workspace", workspace))


def apply_to_workspace(workspace: str, entries: list[McpServerEntry]) -> list[str]:
    """Make exactly ``entries`` (binaries already resolved) the workspace's creative bridges."""
    flagged = [with_workspace_flag(e, workspace) for e in entries]
    return registry.apply_to_workspace(workspace, flagged, owned_keys(),
                                       "creative-tool registration requires an absolute workspace path")


def enabled_keys(hub: Hub, workspace: str) -> list[str]:
    return registry.enabled_keys(hub, workspace, SUFFIX, lambda key: tool(key) is not None)


# ---------------------------------------------------------------------------- the Settings commands


def _ascii_lower(text: str) -> str:
    return text.encode("utf-8").lower().decode("utf-8")


def running_app_basenames() -> set[str]:
    """Lower-cased basenames of catalog apps found in one process sweep; a listing failure
    means "nothing running"."""
    wanted = {_ascii_lower(name) for t in CATALOG for name in t.app_process_names}
    try:
        processes = seams.list_process_lines()
    except Exception:  # noqa: BLE001 — Rust: `let Ok(processes) = ... else { return found }`
        return set()
    found: set[str] = set()
    for _pid, command in processes:
        words = split_whitespace(command)
        if not words:
            continue
        base = _file_name(words[0])
        if base is None:
            continue
        while base.endswith(".exe"):
            base = base[:-4]
        base = _ascii_lower(base)
        if base in wanted:
            found.add(base)
    return found


def _file_name(path: str) -> str | None:
    """``Path::file_name`` on Unix: the last normal component, None for ``..``, ``/`` or empty."""
    parts = [p for p in path.split("/") if p and p != "."]
    if not parts or parts[-1] == "..":
        return None
    return parts[-1]


def resolved_entries(enabled: list[str]) -> list[McpServerEntry]:
    entries = []
    for key in enabled:
        spec = tool(key)
        if spec is None:
            continue
        path = resolve(spec)
        if path is not None:
            entries.append(entry_for(spec, str(path)))
    return entries


def build_status(workspace: str, enabled: list[str], written: list[str]) -> dict:
    running = running_app_basenames()
    tools = []
    for spec in CATALOG:
        resolved = resolve(spec)
        tools.append({
            "key": spec.key,
            "displayName": spec.display_name,
            "transport": spec.transport,
            "port": spec.port,
            "gatedFlag": spec.gated_flag,
            "binaryFound": resolved is not None,
            "binaryPath": None if resolved is None else str(resolved),
            "appRunning": any(_ascii_lower(n) in running for n in spec.app_process_names),
            "enabled": spec.key in enabled,
        })
    return {"workspace": workspace, "tools": tools, "writtenConfigs": written}


def status(workspace: str) -> dict:
    """``creative_tools_status``."""
    registry.require_absolute(workspace)
    enabled = with_hub(lambda hub: enabled_keys(hub, workspace))
    return build_status(workspace, enabled, [])


def set_enabled(workspace: str, key: str, enabled: bool) -> dict:
    """``creative_tools_set_enabled``: update the registry, then rewrite the client configs."""
    if tool(key) is None:
        raise JobError(f"unknown creative tool: {key}", 404)
    registry.require_absolute(workspace)

    def work(hub: Hub) -> list[str]:
        keys = set(enabled_keys(hub, workspace))
        if enabled:
            keys.add(key)
        else:
            keys.discard(key)
        registry.set_enabled_keys(hub, workspace, SUFFIX, keys)
        return sorted(keys, key=lambda k: k.encode("utf-8"))

    keys = with_hub(work)
    written = registry.store_call(lambda: apply_to_workspace(workspace, resolved_entries(keys)))
    return build_status(workspace, keys, written)


def reapply(workspace: str) -> dict:
    """``creative_tools_reapply``."""
    registry.require_absolute(workspace)
    keys = with_hub(lambda hub: enabled_keys(hub, workspace))
    written = registry.store_call(lambda: apply_to_workspace(workspace, resolved_entries(keys)))
    return build_status(workspace, keys, written)


def codex_snippet(workspace: str) -> str:
    """``creative_tools_codex_snippet``: the TOML block, or "" when nothing resolves."""
    registry.require_absolute(workspace)
    keys = with_hub(lambda hub: enabled_keys(hub, workspace))
    entries = resolved_entries(keys)
    if not entries:
        return ""
    return mcp_config.render_merged(mcp_config.CODEX, entries, "")

