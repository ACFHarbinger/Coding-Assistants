"""Merge the MCP servers into an existing Codex ``config.toml`` (``render_codex_toml`` and
``prune_codex_toml`` of ``crates/hub/src/mcp/mod.rs``, lane WIRE-SEAMS).

Rust edits the file with ``toml_edit`` so a hand-written ``model = "o3"``, comments and other
servers survive. ``src.agents.settings.toml_edit`` and ``toml_layout`` are that model in Python
(the settings writer uses them), so this is the same few steps on them:

* text that is not TOML is dropped and the document starts empty (``unwrap_or_else(DocumentMut::new)``);
  the prune step leaves such text alone;
* ``mcp_servers`` is created as an implicit table when missing;
* each entry becomes a fresh ``[mcp_servers.<key>]`` table (``command``, ``args``), in byte order
  of the keys, replacing the item of an existing key.

An empty config renders through ``codex_toml.render_fresh``, which is the same document.
"""

from __future__ import annotations

from src.agents.mcp_config import codex_toml
from src.agents.settings import toml_edit as te
from src.agents.settings import toml_layout, toml_read
from src.shared.errors import JobError


def _parse(text: str) -> te.DocumentMut | None:
    """The document, or ``None`` for text that is not TOML. Text that is TOML but that the layout
    port cannot hold is a ``JobError``, never a reason to start empty: the caller would overwrite
    the user's file."""
    try:
        toml_read.loads(text)
    except toml_read.TomlSyntaxError:
        return None
    try:
        return toml_layout.parse(text)
    except toml_layout.LayoutError as err:
        raise JobError(f"the Codex config.toml is valid TOML that this editor cannot keep byte for byte "
                       f"({err}); edit its `mcp_servers` by hand", 400) from None


def prune(existing_config: str, keys: list[str]) -> str:
    """Drop ``[mcp_servers.<key>]`` for each key, keeping the rest of the document."""
    if not keys:
        return existing_config
    doc = _parse(existing_config)
    if doc is None:
        return existing_config
    servers = te.get(doc.root, "mcp_servers")
    if isinstance(servers, te.Table):
        for key in keys:
            te.remove(servers, key)
    return doc.to_string()


def render(entries: list, existing_config: str) -> str:
    """``existing_config`` with each entry written as its own server table."""
    if not existing_config:
        return codex_toml.render_fresh(entries)
    doc = _parse(existing_config) or te.DocumentMut()
    if not te.contains_key(doc.root, "mcp_servers"):
        te.set_item(doc.root, "mcp_servers", te.Table(implicit=True))
    servers = te.get(doc.root, "mcp_servers")
    if not isinstance(servers, te.Table):
        raise JobError("the existing Codex config.toml has an `mcp_servers` that is not a table", 400)
    ordered = {entry.key: entry for entry in entries}
    for key in sorted(ordered, key=lambda name: name.encode("utf-8")):
        entry = ordered[key]
        table = te.Table()
        if getattr(entry, "url", None) is not None:
            te.set_item(table, "url", te.value(entry.url))
        else:
            te.set_item(table, "command", te.value(entry.command))
            te.set_item(table, "args", te.Array(values=[te.value(arg) for arg in entry.args]))
        te.set_item(servers, key, table)
    return doc.to_string()
