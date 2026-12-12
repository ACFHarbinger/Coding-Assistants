"""Pure-Python Krita VERSION 2 tile encoding, .kra assembly, and merged extraction."""

from __future__ import annotations

import io
import re
import uuid
import zipfile
from collections.abc import Callable
from typing import Any

from runtime import error_response, ok_response

from project_constants import PIL_AVAILABLE, SUPPORTED_COMPOSITE_OPS, TILE_SIZE, Image
from discovery import get_image_dimensions, is_locked_path, resolve_path
from kra_xml import build_documentinfo_xml, build_maindoc_xml


def encode_krita_layer_tiles(img_rgba: Any) -> bytes:
    """Encode a Pillow RGBA image into Krita VERSION 2 64x64 uncompressed BGRA tiles.

    In Krita's KisTiledDataManager VERSION 2 format:
    - Each tile is TILEWIDTH x TILEHEIGHT x PIXELSIZE (64x64x4 = 16384 bytes)
    - Pixel byte order for RGBA8 is BGRA (little-endian)
    - Each tile block starts with `<x>,<y>,LZF,<byte_len>\\n` followed by a 1-byte
      compression flag (`0x00` = uncompressed raw bytes, `0x01` = LZF compressed)
      and the tile payload.
    """
    w, h = img_rgba.size
    tw = TILE_SIZE
    th = TILE_SIZE
    raw_rgba = img_rgba.tobytes("raw", "BGRA")
    stride = w * 4

    tiles: list[tuple[int, int, bytes]] = []
    for ty in range(0, h, th):
        tile_h = min(th, h - ty)
        for tx in range(0, w, tw):
            tile_w = min(tw, w - tx)
            buf = bytearray(tw * th * 4)
            row_bytes = tile_w * 4
            for row in range(tile_h):
                src_off = (ty + row) * stride + tx * 4
                dst_off = row * tw * 4
                buf[dst_off : dst_off + row_bytes] = raw_rgba[
                    src_off : src_off + row_bytes
                ]
            tiles.append((tx, ty, b"\x00" + bytes(buf)))

    header = (
        f"VERSION 2\nTILEWIDTH {tw}\nTILEHEIGHT {th}\nPIXELSIZE 4\nDATA {len(tiles)}\n"
    ).encode("ascii")
    parts = [header]
    for tx, ty, payload in tiles:
        parts.append(f"{tx},{ty},LZF,{len(payload)}\n".encode("ascii"))
        parts.append(payload)
    return b"".join(parts)


def extract_kra_merged_impl(
    kra_path: str,
    output_path: str,
    prefer_cli: bool = False,
    allow_overwrite_locked: bool = False,
    timeout_seconds: int = 120,
    *,
    cli_exporter: Callable[..., dict[str, Any]],
) -> dict[str, Any]:
    src = resolve_path(kra_path)
    dst = resolve_path(output_path)

    if not src.is_file():
        return error_response(f"Input .kra file not found: {src}")
    if not allow_overwrite_locked and is_locked_path(dst):
        return error_response(
            f"Refusing to overwrite locked file '{dst.name}' (pass allow_overwrite_locked=True to override)."
        )

    if not prefer_cli and zipfile.is_zipfile(src):
        try:
            with zipfile.ZipFile(src, "r") as zf:
                if "mergedimage.png" in zf.namelist():
                    data = zf.read("mergedimage.png")
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    dst.write_bytes(data)
                    dims = get_image_dimensions(dst)
                    return ok_response(
                        method="zip_mergedimage",
                        kra_path=str(src),
                        output_path=str(dst),
                        file_size_bytes=dst.stat().st_size,
                        width=dims[0] if dims else None,
                        height=dims[1] if dims else None,
                    )
        except (zipfile.BadZipFile, OSError) as exc:
            return error_response(f"Failed reading .kra archive: {exc}")

    res = cli_exporter(
        input_path=str(src),
        output_path=str(dst),
        timeout_seconds=timeout_seconds,
        allow_overwrite_locked=allow_overwrite_locked,
    )
    if res.get("ok"):
        res["method"] = "krita_cli"
        res["kra_path"] = str(src)
    return res


