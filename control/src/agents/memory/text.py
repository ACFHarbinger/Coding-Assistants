"""Small rules the memory code shares with Rust: embedded text, tags, f32 arithmetic."""

from __future__ import annotations

import json
import math
import struct
import unicodedata

# char::is_alphanumeric: Unicode Alphabetic or Numeric. unicodedata has no Other_Alphabetic,
# so combining marks that Rust counts as letters (Indic vowel signs) split words here.
_ALPHANUMERIC = frozenset({"Lu", "Ll", "Lt", "Lm", "Lo", "Nl", "Nd", "No"})


def is_alphanumeric(c: str) -> bool:
    """``char::is_alphanumeric`` (see ``_ALPHANUMERIC`` for the one gap)."""
    return unicodedata.category(c) in _ALPHANUMERIC


def split_words(text: str) -> list[str]:
    """``text.split(|c: char| !c.is_alphanumeric())``, empty pieces included."""
    words: list[str] = []
    current: list[str] = []
    for c in text:
        if is_alphanumeric(c):
            current.append(c)
        else:
            words.append("".join(current))
            current = []
    words.append("".join(current))
    return words


def utf8_len(text: str) -> int:
    """``str::len``: bytes, not characters."""
    return len(text.encode("utf-8"))


def memory_text(title: str | None, body: str, tags: list[str]) -> str:
    """The text ``upsert_memory_vector`` embeds: ``title + ' ' + body + ' ' + tags``.

    The title and the tags are left out when absent; the body is not trimmed.
    """
    text = ""
    if title is not None:
        text += title + " "
    text += body
    if tags:
        text += " " + " ".join(tags)
    return text


def tags_from_json(tags_json: str) -> list[str]:
    """``serde_json::from_str::<Vec<String>>(..).unwrap_or_default()``."""
    try:
        value = json.loads(tags_json)
    except (TypeError, ValueError):
        return []
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        return value
    return []


def f32(value: float) -> float:
    """``value as f32``, widened back to a Python float (round to nearest even)."""
    return struct.unpack("<f", struct.pack("<f", value))[0]


def f32_shortest(value: float) -> float:
    """The shortest decimal that reads back as the same f32 (serde_json's ``f32`` output).

    Tauri sent ``score: f32`` this way, so ``0.6651396751403809`` goes out as ``0.6651397``.
    """
    if not math.isfinite(value) or value == 0.0:
        return value
    single = f32(value)
    for digits in range(1, 10):
        text = f"{single:.{digits}g}"
        if f32(float(text)) == single:
            return float(text)
    return single
