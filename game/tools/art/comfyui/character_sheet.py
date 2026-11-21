#!/usr/bin/env python3
"""Render a locked character from its sheet: one workflow, one small file per character.

A sheet (characters/<id>.json) holds what is particular to a character: the locked
concept image, its tags by slot, and how the standing skeleton sits on it. Everything
else (sampler settings, expression and pose patches) comes from characters/_presets.json
and can be overridden in the sheet. An expression or a pose is picked on the command line,
so a new state needs no new prompt file and no new workflow:

    character_sheet.py character-1                       # the lock as is
    character_sheet.py character-1 --expression teasing
    character_sheet.py character-1 --pose hand_on_hip --expression smile --seed 7
    character_sheet.py character-1 --set denoise=0.25 --tag "scene=full_body, night"
    character_sheet.py character-1 --expression none,teasing,smile --contact   # a state set
    character_sheet.py character-1 --expression all --pose none,hand_on_hip --contact
    character_sheet.py character-1 --list
    character_sheet.py character-1 --expression all --report --max-drift 6   # pass/fail check
    character_sheet.py character-1 --expression all --validate   # nodes exist on server
    character_sheet.py character-4 --init art/concepts/character-4/neutral-locked.jpg   # new sheet
    character_sheet.py character-4 --fit-auto [--write]     # estimate the skeleton fit
    character_sheet.py character-1 --fit-preview         # skeleton drawn over the lock

Renders are drafts: they go to --out (default temp/renders/character_sheet/<id>/ at the
repo root) and no provenance row is written. --contact adds _contact.png: the lock and
every render side by side, each labelled with its colour drift from the lock (mean CIELAB
difference over a 27x36 grid; in testing a faithful render scored under 5). Poses and
--contact need Pillow
(uv run --no-project --with pillow python character_sheet.py ...).
"""

import argparse
import io
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import run_batch

SHEETS_DIR = run_batch.TOOLS_DIR / "characters"
DEFAULT_OUT = run_batch.GAME_DIR.parent / "temp" / "renders" / "character_sheet"


def sheet_path(name):
    """characters/<name>.json, or the path itself when `name` already ends in .json."""
    return Path(name) if name.endswith(".json") else SHEETS_DIR / f"{name}.json"


def merge_patches(shared, own):
    """Shared patches with a sheet's own on top: a sheet entry of the same name changes only
    what it names (a tag, a stage, a setting) and keeps the rest of the shared entry."""
    merged = {name: dict(patch) for name, patch in shared.items()}
    for name, patch in own.items():
        entry = merged.setdefault(name, {})
        for key, value in patch.items():
            if key in ("tags", "stages"):
                entry[key] = {**entry.get(key, {}), **value}
            else:
                entry[key] = value
    return merged


def load_sheet(name):
    """The sheet merged over the shared presets."""
    presets = run_batch.load_json(SHEETS_DIR / "_presets.json", "character presets")
    path = sheet_path(name)
    sheet = run_batch.load_json(path, f"character sheet {name}")
    if sheet.get("format") != "rp-character-sheet@1":
        run_batch.fail(f"character sheet {name} has bad format")
    merged = dict(sheet)
    for key in ("settings", "tags"):
        merged[key] = {**presets.get(key, {}), **sheet.get(key, {})}
    for key in ("expressions", "poses"):
        merged[key] = merge_patches(presets.get(key, {}), sheet.get(key, {}))
    for kind in ("poses", "expressions"):
        skip = sheet.get(f"skip_{kind}", [])
        for shared in list(presets.get(kind, {})):
            if ("*" in skip or shared in skip) and shared not in sheet.get(kind, {}):
                merged[kind].pop(shared, None)
    for key in ("tag_order", "face_slots"):
        merged[key] = sheet.get(key) or presets[key]
    return merged


