"""Message attachments (``store/attachments/mod.rs``, ``commands/messager/attachments.rs``).

Files live in ``<data dir>/attachments/<id>__<safe name>`` and are indexed in the
``attachments`` table. A message refers to one with an ``attachment://<id>`` marker.

Bytes cross the wire as standard base64 text (``data_base64``), as the Tauri commands sent
them; ``decode_base64`` is a port of the ``base64`` 0.23 ``STANDARD`` engine's checks, so a
bad upload is refused with the same text Rust gave.
"""

from __future__ import annotations

import base64
import uuid
from pathlib import Path

from src.agents.store.clock import now_rfc3339
from src.agents.store.errors import invalid, not_found
from src.agents.store.hub import Hub
from src.agents.store.journal import io_error
from src.agents.store.text import trim

MAX_ATTACHMENT_BYTES = 20 * 1024 * 1024
DEFAULT_MIME = "application/octet-stream"
_COLUMNS = "id, filename, mime, byte_size, relative_path, created_at"


def attachments_dir(hub: Hub) -> Path:
    return Path(hub.data_dir) / "attachments"


def sanitize_filename(name: str) -> str:
    """The last path segment, with anything but ASCII letters, digits, ``.-_`` and space as ``_``."""
    base = trim(name.replace("\\", "/").rsplit("/", 1)[-1])
    cleaned = "".join(c if (c.isascii() and c.isalnum()) or c in ".-_ " else "_" for c in base)
    return trim(cleaned) or "attachment"


def _record(hub: Hub, row: tuple) -> dict:
    """``AttachmentRecord`` in struct field order."""
    return {
        "id": row[0],
        "filename": row[1],
        "mime": row[2],
        "byte_size": row[3],
        "absolute_path": str(attachments_dir(hub) / row[4]),
        "created_at": row[5],
    }


def get_attachment_record(hub: Hub, attachment_id: str) -> dict | None:
    row = hub.conn.execute(f"SELECT {_COLUMNS} FROM attachments WHERE id = ?", (attachment_id,)).fetchone()
    return None if row is None else _record(hub, row)


def save_attachment(hub: Hub, filename: str, mime: str, data: bytes) -> dict:
    """Write ``data`` under the attachments folder, index it and return its record."""
    if not data:
        raise invalid("attachment data must not be empty")
    if len(data) > MAX_ATTACHMENT_BYTES:
        raise invalid(f"attachment exceeds the {MAX_ATTACHMENT_BYTES // (1024 * 1024)} MiB limit")
    mime = trim(mime) or DEFAULT_MIME
    attachment_id = str(uuid.uuid4())
    safe_name = sanitize_filename(filename)
    folder = attachments_dir(hub)
    relative_path = f"{attachment_id}__{safe_name}"
    try:
        folder.mkdir(parents=True, exist_ok=True)
        (folder / relative_path).write_bytes(data)
    except OSError as exc:
        raise io_error(exc) from exc
    hub.conn.execute(
        f"INSERT INTO attachments ({_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?)",
        (attachment_id, safe_name, mime, len(data), relative_path, now_rfc3339()),
    )
    record = get_attachment_record(hub, attachment_id)
    if record is None:
        raise not_found(attachment_id)
    return record


def read_attachment(hub: Hub, attachment_id: str) -> tuple[dict, bytes] | None:
    """The record and the file's bytes, or None for an unknown id."""
    record = get_attachment_record(hub, attachment_id)
    if record is None:
        return None
    try:
        return record, Path(record["absolute_path"]).read_bytes()
    except OSError as exc:
        raise io_error(exc) from exc


# ---------------------------------------------------------------------------- base64

_ALPHABET = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
_DECODE = {c: i for i, c in enumerate(_ALPHABET)}
_PAD = ord("=")


class Base64Error(ValueError):
    """``base64::DecodeError``; ``str()`` is its Display text."""


def _invalid_byte(index: int, byte: int) -> Base64Error:
    return Base64Error(f"Invalid symbol {byte}, offset {index}.")


def decode_base64(text: str) -> bytes:
    """``base64::engine::general_purpose::STANDARD.decode``: padding required and canonical,
    no trailing bits, no whitespace."""
    data = text.encode("utf-8")
    rem = len(data) % 4
    if rem == 1:
        last = data[-1]
        if last != _PAD and last not in _DECODE:
            raise _invalid_byte(len(data) - 1, last)
    body_end = max(0, len(data) - rem - (4 if rem == 0 else 0))
    for index in range(body_end):
        if data[index] not in _DECODE:
            raise _invalid_byte(index, data[index])

    # decode_suffix: the last 1..4 symbols.
    morsels: list[int] = []
    padding = 0
    first_padding = 0
    last_symbol = 0
    for offset, byte in enumerate(data[body_end:]):
        if byte == _PAD:
            if offset < 2:
                raise _invalid_byte(body_end + offset, byte)
            if padding == 0:
                first_padding = offset
            padding += 1
            continue
        if padding:
            raise _invalid_byte(body_end + first_padding, _PAD)
        if byte not in _DECODE:
            raise _invalid_byte(body_end + offset, byte)
        last_symbol = byte
        morsels.append(_DECODE[byte])
    if data and len(morsels) < 2:
        raise Base64Error(f"Invalid input length: {body_end + len(morsels)}")
    if (padding + len(morsels)) % 4 != 0:
        raise Base64Error("Invalid padding")
    value = 0
    for i, morsel in enumerate(morsels):
        value |= morsel << (26 - 6 * i)
    keep = len(morsels) * 6 // 8
    mask = 0xFFFFFFFF >> (keep * 8)
    if value & mask:
        symbol_value = _DECODE[last_symbol]
        raise Base64Error(
            f"Invalid last symbol {last_symbol:#4x} ('{chr(last_symbol)}') at offset "
            f"{body_end + len(morsels) - 1}, decoded as {symbol_value:#010b}."
        )
    return base64.b64decode(data, validate=True) if data else b""