def create_kra_from_layers_impl(
    output_path: str,
    layers: list[dict[str, Any]],
    width: int | None = None,
    height: int | None = None,
    name: str = "Document",
    dpi: int = 72,
    title: str = "",
    author: str = "",
    include_merged: bool = True,
    allow_overwrite_locked: bool = False,
) -> dict[str, Any]:
    if not PIL_AVAILABLE:
        return error_response("Pillow is required for create_kra_from_layers.")
    if not layers:
        return error_response("At least one layer specification is required.")

    dst = resolve_path(output_path)
    if dst.suffix.lower() != ".kra":
        return error_response(f"Output path must end with .kra: {dst}")
    if not allow_overwrite_locked and is_locked_path(dst):
        return error_response(
            f"Refusing to overwrite locked file '{dst.name}' (pass allow_overwrite_locked=True to override)."
        )

    loaded: list[tuple[dict[str, Any], Any]] = []
    inferred_w = width
    inferred_h = height

    for idx, spec in enumerate(layers):
        if not isinstance(spec, dict):
            return error_response(f"Layer at index {idx} must be a dict.")

        img_path_raw = spec.get("path")
        img: Any = None
        default_name = f"Layer {idx + 1}"
        if img_path_raw:
            img_path = resolve_path(str(img_path_raw))
            if not img_path.is_file():
                return error_response(f"Layer {idx} image not found: {img_path}")
            default_name = img_path.stem
            try:
                with Image.open(img_path) as opened:
                    img = opened.convert("RGBA")
            except Exception as exc:
                return error_response(
                    f"Failed to open layer {idx} image '{img_path}': {exc}"
                )
            if inferred_w is None:
                inferred_w = img.width
            if inferred_h is None:
                inferred_h = img.height

        opacity = int(spec.get("opacity", 255))
        if not (0 <= opacity <= 255):
            return error_response(f"Layer {idx} opacity must be 0..255, got {opacity}")

        compositeop = str(spec.get("compositeop", "normal")).strip() or "normal"
        if compositeop not in SUPPORTED_COMPOSITE_OPS:
            return error_response(
                f"Layer {idx} unsupported compositeop '{compositeop}'."
            )

        rec = {
            "name": str(spec.get("name") or default_name),
            "filename": f"layer{idx + 2}",
            "visible": bool(spec.get("visible", True)),
            "opacity": opacity,
            "compositeop": compositeop,
            "locked": bool(spec.get("locked", False)),
            "x": int(spec.get("x", 0)),
            "y": int(spec.get("y", 0)),
            "uuid": "{" + str(uuid.uuid4()) + "}",
            "source_path": str(resolve_path(str(img_path_raw)))
            if img_path_raw
            else None,
        }
        loaded.append((rec, img))

    if not inferred_w or not inferred_h or inferred_w <= 0 or inferred_h <= 0:
        return error_response(
            "Canvas width and height must be positive (specify width/height or provide at least one image layer)."
        )

    doc_name = re.sub(r"[^A-Za-z0-9_.-]+", "_", name.strip() or "Document")
    records_top_first = [rec for rec, _ in reversed(loaded)]
    maindoc_xml = build_maindoc_xml(
        doc_name=doc_name,
        width=inferred_w,
        height=inferred_h,
        dpi=dpi,
        layer_records_top_first=records_top_first,
    )
    docinfo_xml = build_documentinfo_xml(title=title or doc_name, author=author)

    merged_canvas = Image.new("RGBA", (inferred_w, inferred_h), (0, 0, 0, 0))

    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        with zipfile.ZipFile(dst, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            # mimetype MUST be first and stored uncompressed per Krita/Calligra spec
            zf.writestr(
                "mimetype", "application/x-krita", compress_type=zipfile.ZIP_STORED
            )
            zf.writestr("maindoc.xml", maindoc_xml.encode("utf-8"))
            zf.writestr("documentinfo.xml", docinfo_xml.encode("utf-8"))

            for rec, img in loaded:
                layer_img = (
                    img
                    if img is not None
                    else Image.new("RGBA", (inferred_w, inferred_h), (0, 0, 0, 0))
                )
                tile_bytes = encode_krita_layer_tiles(layer_img)
                zf.writestr(f"{doc_name}/layers/{rec['filename']}", tile_bytes)
                zf.writestr(
                    f"{doc_name}/layers/{rec['filename']}.defaultpixel",
                    b"\x00\x00\x00\x00",
                )

                if include_merged and rec["visible"] and rec["opacity"] > 0:
                    overlay = Image.new("RGBA", (inferred_w, inferred_h), (0, 0, 0, 0))
                    src_for_comp = layer_img
                    if rec["opacity"] < 255:
                        r, g, b, a = src_for_comp.split()
                        scale = rec["opacity"] / 255.0
                        a = a.point(lambda v: int(round(v * scale)))
                        src_for_comp = Image.merge("RGBA", (r, g, b, a))
                    overlay.paste(src_for_comp, (rec["x"], rec["y"]))
                    merged_canvas = Image.alpha_composite(merged_canvas, overlay)

            if include_merged:
                merged_buf = io.BytesIO()
                merged_canvas.save(merged_buf, format="PNG")
                zf.writestr("mergedimage.png", merged_buf.getvalue())

                preview = merged_canvas.copy()
                preview.thumbnail((256, 256))
                prev_buf = io.BytesIO()
                preview.save(prev_buf, format="PNG")
                zf.writestr("preview.png", prev_buf.getvalue())
    except OSError as exc:
        return error_response(f"Failed to write .kra archive: {exc}")

    return ok_response(
        output_path=str(dst),
        name=doc_name,
        width=inferred_w,
        height=inferred_h,
        dpi=dpi,
        layer_count=len(loaded),
        layers=[
            {
                "name": rec["name"],
                "filename": rec["filename"],
                "visible": rec["visible"],
                "opacity": rec["opacity"],
                "compositeop": rec["compositeop"],
                "locked": rec["locked"],
                "x": rec["x"],
                "y": rec["y"],
            }
            for rec, _ in loaded
        ],
        include_merged=include_merged,
        file_size_bytes=dst.stat().st_size,
    )