def new_sheet(name, lock):
    """Write characters/<name>.json for a new character: the lock and an empty tag per slot.

    The tags are the only thing to fill in by hand (there is no tagger on the ComfyUI);
    see the notes in the file for what each slot must and must not contain.
    """
    path = SHEETS_DIR / f"{name}.json"
    if path.exists():
        run_batch.fail(f"{path} already exists; edit it instead")
    if not (run_batch.GAME_DIR / lock).is_file():
        run_batch.fail(f"lock image {lock} not found under game/")
    presets = run_batch.load_json(SHEETS_DIR / "_presets.json", "character presets")
    sheet = {
        "format": "rp-character-sheet@1",
        "id": name,
        "lock": lock,
        "notes": "TODO: fill tags from the lock image. Name only what is visible in it: a tag "
        "for something that is not there redraws the face or outfit (eye colour, "
        "earrings, props). Add settings.face_top_trim if headwear sits on the face "
        "box, and a skeleton fit only for a standing figure.",
        "tags": {slot: "" for slot in presets["tag_order"] if slot != "style"},
    }
    path.write_text(json.dumps(sheet, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


# Where the standing skeleton's landmarks sit in pose_maps coordinates, and how a face box
# relates to the nose. The two ratios were measured on Character 1, whose hand-set fit
# (scale 0.94, offset 54, -37) they reproduce; on four other standing concepts the
# estimate put the skeleton on the face with legs of about the right length.
SKELETON_NOSE = (416, 215)
SKELETON_SOLE_Y = 1255
NOSE_ABOVE_CHIN = 0.348  # of the face box height
STANDING_SCALE = 0.94  # Character 1's hand-set scale ...
FACE_WIDTH = 139  # ... and the width of its detected face box, in pixels at 864 x 1152


# Half the figure width, in face widths, searched for the soles (boots flare out from the head).
FIGURE_HALF_WIDTH = 2.5


def fit_from_boxes(face_box, figure_bottom):
    """Skeleton scale and offset from a face box (x0, y0, x1, y1) and the figure's lowest row."""
    x0, y0, x1, y1 = face_box
    nose_y = y1 - NOSE_ABOVE_CHIN * (y1 - y0)
    scale = (figure_bottom - nose_y) / (SKELETON_SOLE_Y - SKELETON_NOSE[1])
    offset = ((x0 + x1) / 2 - SKELETON_NOSE[0] * scale, nose_y - SKELETON_NOSE[1] * scale)
    return {"scale": round(scale, 3), "offset": [round(offset[0]), round(offset[1])]}


def figure_bottom(image, threshold=45, spread=40, columns=None):
    """Lowest row that differs from a plain background; refuses a busy background.

    columns=(x0, x1) limits the search to a band, so props on the floor beside the
    figure (drones, pets, shadows) do not count as its soles.
    """
    rgb = image.convert("RGB")
    w, h = rgb.size
    x0, x1 = columns or (0, w)
    px = rgb.load()
    edge = [px[x, y] for x in range(w) for y in (0, h - 1)]
    edge += [px[x, y] for y in range(h) for x in (0, w - 1)]
    bg = [sorted(c[i] for c in edge)[len(edge) // 2] for i in range(3)]
    if sum(max(abs(c[i] - bg[i]) for i in range(3)) > threshold for c in edge) > len(edge) * 0.05:
        raise ValueError("the background is not plain, so the figure's bottom cannot be found")
    xs = range(max(x0, 0), min(x1, w), 2)

    def differs(x, y):
        return max(abs(px[x, y][i] - bg[i]) for i in range(3)) > threshold

    rows = [y for y in range(h) if sum(differs(x, y) for x in xs) > spread // 6]
    if not rows:
        raise ValueError("no figure found against the background")
    return rows[-1]


def fit_from_face(face_box):
    """Skeleton fit from the face box alone, for seated or lying figures.

    The legs are bent or spread, so the soles say nothing about the figure's size; the face
    width does. Character 1's face is FACE_WIDTH wide at scale 0.94; the hand fits of
    Characters 2 and 3 have scales within 3 percent of this rule and offsets within about
    35 px (they were tuned for the arm, not the nose), so treat it as a starting point.
    """
    x0, y0, x1, y1 = face_box
    scale = STANDING_SCALE * (x1 - x0) / FACE_WIDTH
    nose_y = y1 - NOSE_ABOVE_CHIN * (y1 - y0)
    offset = ((x0 + x1) / 2 - SKELETON_NOSE[0] * scale, nose_y - SKELETON_NOSE[1] * scale)
    return {"scale": round(scale, 3), "offset": [round(offset[0]), round(offset[1])]}


def detect_face(sheet, base_url):
    """Face box (left, top, right, bottom) of the lock at the sheet's size, from the server."""
    from PIL import Image

    size = (sheet["settings"]["width"], sheet["settings"]["height"])
    lock = run_batch.GAME_DIR / sheet["lock"]
    graph = {
        "1": {
            "class_type": "LoadImage",
            "inputs": {"image": run_batch.comfy_upload_image(base_url, lock)},
        },
        "2": {
            "class_type": "ImageScale",
            "inputs": {
                "image": ["1", 0],
                "upscale_method": "bicubic",
                "width": size[0],
                "height": size[1],
                "crop": "disabled",
            },
        },
        "3": {
            "class_type": "UltralyticsDetectorProvider",
            "inputs": {"model_name": "bbox/face_yolov8m.pt"},
        },
        "4": {
            "class_type": "BboxDetectorCombined_v2",
            "inputs": {
                "bbox_detector": ["3", 0],
                "image": ["2", 0],
                "threshold": 0.5,
                "dilation": 0,
            },
        },
        "5": {"class_type": "MaskToImage", "inputs": {"mask": ["4", 0]}},
        "6": {"class_type": "PreviewImage", "inputs": {"images": ["5", 0]}},
    }
    _, outputs = run_batch.run_job(base_url, graph)
    shot = outputs["6"]["images"][0]
    query = urllib.parse.urlencode({k: shot[k] for k in ("filename", "subfolder", "type")})
    with urllib.request.urlopen(f"{base_url}/view?{query}", timeout=60) as response:
        mask = Image.open(io.BytesIO(response.read())).convert("L").point([0] * 128 + [255] * 128)
    face = mask.getbbox()
    if face is None:
        raise ValueError("no face found in the lock")
    return face


def face_region(sheet, base_url, margin=1.0):
    """The face box grown by `margin` of its size, as picture fractions, for the smear check."""
    width, height = sheet["settings"]["width"], sheet["settings"]["height"]
    left, top, right, bottom = detect_face(sheet, base_url)
    gx, gy = (right - left) * margin, (bottom - top) * margin
    return (
        max(left - gx, 0) / width,
        max(top - gy, 0) / height,
        min(right + gx, width) / width,
        min(bottom + gy, height) / height,
    )


def estimate_fit(sheet, base_url):
    """Estimate the skeleton fit from the lock: face detector on the server, plus pixels."""
    from PIL import Image

    size = (sheet["settings"]["width"], sheet["settings"]["height"])
    lock = run_batch.GAME_DIR / sheet["lock"]
    face = detect_face(sheet, base_url)
    reach = round(FIGURE_HALF_WIDTH * (face[2] - face[0]))
    centre = (face[0] + face[2]) // 2
    bottom = figure_bottom(Image.open(lock).resize(size), columns=(centre - reach, centre + reach))
    return fit_from_boxes(face, bottom)


def fit_point(sheet, point):
    fit = sheet["skeleton"]
    return (point[0] * fit["scale"] + fit["offset"][0], point[1] * fit["scale"] + fit["offset"][1])


def draw_skeleton(sheet, skeleton, size, image=None):
    """pose_maps skeleton moved onto the character; drawn on black, or over image."""
    from PIL import Image, ImageDraw

    import pose_maps  # needs Pillow

    points = {
        i: fit_point(sheet, p) for i, p in {**pose_maps.BASE, **pose_maps.POSES[skeleton]}.items()
    }
    img = image or Image.new("RGB", size, (0, 0, 0))
    draw = ImageDraw.Draw(img)
    for i, (a, b) in enumerate(pose_maps.LIMBS):
        draw.line(
            [points[a], points[b]], fill=tuple(int(c * 0.6) for c in pose_maps.COLORS[i]), width=8
        )
    for i, p in points.items():
        draw.ellipse([p[0] - 5, p[1] - 5, p[0] + 5, p[1] + 5], fill=pose_maps.COLORS[i])
    return img


def area_boxes(patch):
    """The pose patch's repaint boxes: `area` plus any `more_areas`, each [x0, y0, x1, y1]."""
    return [patch["area"], *patch.get("more_areas", [])]


def draw_area(sheet, boxes, size):
    """White-on-black mask of the repaint boxes (pose_maps coordinates moved by the fit)."""
    from PIL import Image, ImageDraw

    img = Image.new("RGB", size, (0, 0, 0))
    draw = ImageDraw.Draw(img)
    for area in boxes:
        box = [*fit_point(sheet, area[:2]), *fit_point(sheet, area[2:])]
        draw.rectangle(box, fill=(255, 255, 255))
    return img


def area_fractions(sheet, pose, margin=0.15):
    """A pose's repaint boxes as picture fractions, each grown by `margin` of its size."""
    width, height = sheet["settings"]["width"], sheet["settings"]["height"]
    boxes = []
    for area in area_boxes(sheet["poses"][pose]):
        left, top = fit_point(sheet, area[:2])
        right, bottom = fit_point(sheet, area[2:])
        gx, gy = (right - left) * margin, (bottom - top) * margin
        boxes.append(
            (
                max(left - gx, 0) / width,
                max(top - gy, 0) / height,
                min(right + gx, width) / width,
                min(bottom + gy, height) / height,
            )
        )
    return boxes


def build_prompt(
    sheet, expression=None, pose=None, seed=None, overrides=None, tags=None, work_dir=None
):
    """One run_batch prompt for the sheet with the chosen patches applied, in that order:
    presets, expression, pose, then overrides and tags from the caller."""
    prompt = dict(sheet["settings"])
    slots = dict(sheet["tags"])
    stages = {}
    parts = [sheet["id"]]
    patches = []
    for kind, name in (("expressions", expression), ("poses", pose)):
        if not name:
            continue
        if name not in sheet[kind]:
            run_batch.fail(
                f"{sheet['id']}: no {kind[:-1]} named {name}; have {sorted(sheet[kind])}"
            )
        patches.append(sheet[kind][name])
        parts.append(name)
    for patch in patches:
        for key, value in patch.items():
            if key == "tags":
                slots.update(value)
            elif key == "stages":
                stages.update(value)
            elif key not in ("skeleton", "area", "more_areas"):
                prompt[key] = value
    slots.update(tags or {})
    prompt.update(overrides or {})
    stages.update(prompt.pop("stages", {}))
    if seed is not None:
        prompt["seed"] = seed
    if pose and "pose_image" not in prompt:
        patch = sheet["poses"][pose]
        if "skeleton" not in sheet:
            run_batch.fail(
                f"{sheet['id']}: pose {pose} needs a skeleton fit in the sheet "
                "(or pose_image and pose_mask given in the pose)"
            )
        size = (prompt["width"], prompt["height"])
        work_dir = Path(work_dir or DEFAULT_OUT / sheet["id"])
        work_dir.mkdir(parents=True, exist_ok=True)
        pose_path = work_dir / f"_pose_{pose}.png"
        area_path = work_dir / f"_area_{pose}.png"
        draw_skeleton(sheet, patch["skeleton"], size).save(pose_path)
        draw_area(sheet, area_boxes(patch), size).save(area_path)
        prompt.update(pose_image=str(pose_path), pose_mask=str(area_path))
    if pose:
        stages["repose"] = True
    prompt["asset_id"] = "_".join(parts) + f"_seed{prompt['seed']}"
    prompt["positive"] = ", ".join(slots[s] for s in sheet["tag_order"] if slots.get(s))
    prompt.setdefault(
        "face_positive", ", ".join(slots[s] for s in sheet["face_slots"] if slots.get(s))
    )
    prompt["init_image"] = str(run_batch.GAME_DIR / sheet["lock"])
    prompt["target"] = "art/unused.png"
    prompt["stages"] = stages
    return prompt


def render(prompt, out_dir, base_url):
    ctx = run_batch.Context()
    run_batch.validate_prompt(ctx, prompt)
    graph = run_batch.build_graph(ctx, prompt) if not ctx.errors else {}
    if ctx.errors:
        run_batch.fail("; ".join(ctx.errors))
    run_batch.upload_stage_images(ctx, base_url, graph)
    run_batch.validate_server_graph(
        graph, run_batch.comfy_get(f"{base_url}/object_info", timeout=60)
    )
    _, outputs = run_batch.run_job(base_url, graph)
    image = next(v for k, v in outputs.items() if k.startswith("ship") and v.get("images"))[
        "images"
    ][0]
    query = urllib.parse.urlencode({k: image[k] for k in ("filename", "subfolder", "type")})
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = out_dir / f"{prompt['asset_id']}.png"
    with urllib.request.urlopen(f"{base_url}/view?{query}", timeout=120) as response:
        dest.write_bytes(response.read())
    return dest


def render_checked(
    lock_path,
    build,
    out_dir,
    base_url,
    retries=2,
    step=1000,
    region=None,
    colour=False,
    ignore=None,
    max_drift=None,
):
    """Render, and when the result has a smeared patch try again with the next seed.

    `build(seed_offset)` returns the prompt for that attempt. A rejected render moves to
    out_dir/_rejected/ (kept for a look, not deleted); after `retries` extra tries the last
    render is kept and the warning stays. With `colour` a recoloured patch (see
    `colour_patches`, `ignore` as there) is rejected the same way, and so is a render whose
    mean drift is over `max_drift`. Without Pillow nothing is checked.
    """
    attempt = 0
    while True:
        prompt = build(attempt * step)
        dest = render(prompt, out_dir, base_url)
        try:
            problems = []
            if smeared(soft_cells(lock_path, dest, region=region)):
                problems.append("smeared")
            if colour and colour_patches(lock_path, dest, ignore=ignore):
                problems.append("recoloured")
            if colour and chroma_patches(lock_path, dest, ignore=ignore):
                problems.append("desaturated")
            if max_drift is not None and colour_drift(lock_path, dest, ignore) > max_drift:
                problems.append("drifted")
        except ImportError:
            return dest, 0
        if not problems:
            return dest, attempt
        what = " and ".join(problems)
        if attempt >= retries:
            print(
                f"  WARNING: {what} result kept after retries; try --set or other tags", flush=True
            )
            return dest, attempt
        rejected = out_dir / "_rejected"
        rejected.mkdir(exist_ok=True)
        dest.replace(rejected / dest.name)
        attempt += 1
        print(f"  {what} result in {dest.name}; retrying with seed +{attempt * step}", flush=True)


def _lab_cells(path, grid):
    """CIELAB values (L 0-255, a, b) of the image reduced to a coarse grid, row by row."""
    from PIL import Image, ImageCms

    to_lab = ImageCms.buildTransformFromOpenProfiles(
        ImageCms.createProfile("sRGB"), ImageCms.createProfile("LAB"), "RGB", "LAB"
    )
    image = Image.open(path).convert("RGB").resize(grid, Image.Resampling.BOX)
    lab = ImageCms.applyTransform(image, to_lab)
    assert lab is not None  # only None when applyTransform is given an in-place target
    return _pixels(lab)


def colour_cells(lock_path, render_path, grid=(27, 36)):
    """CIELAB difference per cell of a coarse grid, as {(column, row): difference}."""
    pairs = zip(_lab_cells(lock_path, grid), _lab_cells(render_path, grid), strict=True)
    diffs = [
        (((a[0] - b[0]) * 100 / 255) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2) ** 0.5
        for a, b in pairs
    ]
    return {(i % grid[0], i // grid[0]): d for i, d in enumerate(diffs)}


def colour_drift(lock_path, render_path, ignore=None):
    """Mean CIELAB difference between two images over a coarse 27x36 grid.

    `ignore` (boxes as for `colour_patches`) leaves those cells out of the mean.
    """
    cells = colour_cells(lock_path, render_path)
    kept = [d for cell, d in cells.items() if not _ignored(cell, (27, 36), ignore)]
    diffs = kept or list(cells.values())
    return sum(diffs) / len(diffs)


def ignore_boxes(sheet, pose=None):
    """Boxes (picture fractions) the colour checks leave out: the sheet's `recolour_ignore`
    (parts that may differ on purpose, such as skin) and the area a pose repaints."""
    boxes = [list(box) for box in sheet.get("recolour_ignore", [])]
    if pose and "area" in sheet["poses"][pose]:
        boxes += area_fractions(sheet, pose)
    return boxes or None


def _ignored(cell, grid, ignore):
    """Whether a grid cell touches one of the boxes (picture fractions) that may change."""
    if ignore and isinstance(ignore[0], int | float):
        ignore = [ignore]
    return any(
        (cell[0] + 1) / grid[0] > box[0]
        and cell[0] / grid[0] < box[2]
        and (cell[1] + 1) / grid[1] > box[1]
        and cell[1] / grid[1] < box[3]
        for box in ignore or []
    )


def _solid_blocks(cells):
    """The cells that belong to a solid 2x2 block of `cells`, sorted."""
    cells = set(cells)
    blocks = [{(x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)} for x, y in cells]
    return sorted(set().union(*(b for b in blocks if b <= cells)))


def colour_patches(lock_path, render_path, threshold=15.0, ignore=None, grid=(27, 36)):
    """Cells of a solid 2x2 block whose colour moved more than `threshold` from the lock.

    The mean drift hides a recoloured prop (a flask); a block this large and this far
    off is a real recolour. `ignore` is one box or a list of boxes (left, top, right, bottom
    as picture fractions) that are meant to change, such as the repainted arm of a pose.
    """
    far = [
        cell
        for cell, d in colour_cells(lock_path, render_path, grid).items()
        if d > threshold and not _ignored(cell, grid, ignore)
    ]
    return _solid_blocks(far)


def chroma_patches(lock_path, render_path, floor=30.0, ratio=0.6, ignore=None, grid=(54, 72)):
    """Cells of a solid 2x2 block where a vivid colour lost its saturation.

    Boots going from deep red to muted brown keep their hue and barely move in overall
    CIELAB distance, so `colour_patches` misses them. Here a cell counts when the lock's
    chroma is at least `floor` and the render keeps under `ratio` of it, on a finer grid.
    `ignore` is as for `colour_patches`.
    """
    import math

    lock, render = _lab_cells(lock_path, grid), _lab_cells(render_path, grid)
    lost = []
    for i, (a, b) in enumerate(zip(lock, render, strict=True)):
        before = math.hypot(a[1] - 128, a[2] - 128)
        after = math.hypot(b[1] - 128, b[2] - 128)
        cell = (i % grid[0], i // grid[0])
        if before >= floor and after < ratio * before and not _ignored(cell, grid, ignore):
            lost.append(cell)
    return _solid_blocks(lost)


def _pixels(image):
    """Pixel values of a PIL image (getdata is deprecated from Pillow 13)."""
    getter = getattr(image, "get_flattened_data", None) or image.getdata
    return list(getter())


def soft_cells(lock_path, render_path, grid=(12, 16), ratio=0.3, floor=1.5, region=None):
    """Cells of a coarse grid where the render has lost most of the lock's fine detail.

    The colour drift averages over the whole picture, so a smeared face scores like a good
    render. Here each cell's detail (mean absolute neighbour difference in grey) is compared
    with the same cell of the lock; a cell counts when the lock had detail (above `floor`)
    and the render kept under `ratio` of it. Returns the flagged (column, row) cells.
    `region` (left, top, right, bottom as picture fractions) limits the check to cells that
    touch it, so props elsewhere that the refine pass redraws more cleanly are not flagged.
    """
    from PIL import Image

    size = (grid[0] * 24, grid[1] * 24)

    def detail(path):
        grey = Image.open(path).convert("L").resize(size, Image.Resampling.BOX)
        pixels = _pixels(grey)
        w, h = size
        cw, ch = w // grid[0], h // grid[1]
        out = {}
        for gy in range(grid[1]):
            for gx in range(grid[0]):
                total = 0
                for y in range(gy * ch, (gy + 1) * ch - 1):
                    row = y * w
                    for x in range(gx * cw, (gx + 1) * cw - 1):
                        v = pixels[row + x]
                        total += abs(v - pixels[row + x + 1]) + abs(v - pixels[row + w + x])
                out[(gx, gy)] = total / (cw * ch)
        return out

    lock, render = detail(lock_path), detail(render_path)

    def inside(cell):
        if region is None:
            return True
        gx, gy = cell
        return (
            (gx + 1) / grid[0] > region[0]
            and gx / grid[0] < region[2]
            and (gy + 1) / grid[1] > region[1]
            and gy / grid[1] < region[3]
        )

    return [c for c, d in lock.items() if d >= floor and render[c] < ratio * d and inside(c)]


def smeared(cells):
    """True when the flagged cells include a solid 2x2 block: a lost patch, not scattered noise."""
    flagged = set(cells)
    return any({(x + 1, y), (x, y + 1), (x + 1, y + 1)} <= flagged for x, y in flagged)


def report_rows(lock_path, renders, max_drift=None, region=None, ignores=None):
    """One verdict per render: drift and each check, as dicts (the data behind `report`)."""
    rows = []
    for path in renders:
        ignore = (ignores or {}).get(path)
        drift = colour_drift(lock_path, path, ignore)
        row = {
            "render": path.stem,
            "path": str(path),
            "drift": round(drift, 2),
            "smeared": smeared(soft_cells(lock_path, path, region=region)),
            "recoloured": bool(colour_patches(lock_path, path, ignore=ignore)),
            "desaturated": bool(chroma_patches(lock_path, path, ignore=ignore)),
            "over_drift": max_drift is not None and drift > max_drift,
        }
        row["ok"] = not (
            row["smeared"] or row["recoloured"] or row["desaturated"] or row["over_drift"]
        )
        rows.append(row)
    return rows


def report(lock_path, renders, max_drift=None, region=None, ignores=None, rows=None):
    """A table of colour drift and smear verdict per render, and whether all of them pass.

    A render fails when it is smeared, has a recoloured patch (RECOLOURED) or, if `max_drift`
    is given, drifts further than that from the lock. This is the one-command check after a
    workflow change. `rows` are the verdicts from `report_rows` when the caller has them.
    """
    rows = rows or report_rows(lock_path, renders, max_drift, region, ignores)
    lines = [f"{'render':56} {'drift':>6}  verdict"]
    for row in rows:
        problems = [
            *(["SMEARED"] if row["smeared"] else []),
            *(["RECOLOURED"] if row["recoloured"] else []),
            *(["DESATURATED"] if row["desaturated"] else []),
            *([f"drift over {max_drift:g}"] if row["over_drift"] else []),
        ]
        lines.append(f"{row['render']:56} {row['drift']:6.1f}  {', '.join(problems) or 'ok'}")
    ok = all(row["ok"] for row in rows)
    lines.append("PASS" if ok else "FAIL")
    return lines, ok


def contact_sheet(lock_path, renders, dest, cell=(432, 576), region=None):
    """The lock and each render in a row, labelled with name and drift."""
    from PIL import Image, ImageDraw

    entries = [("lock", lock_path, None)] + [
        (p.stem, p, colour_drift(lock_path, p)) for p in renders
    ]
    cols = min(len(entries), 5)
    rows = -(-len(entries) // cols)
    sheet = Image.new("RGB", (cols * cell[0], rows * (cell[1] + 24)), (0, 0, 0))
    draw = ImageDraw.Draw(sheet)
    for i, (label, path, drift) in enumerate(entries):
        x, y = (i % cols) * cell[0], (i // cols) * (cell[1] + 24)
        sheet.paste(Image.open(path).convert("RGB").resize(cell), (x, y))
        text = label if drift is None else f"{label}  drift {drift:.1f}"
        if drift is not None and smeared(soft_cells(lock_path, path, region=region)):
            text += "  SMEARED"
        draw.text((x + 6, y + cell[1] + 6), text, fill=(255, 255, 255))
    sheet.save(dest)
    return dest


def choices(value, available):
    """A comma list from the command line; 'none' is the unpatched lock, 'all' every preset."""
    if not value:
        return [None]
    names: list[str | None] = []
    for name in value.split(","):
        names.extend(sorted(available) if name == "all" else [None if name == "none" else name])
    return names


def parse_pairs(pairs):
    result = {}
    for pair in pairs or []:
        key, sep, value = pair.partition("=")
        if not sep:
            run_batch.fail(f"expected key=value, got {pair!r}")
        try:
            result[key] = json.loads(value)
        except json.JSONDecodeError:
            result[key] = value
    return result


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("sheet", help="character id (characters/<id>.json) or a path to a sheet")
    parser.add_argument("--expression", help="name, comma list, none or all")
    parser.add_argument("--pose", help="name, comma list, none or all")
    parser.add_argument(
        "--contact", action="store_true", help="also write _contact.png with drift scores"
    )
    parser.add_argument(
        "--report-json",
        metavar="FILE",
        help="also write the per-render verdicts (drift, smeared, recoloured, retries) as JSON",
    )
    parser.add_argument(
        "--report",
        action="store_true",
        help="print drift and smear verdict per render; exit 1 if any render fails",
    )
    parser.add_argument(
        "--max-drift",
        type=float,
        help="also fail a render whose colour drift from the lock exceeds this (implies --report)",
    )
    parser.add_argument(
        "--retries",
        type=int,
        default=2,
        help="extra tries with a bumped seed when a render has a smeared patch (default 2)",
    )
    parser.add_argument(
        "--init",
        metavar="LOCK",
        help="create characters/<sheet>.json for a new "
        "character from this lock image (path under game/), then stop",
    )
    parser.add_argument("--seed", type=int, action="append", help="repeat for several seeds")
    parser.add_argument(
        "--set",
        action="append",
        metavar="KEY=VALUE",
        help="override a prompt key, e.g. denoise=0.25",
    )
    parser.add_argument(
        "--stage",
        action="append",
        metavar="NAME=true|false",
        help="turn a workflow stage on or off",
    )
    parser.add_argument("--tag", action="append", metavar="SLOT=TAGS", help="replace a tag slot")
    parser.add_argument("--out", help="output directory")
    parser.add_argument(
        "--list", action="store_true", help="print the expressions and poses and stop"
    )
    parser.add_argument(
        "--fit-auto",
        action="store_true",
        help="estimate the skeleton fit from the lock (face detector on the server), draw it "
        "over the lock and print it; add --write to store it in the sheet",
    )
    parser.add_argument(
        "--seated",
        action="store_true",
        help="with --fit-auto: size the skeleton from the face width alone (seated or lying)",
    )
    parser.add_argument(
        "--write", action="store_true", help="with --fit-auto: write the fit into the sheet file"
    )
    parser.add_argument(
        "--fit-preview",
        action="store_true",
        help="draw the standing skeleton over the lock and stop",
    )
    parser.add_argument(
        "--validate",
        action="store_true",
        help="compile each state and check its nodes against the running ComfyUI; no render",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="compile and print the prompt; no server contact"
    )
    args = parser.parse_args()

    if args.init:
        print(new_sheet(args.sheet, args.init))
        return
    sheet = load_sheet(args.sheet)
    needs_tags = not (args.list or args.fit_preview or args.fit_auto)
    if not sheet["tags"].get("identity") and needs_tags:
        run_batch.fail(f"{args.sheet}: the identity tags are empty; fill them in the sheet first")
    out_dir = Path(args.out) if args.out else DEFAULT_OUT / sheet["id"]
    if args.list:
        print("expressions:", ", ".join(sorted(sheet["expressions"])))
        print(
            "poses:",
            ", ".join(sorted(sheet["poses"])) or "(none)"
            if "skeleton" in sheet
            else "(no skeleton fit in the sheet)",
        )
        return
    if args.fit_auto:
        from PIL import Image

        base_url = os.environ.get("COMFYUI_URL", "http://127.0.0.1:8188").rstrip("/")
        try:
            fit = (
                fit_from_face(detect_face(sheet, base_url))
                if args.seated
                else estimate_fit(sheet, base_url)
            )
        except ValueError as error:
            run_batch.fail(f"{args.sheet}: {error}")
        size = (sheet["settings"]["width"], sheet["settings"]["height"])
        lock = Image.open(run_batch.GAME_DIR / sheet["lock"]).convert("RGB").resize(size)
        out_dir.mkdir(parents=True, exist_ok=True)
        dest = out_dir / "_fit_auto.png"
        draw_skeleton({**sheet, "skeleton": fit}, "attention", size, lock).save(dest)
        print(f'"skeleton": {json.dumps(fit)}')
        print(f"{dest}  (check the skeleton sits on the figure, then --write)")
        if args.write:
            path = sheet_path(args.sheet)
            raw = run_batch.load_json(path, f"character sheet {args.sheet}")
            raw["skeleton"] = fit
            path.write_text(json.dumps(raw, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"wrote {path}")
        return
    if args.fit_preview:
        from PIL import Image

        if "skeleton" not in sheet:
            run_batch.fail(f"{args.sheet}: no skeleton fit in the sheet; run --fit-auto first")

        size = (sheet["settings"]["width"], sheet["settings"]["height"])
        lock = Image.open(run_batch.GAME_DIR / sheet["lock"]).convert("RGB").resize(size)
        out_dir.mkdir(parents=True, exist_ok=True)
        dest = out_dir / "_fit_preview.png"
        draw_skeleton(
            sheet, (args.pose and sheet["poses"][args.pose]["skeleton"]) or "attention", size, lock
        ).save(dest)
        print(dest)
        return
    overrides = parse_pairs(args.set)
    if args.stage:
        overrides["stages"] = parse_pairs(args.stage)
    base_url = os.environ.get("COMFYUI_URL", "http://127.0.0.1:8188").rstrip("/")
    found: list[tuple[float, float, float, float] | None] = []

    def get_region():
        """The face box for the smear check, looked up on the server once, when first needed."""
        if not found:
            try:
                found.append(face_region(sheet, base_url))
            except ValueError as error:
                print(f"warning: smear check covers the whole picture ({error})", file=sys.stderr)
                found.append(None)
        return found[0]

    rendered = []
    ignores = {}
    retries = {}
    for pose in choices(args.pose, sheet["poses"]):
        for expression in choices(args.expression, sheet["expressions"]) or [None]:
            for seed in args.seed or [None]:
                skipped = (sheet.get("skip_seeds") or {}).get(expression) or []
                if seed is not None and seed in skipped:
                    print(f"skip {expression} seed {seed} (sheet skip_seeds)", flush=True)
                    continue
                prompt = build_prompt(
                    sheet, expression, pose, seed, overrides, parse_pairs(args.tag), out_dir
                )
                if args.dry_run or args.validate:
                    ctx = run_batch.Context()
                    run_batch.validate_prompt(ctx, prompt)
                    graph = run_batch.build_graph(ctx, prompt) if not ctx.errors else {}
                    if ctx.errors:
                        run_batch.fail("; ".join(ctx.errors))
                    if args.validate:
                        info = run_batch.comfy_get(f"{base_url}/object_info", timeout=60)
                        try:
                            run_batch.validate_server_graph(graph, info)
                        except ValueError as error:
                            run_batch.fail(f"{prompt['asset_id']}: {error}")
                        print(f"ok  {prompt['asset_id']}  ({len(graph)} nodes)")
                    else:
                        print(json.dumps(prompt, indent=2))
                    continue
                lock_path = run_batch.GAME_DIR / sheet["lock"]

                def build(offset, expression=expression, pose=pose, seed=seed):
                    first = build_prompt(
                        sheet, expression, pose, seed, overrides, parse_pairs(args.tag), out_dir
                    )
                    if not offset:
                        return first
                    return build_prompt(
                        sheet,
                        expression,
                        pose,
                        first["seed"] + offset,
                        overrides,
                        parse_pairs(args.tag),
                        out_dir,
                    )

                ignore = ignore_boxes(sheet, pose)
                path, tries = render_checked(
                    lock_path,
                    build,
                    out_dir,
                    base_url,
                    args.retries,
                    region=get_region(),
                    colour=True,
                    max_drift=args.max_drift,
                    ignore=ignore,
                )
                rendered.append(path)
                retries[path] = tries
                if ignore:
                    ignores[path] = ignore
                print(
                    path,
                    f"(after {tries} retr{'y' if tries == 1 else 'ies'})" if tries else "",
                    flush=True,
                )
    lock_path = run_batch.GAME_DIR / sheet["lock"]
    if args.contact and rendered:
        print(contact_sheet(lock_path, rendered, out_dir / "_contact.png", region=get_region()))
    if (args.report or args.report_json or args.max_drift is not None) and rendered:
        rows = report_rows(lock_path, rendered, args.max_drift, get_region(), ignores)
        for row in rows:
            row["retries"] = retries.get(Path(row["path"]), 0)
        lines, passed = report(lock_path, rendered, args.max_drift, rows=rows)
        print("\n".join(lines))
        if args.report_json:
            report_path = Path(args.report_json)
            report_path.parent.mkdir(parents=True, exist_ok=True)
            report_path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
        if not passed:
            sys.exit(1)


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    main()
