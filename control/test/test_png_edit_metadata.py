# Ported from Project-Dark-Star control/src/datasets/adjust.py (_pnginfo, _still_metadata) at 7d720ab; adapted for Rogue Play.
"""Crop and rotate keep the ComfyUI ``prompt`` and ``workflow`` PNG text chunks."""

from __future__ import annotations

import struct
import zlib

from rp_host import package

pytest = package("pytest")
from src.artlab.png_edit import decode_png, edit_png, encode_png, text_chunks
from src.dashboard.review import sets

_PROMPT = b'prompt\x00{"3": {"class_type": "KSampler"}}'
_WORKFLOW = b'workflow\x00\x00\x00\x00\x00{"nodes": []}'  # iTXt: flag, method, empty lang and key
_OTHER = b"Software\x00some editor"


def _chunk(tag: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body))


def _comfy_png(width: int = 4, height: int = 3) -> bytes:
    """A PNG with prompt (tEXt), workflow (iTXt) and an unrelated tEXt chunk, built by hand."""
    plain = encode_png(
        width, height, 3, [bytearray(range(y, y + width * 3)) for y in range(height)]
    )
    ihdr_end = 8 + 12 + 13
    extra = _chunk(b"tEXt", _PROMPT) + _chunk(b"iTXt", _WORKFLOW) + _chunk(b"tEXt", _OTHER)
    return plain[:ihdr_end] + extra + plain[ihdr_end:]


def test_text_chunks_keep_prompt_and_workflow_only():
    assert text_chunks(_comfy_png()) == [(b"tEXt", _PROMPT), (b"iTXt", _WORKFLOW)]
    assert text_chunks(b"not a png") == []


def test_crop_keeps_the_prompt_chunk():
    data, width, height = edit_png(_comfy_png(), box=(1, 1, 2, 2))
    assert (width, height) == (2, 2)
    assert (b"tEXt", _PROMPT) in text_chunks(data)
    assert decode_png(data)[:3] == (2, 2, 3)


def test_rotate_keeps_prompt_and_workflow():
    data, width, height = edit_png(_comfy_png(), degrees=90)
    assert (width, height) == (3, 4)
    assert text_chunks(data) == [(b"tEXt", _PROMPT), (b"iTXt", _WORKFLOW)]
    assert b"Software" not in data


def test_plain_png_stays_plain():
    plain = encode_png(2, 2, 3, [bytearray(6), bytearray(6)])
    data, _w, _h = edit_png(plain, degrees=180)
    assert text_chunks(data) == []


def test_encode_refuses_other_chunk_types():
    with pytest.raises(ValueError):
        encode_png(1, 1, 3, [bytearray(3)], text=[(b"IDAT", b"")])


def test_set_edit_image_keeps_the_prompt_chunk():
    set_id = sets.create_set("comfy")["id"]
    sets.add_image(set_id, _comfy_png(), "gen.png")
    sets.edit_image(set_id, "gen.png", "inbox", x=0, y=0, w=2, h=2)
    edited = sets.image_bytes(set_id, "gen.png", "inbox")
    assert (b"tEXt", _PROMPT) in text_chunks(edited)
    sets.undo_image(set_id, "gen.png", "inbox")
    assert sets.image_bytes(set_id, "gen.png", "inbox") == _comfy_png()
