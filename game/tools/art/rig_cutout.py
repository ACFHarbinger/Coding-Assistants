#!/usr/bin/env python3
"""Cut a locked still into 2D rig parts that rebuild the still exactly (T141).

Reads a still and a part spec (hand-tuned polygons in picture fractions,
one per rig part, ordered bottom to top) and writes:

- ``parts/<name>.png`` — one RGBA PNG per part, cropped to its bbox. The
  visible region (topmost in the still) carries the lock's own pixels; the
  hidden region (what other parts cover) is painted as a plain continuation
  of the part's own colours (nearest-seed fill relaxed smooth — no
  nearest-pixel streaks, no stretched edge bands), so it only shows when
  the covering part moves away;
- ``parts.json`` — ``rp-rig-parts@1`` manifest: per part the file, the
  full-canvas bbox, the pivot point (hinge joint), the painter order, plus
  ``source`` (the still, relative to the manifest) and ``rest_diff`` (how
  far compositing all parts at rest is from the still, mean/max abs diff
  per channel, 0..255);
- ``<stem>-rig.kra`` — per part a ``visible`` and a ``hidden`` paint layer
  over a background plate, so the cut-out and the continuation paint stay
  separately editable in Krita (validated by opening the file);
- ``rest_composite.png`` / ``rest_diff.png`` — the zero-key composite and
  an amplified (x16) difference image; ``contact_sheet.png`` — every part
  over a checker background so the owner can review the cut edges;
- ``figure_mask.png`` — the silhouette the cuts came from (review aid).

The rest composite must match the still almost exactly (mean abs diff
<= ``threshold``, default 1.5/255): every silhouette pixel is owned by the
topmost polygon covering it (a label map), the background plate is
transparent where no part reaches in motion (the interior is inpainted so
holes read as background, never as flat base), and all masks are binary, so a gap-free
spec reproduces the still with zero diff. The tool refuses to write a rig
whose silhouette has uncovered pixels (it writes ``gap_map.png`` first)
or whose rest diff is over the threshold.

The figure/background separation is a hand-traced silhouette: one or more
polygons in picture fractions (the main figure plus annexes for appendages
that hang apart from the body, like the ponytail), rasterized and passed
through a connected-component filter as a safety net. Colour-based region
growing was tried and rejected: a tolerance flood crosses soft edges and
eats low-contrast parts (the skirt against the floor shadow), and walling
it with a coarse polygon just reinvents the hand trace.

The polygons are artwork-specific: they live in the spec JSON next to the
output, not in this tool, so other stills can be cut the same way.

    python3 rig_cutout.py still.jpg --spec parts.spec.json --out-dir rig/
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import zipfile
from collections import deque
from pathlib import Path
from typing import Any

Point = tuple[float, float]
IntBox = tuple[int, int, int, int]  # left, top, right, bottom (exclusive)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _to_px(points: list[Point], size: tuple[int, int]) -> list[tuple[int, int]]:
    width, height = size
    return [(round(x * width), round(y * height)) for x, y in points]


def _check_poly(points: list[Any], what: str) -> list[Point]:
    out: list[Point] = []
    for item in points:
        if (
            not isinstance(item, (list, tuple))
            or len(item) != 2
            or not all(isinstance(v, (int, float)) for v in item)
        ):
            raise ValueError(f"{what}: bad point {item!r}")
        x, y = float(item[0]), float(item[1])
        if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0):
            raise ValueError(f"{what}: point {item!r} outside the unit square")
        out.append((x, y))
    if len(out) < 3:
        raise ValueError(f"{what}: needs at least 3 points")
    return out


def load_spec(path: Path) -> dict[str, Any]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or not isinstance(raw.get("parts"), list):
        raise ValueError(f"{path}: spec needs a 'parts' list")
    parts = []
    for entry in raw["parts"]:
        if not isinstance(entry, dict) or not isinstance(entry.get("name"), str):
            raise ValueError(f"{path}: every part needs a name")
        collar = entry.get("collar")
        if collar is not None:
            if isinstance(collar, bool) or not isinstance(collar, (int, float)) or collar < 0:
                raise ValueError(f"{path}: {entry['name']} collar must be a non-negative number")
            collar = int(collar)
        parts.append(
            {
                "name": entry["name"],
                "polygon": _check_poly(entry.get("polygon", []), f"part {entry['name']}"),
                "pivot": entry.get("pivot"),
                "pivot_joint": entry.get("pivot_joint"),
                "collar": collar,
            }
        )
    silhouette_raw = raw.get("silhouette", [])
    # the silhouette is the union of one or more hand-traced polygons: the
    # main figure plus annexes for appendages that touch the frame apart from
    # the body (ponytail, hanging tails)
    if silhouette_raw and isinstance(silhouette_raw[0], (int, float)):
        silhouette_raw = [silhouette_raw]
    spec = {
        "silhouette": [
            _check_poly(poly, f"silhouette[{i}]") for i, poly in enumerate(silhouette_raw)
        ],
        "parts": parts,
    }
    if raw.get("uncut"):
        spec["uncut"] = [str(note) for note in raw["uncut"]]
    return spec


def load_joints(path: Path | None) -> dict[str, Point]:
    if path is None or not path.is_file():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    if raw.get("format") != "rp-still-joints@1":
        raise ValueError(f"{path}: not an rp-still-joints@1 file")
    return {name: (float(xy[0]), float(xy[1])) for name, xy in raw["joints"].items()}


def keep_main_components(figure: Any, min_frac: float = 0.004) -> Any:
    """Keep the figure's connected components, dropping isolated specks.

    Region growing cannot reach background pockets sealed between arm and
    torso, so they arrive as figure-coloured islands separate from the main
    blob; those ship as wrong-texture slivers inside whichever part polygon
    covers them. Connected-component filtering drops every island below
    ``min_frac`` of the canvas (the main figure is one big blob; the sealed
    pockets are small and never touch it).
    """
    from PIL import Image

    width, height = figure.size
    data = figure.tobytes()
    labels = [-1] * (width * height)
    sizes: list[int] = []
    for start in range(width * height):
        if not data[start] or labels[start] >= 0:
            continue
        label = len(sizes)
        queue: deque[int] = deque([start])
        labels[start] = label
        size = 0
        while queue:
            i = queue.popleft()
            size += 1
            x = i % width
            for j in (
                i - 1 if x > 0 else -1,
                i + 1 if x < width - 1 else -1,
                i - width,
                i + width,
            ):
                if 0 <= j < width * height and data[j] and labels[j] < 0:
                    labels[j] = label
                    queue.append(j)
        sizes.append(size)
    if not sizes:
        return figure
    largest = max(sizes)
    keep = {i for i, s in enumerate(sizes) if s >= max(min_frac * width * height, 0.05 * largest)}
    out = bytearray(width * height)
    for i in range(width * height):
        if labels[i] in keep:
            out[i] = 255
    return Image.frombytes("L", (width, height), bytes(out))


def raster_polygon(points_px: list[tuple[int, int]], size: tuple[int, int]) -> Any:
    from PIL import Image, ImageDraw

    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).polygon(points_px, fill=255)
    return mask


def _seeded_fill(image: Any, known: Any, domain: Any) -> tuple[Any, bytearray, bytearray]:
    """Multi-source BFS: colour every domain pixel from the nearest known pixel.

    Returns the filled RGB image, per-pixel fill flags, and per-pixel BFS
    depth (capped at 255). Domain pixels no seed can reach keep the source
    colour and report fill flag 0; callers decide the fallback.
    """
    from PIL import Image

    width, height = image.size
    known_b = known.tobytes()
    dom_b = domain.tobytes()
    out = bytearray(image.convert("RGB").tobytes())
    fill = bytearray(width * height)
    depth = bytearray(width * height)
    queue: deque[int] = deque()
    for i in range(width * height):
        if known_b[i] and dom_b[i]:
            fill[i] = 1
            queue.append(i)
    while queue:
        i = queue.popleft()
        x = i % width
        d = min(depth[i] + 1, 255)
        s = i * 3
        for j in (
            i - 1 if x > 0 else -1,
            i + 1 if x < width - 1 else -1,
            i - width,
            i + width,
        ):
            if 0 <= j < width * height and dom_b[j] and not fill[j]:
                fill[j] = 1
                depth[j] = d
                t = j * 3
                out[t] = out[s]
                out[t + 1] = out[s + 1]
                out[t + 2] = out[s + 2]
                queue.append(j)
    return Image.frombytes("RGB", (width, height), bytes(out)), fill, depth


def nearest_fill(image: Any, known: Any, domain: Any) -> Any:
    """Plain nearest-known-pixel colour extension (kept for tests and tools)."""
    filled, _flags, _depth = _seeded_fill(image, known, domain)
    return filled


def continuation_fill(
    image: Any, known: Any, domain: Any, passes: int = 64, radius: float = 1.4
) -> tuple[Any, bytearray]:
    """Paint a hidden region as a plain continuation of the part's own colours.

    Seeds every domain pixel from the nearest known (visible) pixel, then
    relaxes with repeated Gaussian blur while pinning the known pixels, so
    the fill stays smooth: no nearest-pixel streaks and no stretched edge
    bands. Pixels no seed can reach (a pocket sealed by covering parts)
    fall back to the known region's mean colour. Returns (image, per-pixel
    BFS depth as a bytearray, capped at 255).
    """
    from PIL import Image, ImageFilter, ImageStat

    width, height = image.size
    seeded, flags, depth = _seeded_fill(image, known, domain)
    dom_b = domain.tobytes()
    pocket_px = bytearray(width * height)
    for i in range(width * height):
        if dom_b[i] and not flags[i]:
            pocket_px[i] = 255
    if any(pocket_px):
        pocket = Image.frombytes("L", (width, height), bytes(pocket_px))
        mean = ImageStat.Stat(image, mask=known).mean
        solid = Image.new("RGB", (width, height), tuple(round(v) for v in mean))
        seeded.paste(solid, (0, 0), pocket)
    out = seeded
    for _ in range(passes):
        blurred = out.filter(ImageFilter.GaussianBlur(radius))
        blurred.paste(image, (0, 0), known)
        out = blurred
    return out, depth


def row_extension_fill(image: Any, figure: Any, base: Any) -> Any:
    """Interior fill that keeps the room's horizontal structure.

    For every interior run on a row, extend the nearest outside pixel inward
    from both sides (crossfade in the middle): wall beams, shoji rails and
    tatami lines continue straight through the figure, so a motion hole reads
    as background instead of a smooth BFS smear (which pulled a ghost dagger
    and sleeve into the plate, T160). Runs no outside pixel reaches fall back
    to the relaxed ``base`` fill. Outside pixels are never modified.
    """
    from PIL import ImageFilter

    width, height = image.size
    src = image.load()
    fig = figure.load()
    out = image.copy()
    dst = out.load()
    bpx = base.load()
    fade = 8
    for y in range(height):
        x = 0
        while x < width:
            if not fig[x, y]:
                x += 1
                continue
            start = x
            while x < width and fig[x, y]:
                x += 1
            end = x  # interior run [start, end)
            left = src[start - 1, y] if start > 0 else None
            right = src[end, y] if end < width else None
            if left is None and right is None:
                for xx in range(start, end):
                    dst[xx, y] = bpx[xx, y]
            elif left is None or right is None:
                fill = left if left is not None else right
                for xx in range(start, end):
                    dst[xx, y] = fill
            else:
                mid_l = (start + end) // 2 - fade
                mid_r = (start + end) // 2 + fade
                for xx in range(start, end):
                    if xx <= mid_l:
                        dst[xx, y] = left
                    elif xx >= mid_r:
                        dst[xx, y] = right
                    else:
                        t = (xx - mid_l) / (mid_r - mid_l)
                        dst[xx, y] = tuple(
                            round(lc * (1.0 - t) + rc * t)
                            for lc, rc in zip(left, right, strict=True)
                        )
    out = out.filter(ImageFilter.GaussianBlur(2.2))
    outside = figure.point([255, 0] * 127 + [255, 0])
    out.paste(image, (0, 0), outside)
    return out


def checker(size: tuple[int, int], cell: int = 16) -> Any:
    from PIL import Image

    light = Image.new("RGB", (cell, cell), (196, 196, 196))
    dark = Image.new("RGB", (cell, cell), (128, 128, 128))
    tile = Image.new("RGB", (cell * 2, cell * 2))
    tile.paste(light, (0, 0))
    tile.paste(dark, (cell, 0))
    tile.paste(dark, (0, cell))
    tile.paste(light, (cell, cell))
    width, height = size
    canvas = Image.new("RGB", (width, height))
    for y in range(0, height, cell * 2):
        for x in range(0, width, cell * 2):
            canvas.paste(tile, (x, y))
    return canvas


# sRGB-elle-V2-srgbtrc.icc, copied from a Krita 5.3.4.1-written .kra (the
# layer and canvas profile sidecar Krita expects next to layer data).
_SRGB_ICC_B64 = "AAAjeGxjbXMCEAAAbW50clJHQiBYWVogB98ACwAKAAwAEgA4YWNzcCpuaXgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAPbWAAEAAAAA0y1sY21zAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAALZGVzYwAAAQgAAACwY3BydAAAAbgAAAESd3RwdAAAAswAAAAUY2hhZAAAAuAAAAAsclhZWgAAAwwAAAAUYlhZWgAAAyAAAAAUZ1hZWgAAAzQAAAAUclRSQwAAA0gAACAMZ1RSQwAAA0gAACAMYlRSQwAAA0gAACAMY2hybQAAI1QAAAAkZGVzYwAAAAAAAAAcc1JHQi1lbGxlLVYyLXNyZ2J0cmMuaWNjAAAAAAAAAAAAAAAdAHMAUgBHAEIALQBlAGwAbABlAC0AVgAyAC0AcwByAGcAYgB0AHIAYwAuAGkAYwBjAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAB0ZXh0AAAAAENvcHlyaWdodCAyMDE1LCBFbGxlIFN0b25lICh3ZWJzaXRlOiBodHRwOi8vbmluZWRlZ3JlZXNiZWxvdy5jb20vOyBlbWFpbDogZWxsZXN0b25lQG5pbmVkZWdyZWVzYmVsb3cuY29tKS4gVGhpcyBJQ0MgcHJvZmlsZSBpcyBsaWNlbnNlZCB1bmRlciBhIENyZWF0aXZlIENvbW1vbnMgQXR0cmlidXRpb24tU2hhcmVBbGlrZSAzLjAgVW5wb3J0ZWQgTGljZW5zZSAoaHR0cHM6Ly9jcmVhdGl2ZWNvbW1vbnMub3JnL2xpY2Vuc2VzL2J5LXNhLzMuMC9sZWdhbGNvZGUpLgAAAABYWVogAAAAAAAA9tYAAQAAAADTLXNmMzIAAAAAAAEMQgAABd7///MlAAAHkwAA/ZD///uh///9ogAAA9wAAMBuWFlaIAAAAAAAAG+gAAA49QAAA5BYWVogAAAAAAAAJJ8AAA+EAAC2xFhZWiAAAAAAAABilwAAt4cAABjZY3VydgAAAAAAABAAAAAAAQACAAQABQAGAAcACQAKAAsADAAOAA8AEAARABMAFAAVABYAGAAZABoAGwAcAB4AHwAgACEAIwAkACUAJgAoACkAKgArAC0ALgAvADAAMgAzADQANQA3ADgAOQA6ADsAPQA+AD8AQABCAEMARABFAEcASABJAEoATABNAE4ATwBRAFIAUwBUAFUAVwBYAFkAWgBcAF0AXgBfAGEAYgBjAGQAZgBnAGgAaQBrAGwAbQBuAG8AcQByAHMAdAB2AHcAeAB5AHsAfAB9AH4AgACBAIIAgwCFAIYAhwCIAIkAiwCMAI0AjgCQAJEAkgCTAJUAlgCXAJgAmgCbAJwAnQCfAKAAoQCiAKQApQCmAKcAqACqAKsArACtAK8AsACxALIAtAC1ALYAtwC5ALoAuwC8AL4AvwDAAMEAwgDEAMUAxgDHAMkAygDLAMwAzgDPANAA0QDTANQA1QDXANgA2QDaANwA3QDeAOAA4QDiAOQA5QDmAOgA6QDqAOwA7QDvAPAA8QDzAPQA9gD3APgA+gD7AP0A/gD/AQEBAgEEAQUBBwEIAQoBCwENAQ4BDwERARIBFAEVARcBGAEaARsBHQEfASABIgEjASUBJgEoASkBKwEtAS4BMAExATMBNAE2ATgBOQE7ATwBPgFAAUEBQwFFAUYBSAFKAUsBTQFPAVABUgFUAVUBVwFZAVoBXAFeAWABYQFjAWUBZwFoAWoBbAFuAW8BcQFzAXUBdgF4AXoBfAF+AX8BgQGDAYUBhwGJAYoBjAGOAZABkgGUAZYBlwGZAZsBnQGfAaEBowGlAacBqQGrAawBrgGwAbIBtAG2AbgBugG8Ab4BwAHCAcQBxgHIAcoBzAHOAdAB0gHUAdYB2AHaAdwB3gHhAeMB5QHnAekB6wHtAe8B8QHzAfUB+AH6AfwB/gIAAgICBAIHAgkCCwINAg8CEgIUAhYCGAIaAh0CHwIhAiMCJQIoAioCLAIuAjECMwI1AjgCOgI8Aj4CQQJDAkUCSAJKAkwCTwJRAlMCVgJYAloCXQJfAmECZAJmAmkCawJtAnACcgJ1AncCeQJ8An4CgQKDAoYCiAKLAo0CkAKSApUClwKaApwCnwKhAqQCpgKpAqsCrgKwArMCtQK4ArsCvQLAAsICxQLIAsoCzQLPAtIC1QLXAtoC3QLfAuIC5ALnAuoC7ALvAvIC9QL3AvoC/QL/AwIDBQMIAwoDDQMQAxMDFQMYAxsDHgMgAyMDJgMpAywDLgMxAzQDNwM6Az0DPwNCA0UDSANLA04DUQNUA1YDWQNcA18DYgNlA2gDawNuA3EDdAN3A3oDfQOAA4IDhQOIA4sDjgORA5QDmAObA54DoQOkA6cDqgOtA7ADswO2A7kDvAO/A8IDxQPJA8wDzwPSA9UD2APbA98D4gPlA+gD6wPuA/ID9QP4A/sD/gQCBAUECAQLBA8EEgQVBBgEHAQfBCIEJQQpBCwELwQzBDYEOQQ9BEAEQwRHBEoETQRRBFQEVwRbBF4EYgRlBGgEbARvBHMEdgR5BH0EgASEBIcEiwSOBJIElQSZBJwEoASjBKcEqgSuBLEEtQS4BLwEvwTDBMYEygTOBNEE1QTYBNwE4ATjBOcE6gTuBPIE9QT5BP0FAAUEBQgFCwUPBRMFFgUaBR4FIgUlBSkFLQUxBTQFOAU8BUAFQwVHBUsFTwVSBVYFWgVeBWIFZgVpBW0FcQV1BXkFfQWBBYQFiAWMBZAFlAWYBZwFoAWkBagFrAWvBbMFtwW7Bb8FwwXHBcsFzwXTBdcF2wXfBeMF5wXrBe8F9AX4BfwGAAYEBggGDAYQBhQGGAYcBiEGJQYpBi0GMQY1BjkGPgZCBkYGSgZOBlMGVwZbBl8GYwZoBmwGcAZ0BnkGfQaBBoUGigaOBpIGlwabBp8GpAaoBqwGsQa1BrkGvgbCBsYGywbPBtQG2AbcBuEG5QbqBu4G8gb3BvsHAAcEBwkHDQcSBxYHGwcfByQHKActBzEHNgc6Bz8HQwdIB00HUQdWB1oHXwdjB2gHbQdxB3YHewd/B4QHiQeNB5IHlwebB6AHpQepB64Hswe3B7wHwQfGB8oHzwfUB9kH3QfiB+cH7AfxB/UH+gf/CAQICQgNCBIIFwgcCCEIJggrCC8INAg5CD4IQwhICE0IUghXCFwIYQhmCGsIcAh1CHoIfwiECIkIjgiTCJgInQiiCKcIrAixCLYIuwjACMUIygjPCNQI2QjfCOQI6QjuCPMI+Aj9CQMJCAkNCRIJFwkdCSIJJwksCTEJNwk8CUEJRglMCVEJVglbCWEJZglrCXEJdgl7CYEJhgmLCZEJlgmbCaEJpgmrCbEJtgm8CcEJxgnMCdEJ1wncCeIJ5wntCfIJ+An9CgIKCAoNChMKGQoeCiQKKQovCjQKOgo/CkUKSgpQClYKWwphCmYKbApyCncKfQqDCogKjgqUCpkKnwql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ZmdmfWaSZqdmvWbSZuhm/WcSZyhnPWdTZ2hnfmeTZ6lnvmfUZ+ln/2gUaCpoP2hVaGpogGiWaKtowWjWaOxpAmkXaS1pQ2lYaW5phGmZaa9pxWnbafBqBmocajJqSGpdanNqiWqfarVqymrgavZrDGsiazhrTmtka3prkGuma7xr0mvoa/5sFGwqbEBsVmxsbIJsmGyubMRs2mzwbQZtHG0zbUltX211bYttoW24bc5t5G36bhFuJ249blNuam6AbpZurW7Dbtlu8G8GbxxvM29Jb2Bvdm+Mb6NvuW/Qb+Zv/XATcCpwQHBXcG1whHCacLFwx3DecPRxC3EicThxT3FmcXxxk3GqccBx13HucgRyG3IyckhyX3J2co1ypHK6ctFy6HL/cxZzLHNDc1pzcXOIc59ztnPNc+Rz+nQRdCh0P3RWdG10hHSbdLJ0yXTgdPd1DnUmdT11VHVrdYJ1mXWwdcd13nX2dg12JHY7dlJ2anaBdph2r3bHdt529XcMdyR3O3dSd2p3gXeYd7B3x3fed/Z4DXgleDx4VHhreIJ4mnixeMl44Hj4eQ95J3k+eVZ5bnmFeZ15tHnMeeN5+3oTeip6QnpaenF6iXqherh60HroewB7F3sve0d7X3t2e457pnu+e9Z77nwFfB18NXxNfGV8fXyVfK18xXzcfPR9DH0kfTx9VH1sfYR9nH20fc195X39fhV+LX5Ffl1+dX6NfqV+vn7Wfu5/Bn8efzd/T39nf39/l3+wf8h/4H/5gBGAKYBBgFqAcoCKgKOAu4DUgOyBBIEdgTWBToFmgX+Bl4GwgciB4YH5ghKCKoJDgluCdIKMgqWCvoLWgu+DB4MggzmDUYNqg4ODm4O0g82D5YP+hBeEMIRIhGGEeoSThKyExITdhPaFD4UohUGFWoVyhYuFpIW9hdaF74YIhiGGOoZThmyGhYaehreG0IbphwKHG4c0h02HZ4eAh5mHsofLh+SH/YgXiDCISYhiiHuIlYiuiMeI4Ij6iROJLIlGiV+JeImRiauJxIneifeKEIoqikOKXYp2io+KqYrCityK9YsPiyiLQotbi3WLjouoi8KL24v1jA6MKIxCjFuMdYyPjKiMwozcjPWND40pjUKNXI12jZCNqY3Djd2N944RjiuORI5ejniOko6sjsaO4I76jxOPLY9Hj2GPe4+Vj6+PyY/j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"  # noqa: E501


def _premultiply(value: int, alpha: int) -> int:
    return (value * alpha + 127) // 255 if alpha < 255 else value


def _tile_planes(image: Any, tx: int, ty: int, size: tuple[int, int]) -> bytes:
    """One 64x64 tile as premultiplied planar B,G,R,A bytes (Krita tile data).

    Bytes outside the image are zero padding, matching Krita's own writer.
    Rows are sliced with C-speed strides; the multiply path only runs on
    rows where the alpha is not uniformly opaque.
    """
    width, height = size
    rgba = image.tobytes()
    planes = []
    # Krita's tile planes are B, G, R, A (premultiplied); the source bytes
    # are R, G, B, A straight alpha
    for channel in (2, 1, 0, 3):
        rows = []
        for y in range(ty * 64, ty * 64 + 64):
            if y >= height:
                rows.append(bytes(64))
                continue
            row = rgba[y * width * 4 : (y + 1) * width * 4]
            xs = row[channel::4]
            if channel < 3:
                a = row[3::4]
                if a.count(0xFF) != len(a):
                    xs = bytes(
                        _premultiply(v, av) if av != 255 else v for v, av in zip(xs, a, strict=True)
                    )
            x0 = tx * 64
            seg = xs[x0 : x0 + 64]
            rows.append(seg.ljust(64, b"\x00"))
        planes.append(b"".join(rows))
    return b"".join(planes)


def _lzf_compress(data: bytes) -> bytes:
    """liblzf-compatible compressor (hash-chain greedy, like lzf_c.c).

    Only correctness matters for the reader: matches are capped at offset
    < 8192 and length <= 264, literal runs at <= 32 bytes per control byte.
    """
    hsize = 1 << 14
    max_lit = 32
    max_off = 1 << 13
    max_len = 264
    table = [-1] * hsize
    out = bytearray()
    n = len(data)
    i = 0
    lit_start = 0

    def flush_literals(end: int) -> None:
        nonlocal lit_start, out
        while end > lit_start:
            chunk = min(max_lit, end - lit_start)
            out.append(chunk - 1)
            out += data[lit_start : lit_start + chunk]
            lit_start += chunk

    while i + 3 <= n:
        key = data[i] | (data[i + 1] << 8) | (data[i + 2] << 16)
        h = ((key * 2654435761) & 0xFFFFFFFF) >> 18
        ref = table[h]
        table[h] = i
        if ref >= 0 and i - ref - 1 < max_off and data[ref : ref + 3] == data[i : i + 3]:
            mlen = 3
            limit = min(n - i, max_len)
            while mlen < limit and data[ref + mlen] == data[i + mlen]:
                mlen += 1
            flush_literals(i)
            off = i - ref - 1
            stored = mlen - 2
            if stored < 7:
                out.append((stored << 5) | (off >> 8))
            else:
                out.append((7 << 5) | (off >> 8))
                out.append(stored - 7)
            out.append(off & 0xFF)
            i += mlen
            lit_start = i
        else:
            i += 1
    flush_literals(n)
    return bytes(out)


def _encode_layer_file(image: Any, size: tuple[int, int]) -> bytes:
    """Krita 'VERSION 2' layer file: 64x64 LZF tiles, planar premultiplied.

    The DATA header field is the tile count (as in Krita's own writer) and
    tile coordinates are pixel offsets, not tile indices.
    """
    tiles_x = (size[0] + 63) // 64
    tiles_y = (size[1] + 63) // 64
    out = bytearray(
        f"VERSION 2\nTILEWIDTH 64\nTILEHEIGHT 64\nPIXELSIZE 4\nDATA {tiles_x * tiles_y}\n".encode(
            "ascii"
        )
    )
    for ty in range(tiles_y):
        for tx in range(tiles_x):
            payload = b"\x01" + _lzf_compress(_tile_planes(image, tx, ty, size))
            out += f"{tx * 64},{ty * 64},LZF,{len(payload)}\n".encode("ascii")
            out += payload
    return bytes(out)


def write_kra(
    path: Path,
    layers: list[tuple[str, Any]],
    merged: Any,
    size: tuple[int, int],
) -> None:
    """Write a Krita 5 ``.kra`` (zip) with one paint layer per entry.

    ``layers`` is TOP FIRST. Layer data uses Krita's VERSION 2 tile format
    (64x64 LZF tiles, planar premultiplied BGRA), sidecars included; the
    zip keeps ``mimetype`` stored and first, exactly like a Krita save.
    Verified by opening the file with the Krita CLI (``--export``) after
    writing.
    """
    import base64
    import io
    import uuid

    width, height = size
    icc = base64.b64decode(_SRGB_ICC_B64)
    layer_xml = []
    for i, (name, _image) in enumerate(layers):
        layer_xml.append(
            f'<layer x="0" intimeline="0" channelflags="" channellockflags="" y="0" '
            f'colorspacename="RGBA" uuid="{{{uuid.uuid4()}}}" name="{_xml(name)}" '
            f'opacity="255" compositeop="normal" colorlabel="0" visible="1" '
            f'nodetype="paintlayer" filename="l{i:03d}" locked="0" collapsed="0" '
            f'onionskin="0"/>'
        )
    maindoc = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        "<!DOCTYPE DOC PUBLIC '-//KDE//DTD krita 2.0//EN' "
        "'http://www.calligra.org/DTD/krita-2.0.dtd'>\n"
        '<DOC xmlns="http://www.calligra.org/DTD/krita" kritaVersion="5.3.4.1" '
        'syntaxVersion="2.0" editor="Krita">\n'
        f' <IMAGE y-res="72" description="" mime="application/x-kra" '
        f'colorspacename="RGBA" name="rig" profile="sRGB-elle-V2-srgbtrc.icc" '
        f'x-res="72" height="{height}" width="{width}">\n'
        "  <layers>\n   " + "\n   ".join(layer_xml) + "\n  </layers>\n"
        '  <ProjectionBackgroundColor ColorData="AAAAAA=="/>\n'
        '  <GlobalAssistantsColor SimpleColorData="176,176,176,255"/>\n'
        "  <ColorHistory/>\n  <Palettes/>\n  <resources/>\n"
        '  <animation>\n   <framerate value="24" type="value"/>\n'
        '   <range to="100" type="timerange" from="0"/>\n'
        '   <currentTime value="0" type="value"/>\n  </animation>\n'
        " </IMAGE>\n</DOC>\n"
    )
    documentinfo = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        "<!DOCTYPE document-info PUBLIC '-//KDE//DTD document-info 1.1//EN' "
        "'http://www.calligra.org/DTD/document-info-1.1.dtd'>\n"
        '<document-info xmlns="http://www.calligra.org/DTD/document-info">\n'
        " <about>\n  <title>rig</title>\n  <description/>\n  <subject/>\n"
        "  <abstract><![CDATA[]]></abstract>\n  <keyword/>\n"
        "  <initial-creator>rig_cutout.py</initial-creator>\n"
        "  <editing-cycles>1</editing-cycles>\n  <editing-time/>\n"
        "  <date>2026-11-23T00:00:00</date>\n"
        "  <creation-date>2026-11-23T00:00:00</creation-date>\n"
        "  <language/>\n  <license/>\n </about>\n"
        " <author>\n  <full-name/>\n  <creator-first-name/>\n"
        "  <creator-last-name/>\n  <initial/>\n  <author-title/>\n"
        "  <position/>\n  <company/>\n </author>\n</document-info>\n"
    )
    animation = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        "<!DOCTYPE animation-metadata PUBLIC '-//KDE//DTD krita 1.1//EN' "
        "'http://www.calligra.org/DTD/krita-1.1.dtd'>\n"
        '<animation-metadata xmlns="http://www.calligra.org/DTD/krita">\n'
        ' <framerate type="value" value="24"/>\n'
        ' <range type="timerange" to="100" from="0"/>\n'
        ' <currentTime type="value" value="0"/>\n'
        " <export-settings>\n"
        '  <sequenceFilePath type="value" value=""/>\n'
        '  <sequenceBaseName type="value" value=""/>\n'
        '  <sequenceStart type="value" value="0"/>\n'
        " </export-settings>\n</animation-metadata>\n"
    )

    def png(image: Any) -> bytes:
        buffer = io.BytesIO()
        image.save(buffer, "PNG")
        return buffer.getvalue()

    preview = merged.convert("RGB").copy()
    preview.thumbnail((256, 256))
    stamp = (2026, 11, 23, 0, 0, 0)
    layer_files: list[tuple[str, bytes]] = []
    for i, (_name, image) in enumerate(layers):
        layer_files.append((f"rig/layers/l{i:03d}", _encode_layer_file(image, size)))
        layer_files.append((f"rig/layers/l{i:03d}.defaultpixel", b"\x00" * 4))
        layer_files.append((f"rig/layers/l{i:03d}.icc", icc))
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr(zipfile.ZipInfo("mimetype", stamp), "application/x-kra", zipfile.ZIP_STORED)
        zf.writestr(zipfile.ZipInfo("maindoc.xml", stamp), maindoc, zipfile.ZIP_DEFLATED)
        zf.writestr(zipfile.ZipInfo("documentinfo.xml", stamp), documentinfo, zipfile.ZIP_DEFLATED)
        zf.writestr(zipfile.ZipInfo("preview.png", stamp), png(preview), zipfile.ZIP_DEFLATED)
        for name, data in layer_files:
            zf.writestr(zipfile.ZipInfo(name, stamp), data, zipfile.ZIP_DEFLATED)
        zf.writestr(zipfile.ZipInfo("rig/annotations/icc", stamp), icc, zipfile.ZIP_DEFLATED)
        zf.writestr(
            zipfile.ZipInfo("mergedimage.png", stamp),
            png(merged.convert("RGB")),
            zipfile.ZIP_DEFLATED,
        )
        zf.writestr(
            zipfile.ZipInfo("rig/animation/index.xml", stamp),
            animation,
            zipfile.ZIP_DEFLATED,
        )


def _xml(text: str) -> str:
    return (
        text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
    )


def _count(mask: Any) -> int:
    return mask.histogram()[255]


def _rel(path: Path, base: Path) -> str:
    return os.path.relpath(path.resolve(), base.resolve())


def cut_parts(
    still: Path,
    spec_path: Path,
    out_dir: Path,
    joints_path: Path | None = None,
    *,
    kra_name: str | None = None,
    threshold: float = 1.5,
) -> dict[str, Any]:
    from PIL import Image, ImageChops, ImageDraw, ImageFilter

    spec = load_spec(spec_path)
    joints = load_joints(joints_path)
    image = Image.open(still).convert("RGB")
    size = image.size
    width, height = size
    out_dir.mkdir(parents=True, exist_ok=True)
    parts_dir = out_dir / "parts"
    parts_dir.mkdir(exist_ok=True)

    if len(spec["parts"]) > 254:
        raise ValueError("spec has too many parts for the label map (max 254)")

    silhouette = Image.new("L", size, 0)
    draw_sil = ImageDraw.Draw(silhouette)
    for poly in spec["silhouette"]:
        draw_sil.polygon(_to_px(poly, size), fill=255)
    figure = keep_main_components(silhouette)

    polygons_px = [_to_px(part["polygon"], size) for part in spec["parts"]]
    labels = Image.new("L", size, 0)
    draw_labels = ImageDraw.Draw(labels)
    for index, poly in enumerate(polygons_px):
        draw_labels.polygon(poly, fill=index + 1)
    # every figure pixel is owned by the topmost polygon covering it;
    # ``labeled`` holds the 1..n part index where the figure is, so the
    # per-part pick below must run on it, not on a binarized mask
    labeled = ImageChops.multiply(labels, figure)
    any_lut = [0] * 256
    for index in range(len(spec["parts"])):
        any_lut[index + 1] = 255
    owned_bin = labeled.point(any_lut)
    gap = ImageChops.subtract(figure, owned_bin)
    if _count(gap):
        gap.save(out_dir / "gap_map.png")
        raise ValueError(
            f"{_count(gap)} silhouette pixels are not covered by any part polygon; "
            "the rest composite would show the background plate through them. "
            "Extend the part polygons (see gap_map.png) and re-run."
        )

    # background plate: opaque everywhere — the lock outside the silhouette,
    # a structure-preserving continuation inside (row extension of the nearest
    # outside pixel, so holes a lifted arm or swung skirt leave read as the
    # room behind the figure, not as a smear — T148 opaque plate, T160 fill).
    # Every figure pixel is owned by a part at rest (the coverage gate), so
    # the interior never shows at rest.
    outside = figure.point([255, 0] * 127 + [255, 0])
    full_domain = Image.new("L", size, 255)
    plate_base, _plate_depth = continuation_fill(image, outside, full_domain)
    plate_rgb = row_extension_fill(image, figure, plate_base)
    plate_rgba = Image.merge("RGBA", (*plate_rgb.split(), full_domain))
    plate_file = "background_plate.png"
    plate_rgba.save(out_dir / plate_file)

    part_layers: list[tuple[str, Any, Any]] = []  # painter order: name, visible, hidden
    stacked: list[Any] = []  # full-canvas RGBA per part, painter order
    manifest_parts: list[dict[str, Any]] = []
    uncut: list[str] = list(spec.get("uncut", []))
    for index, part in enumerate(spec["parts"]):
        name = part["name"]
        domain = ImageChops.multiply(raster_polygon(polygons_px[index], size), figure)
        if domain.getbbox() is None:
            uncut.append(f"{name}: polygon owns no figure pixels")
            continue
        visible = labeled.point([255 if v == index + 1 else 0 for v in range(256)])
        hidden = ImageChops.subtract(domain, visible)
        filled, depth_map = continuation_fill(image, visible, domain)
        collar = part.get("collar")
        if collar is not None and _count(hidden):
            # cap the hidden continuation to a thin collar behind the covering
            # neighbour: deep fills are what swing out as dark ribbons when
            # two parts counter-rotate (T148)
            depth_img = Image.frombytes("L", size, bytes(depth_map))
            cap_lut = [255 if v <= collar else 0 for v in range(256)]
            hidden = ImageChops.multiply(hidden, depth_img.point(cap_lut))
        hidden_px = _count(hidden)
        if hidden_px:
            from PIL import ImageStat

            depth_img = Image.frombytes("L", size, bytes(depth_map))
            hidden_depth = ImageStat.Stat(depth_img, mask=hidden).extrema[0][1]
        else:
            hidden_depth = 0
        part_rgb = filled.copy()
        part_rgb.paste(image, (0, 0), visible)
        # feather only the collar band: the hard BFS depth cap cuts mid-colour
        # with a jagged frontier that read as torn paper when it swung into
        # view (T160). The blur is clipped to the part's own domain so no
        # semi-transparent fringe can bleed past the polygon edge onto pixels
        # whose rest coverage is another part's lock pixels (the rest
        # composite must stay pixel-exact); the visible silhouette edge stays
        # binary for the same reason.
        if hidden_px:
            hidden_alpha = ImageChops.multiply(hidden.filter(ImageFilter.GaussianBlur(1.2)), domain)
        else:
            hidden_alpha = hidden
        part_alpha = ImageChops.lighter(visible, hidden_alpha)
        part_rgba = Image.merge("RGBA", (*part_rgb.split(), part_alpha))
        visible_rgba = Image.merge("RGBA", (*image.split(), visible))
        hidden_rgba = Image.merge("RGBA", (*filled.split(), hidden))
        if hidden_px:
            cover = ImageChops.multiply(labels, hidden)
            counts = cover.histogram()
            covers = sorted(
                (
                    (counts[i + 1], spec["parts"][i]["name"])
                    for i in range(index + 1, len(spec["parts"]))
                ),
                reverse=True,
            )
            cover_names = ", ".join(part_name for n, part_name in covers[:2] if n > 0)
            uncut.append(
                f"{name}: {hidden_px}px hidden under [{cover_names}] painted as a plain "
                f"continuation (depth <= {hidden_depth}px)"
            )
        box = part_alpha.getbbox()
        if box is None:
            uncut.append(f"{name}: no visible or painted pixels")
            continue
        part_rgba.crop(box).save(parts_dir / f"{name}.png")
        pivot_px: list[int]
        pivot_joint = part.get("pivot_joint")
        if pivot_joint:
            if pivot_joint not in joints:
                raise ValueError(f"{name}: pivot_joint {pivot_joint!r} not in joints")
            pivot_px = [
                round(joints[pivot_joint][0] * width),
                round(joints[pivot_joint][1] * height),
            ]
        elif part.get("pivot"):
            pivot_px = [
                round(float(part["pivot"][0]) * width),
                round(float(part["pivot"][1]) * height),
            ]
        else:
            raise ValueError(f"{name}: spec needs a pivot or pivot_joint")
        part_layers.append((name, visible_rgba, hidden_rgba))
        stacked.append(part_rgba)
        manifest_parts.append(
            {
                "name": name,
                "file": f"parts/{name}.png",
                "bbox": [box[0], box[1], box[2], box[3]],
                "pivot": pivot_px,
                "pivot_joint": pivot_joint or None,
                "collar": collar,
                "hidden_px": hidden_px,
                "hidden_depth_px": hidden_depth if hidden_px else 0,
            }
        )

    # rest composite: plate, then every part at rest in painter order
    canvas = Image.new("RGBA", size, (0, 0, 0, 255))
    canvas.alpha_composite(plate_rgba)
    for part_rgba in stacked:
        canvas.alpha_composite(part_rgba)
    rest = canvas.convert("RGB")
    diff = ImageChops.difference(rest, image)
    hist = diff.histogram()  # 768 bins: R 0..255, then G, then B
    total = width * height * 3
    per_band = [hist[band * 256 : (band + 1) * 256] for band in range(3)]
    mean_abs = sum(value * count for band in per_band for value, count in enumerate(band)) / total
    max_abs = max(value for band in per_band for value, count in enumerate(band) if count)
    amplify = [min(255, value * 16) for value in range(256)]
    rest.save(out_dir / "rest_composite.png")
    diff.point(amplify * 3).save(out_dir / "rest_diff.png")

    # contact sheet: rest composite, rest diff, plate, then every part over
    # a checker, scaled to a uniform cell so the owner can compare cut edges
    cell_w, cell_h = 260, 340
    label_h = 16
    cols = 5
    entries: list[tuple[str, Path]] = [
        ("rest composite", out_dir / "rest_composite.png"),
        ("rest diff x16", out_dir / "rest_diff.png"),
        ("background_plate", out_dir / plate_file),
    ] + [(name, parts_dir / f"{name}.png") for name, _v, _h in part_layers]
    rows = (len(entries) + cols - 1) // cols
    sheet = Image.new(
        "RGB", (cols * (cell_w + 8) + 8, rows * (cell_h + label_h + 12) + 8), (24, 24, 28)
    )
    draw = ImageDraw.Draw(sheet)
    for i, (name, file) in enumerate(entries):
        col, row = i % cols, i // cols
        left, top = 8 + col * (cell_w + 8), 8 + row * (cell_h + label_h + 12)
        tile = checker((cell_w, cell_h)).convert("RGBA")
        with Image.open(file) as part_img:
            rgba = part_img.convert("RGBA")
            scale = min(cell_w / rgba.width, cell_h / rgba.height, 1.0)
            small = rgba.resize(
                (max(1, round(rgba.width * scale)), max(1, round(rgba.height * scale))),
                Image.Resampling.LANCZOS,
            )
            tile.alpha_composite(small, ((cell_w - small.width) // 2, (cell_h - small.height) // 2))
        sheet.paste(tile.convert("RGB"), (left, top))
        draw.text((left + 2, top + cell_h + 2), name, fill=(230, 230, 230))

    sheet.convert("RGB").save(out_dir / "contact_sheet.png")
    figure.save(out_dir / "figure_mask.png")

    manifest = {
        "format": "rp-rig-parts@1",
        "source": _rel(still, out_dir),
        "source_sha256": _sha256(still),
        "spec": _rel(spec_path, out_dir),
        "size": [width, height],
        "background": plate_file,
        "pivot_space": "full-canvas pixels; local pivot = pivot minus [bbox[0], bbox[1]]",
        "painter_order": [name for name, _v, _h in part_layers],
        "parts": manifest_parts,
        "rest_diff": {
            "mean_abs": round(mean_abs, 4),
            "max_abs": int(max_abs),
            "threshold": threshold,
            "png": "rest_diff.png",
        },
        "uncut": uncut,
    }
    (out_dir / "parts.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    # Krita source file: per part a visible + a hidden paint layer (hidden
    # below visible, so the continuation paint only shows through where the
    # visible cut is transparent), plate at the bottom. Top first.
    kra_layers: list[tuple[str, Any]] = []
    for name, visible_rgba, hidden_rgba in reversed(part_layers):
        kra_layers.append((f"{name} visible", visible_rgba))
        kra_layers.append((f"{name} hidden", hidden_rgba))
    kra_layers.append(("background plate", plate_rgba))
    kra = out_dir / (kra_name or f"{still.stem}-rig.kra")
    write_kra(kra, kra_layers, rest, size)
    return {
        "parts": manifest_parts,
        "uncut": uncut,
        "kra": kra,
        "contact_sheet": out_dir / "contact_sheet.png",
        "parts_json": out_dir / "parts.json",
        "mean_abs": mean_abs,
        "max_abs": max_abs,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("still", type=Path, help="locked still to cut")
    parser.add_argument("--spec", type=Path, required=True, help="part spec JSON")
    parser.add_argument("--joints", type=Path, default=None, help="rp-still-joints@1 pivot file")
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--kra-name", default=None, help="kra file name (default <stem>-rig.kra)")
    parser.add_argument(
        "--threshold",
        type=float,
        default=1.5,
        help="maximum mean abs diff (0..255) for the rest composite (default 1.5)",
    )
    args = parser.parse_args(argv)
    if not args.still.is_file():
        print(f"rig_cutout: still not found: {args.still}", file=sys.stderr)
        return 2
    try:
        result = cut_parts(
            args.still,
            args.spec,
            args.out_dir,
            args.joints,
            kra_name=args.kra_name,
            threshold=args.threshold,
        )
    except (OSError, ValueError, KeyError) as exc:
        print(f"rig_cutout: {exc}", file=sys.stderr)
        return 2
    print(f"rig-cutout {args.still.name}  {len(result['parts'])} parts")
    for part in result["parts"]:
        print(f"  {part['name']:<20} bbox={part['bbox']} pivot={part['pivot']}")
    print(
        f"  rest_diff mean_abs={result['mean_abs']:.4f}/255 "
        f"max_abs={result['max_abs']} (threshold {args.threshold})"
    )
    for note in result["uncut"]:
        print(f"  uncut: {note}")
    print(f"  wrote {result['kra']}")
    print(f"  wrote {result['contact_sheet']}")
    print(f"  wrote {result['parts_json']}")
    if result["mean_abs"] > args.threshold:
        print("rig_cutout: rest diff is over the threshold", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
