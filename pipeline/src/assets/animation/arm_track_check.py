"""Validate and summarise ``rp-arm-track@1`` files; optionally draw a stick-figure contact strip.

  python3 pipeline/src/assets/animation/arm_track_check.py game/tools/art/comfyui/clips/motions/arm-tracks/*.json
  python3 pipeline/src/assets/animation/arm_track_check.py TRACK.json --strip OUT.png [--still IMAGE]

Checks: format tag, 16 frames, joint keys, finite numbers, frame 15 within 6 px of rest for every
joint, max per-frame tip speed (default <= 120 px/frame), constant 3D segment lengths (depth included,
equal to the rest 2D length within 1.5 px), no hand detach (segments share joints by construction).
Pure Python; Pillow only for --strip.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

JOINTS = ("sho", "elb", "wr", "tip")
SEGMENTS = (("sho", "elb"), ("elb", "wr"), ("wr", "tip"))
FORMAT = "rp-arm-track@1"
LOOP_TOL_PX = 6.0
MAX_TIP_SPEED = 120.0
LEN_TOL = 1.5


def _dist(a, b) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _finite(v) -> bool:
    return isinstance(v, (int, float)) and math.isfinite(v)


def load(path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def check(track: dict, max_tip_speed: float = MAX_TIP_SPEED) -> list[str]:
    """Return a list of problems (empty == valid)."""
    errs: list[str] = []
    if track.get("format") != FORMAT:
        errs.append(f"format must be {FORMAT!r}")
    if track.get("fps") != 16:
        errs.append("fps must be 16")
    size = track.get("size")
    if not (isinstance(size, list) and len(size) == 2 and all(_finite(s) and s > 0 for s in size)):
        errs.append("size must be [w, h]")
    rest = track.get("rest")
    frames = track.get("frames")
    if not isinstance(rest, dict) or any(j not in rest for j in JOINTS):
        errs.append("rest needs sho/elb/wr/tip")
        return errs
    if not isinstance(frames, list) or len(frames) != 16:
        errs.append("need exactly 16 frames")
        return errs
    for j in JOINTS:
        if not (len(rest[j]) == 2 and all(_finite(c) for c in rest[j])):
            errs.append(f"rest.{j} not finite [x, y]")
    for i, fr in enumerate(frames):
        for j in JOINTS:
            p = fr.get(j)
            if not (isinstance(p, list) and len(p) == 2 and all(_finite(c) for c in p)):
                errs.append(f"frame {i}: {j} missing or not finite")
            z = (fr.get("depth") or {}).get(j)
            if not _finite(z):
                errs.append(f"frame {i}: depth.{j} missing or not finite")
    if errs:
        return errs
    for j in JOINTS:
        d = _dist(frames[15][j], rest[j])
        if d > LOOP_TOL_PX:
            errs.append(f"frame 15 {j} is {d:.1f} px from rest (> {LOOP_TOL_PX})")
    for i in range(1, 16):
        sp = _dist(frames[i]["tip"], frames[i - 1]["tip"])
        if sp > max_tip_speed:
            errs.append(f"frame {i}: tip speed {sp:.1f} px/frame > {max_tip_speed}")
    for a, b in SEGMENTS:
        rl = _dist(rest[a], rest[b])
        for i, fr in enumerate(frames):
            dz = fr["depth"][a] - fr["depth"][b]
            l3 = math.sqrt(_dist(fr[a], fr[b]) ** 2 + dz * dz)
            if abs(l3 - rl) > LEN_TOL:
                errs.append(f"frame {i}: 3D length {a}-{b} {l3:.1f} != rest {rl:.1f}")
                break
    return errs


def stats(track: dict) -> dict:
    fr, rest = track["frames"], track["rest"]
    tip = [f["tip"] for f in fr]
    path = sum(_dist(tip[i], tip[i - 1]) for i in range(1, len(tip)))
    xs, ys = [p[0] for p in tip], [p[1] for p in tip]
    ratios = {}
    for a, b in SEGMENTS:
        rl = _dist(rest[a], rest[b]) or 1.0
        ratios[f"{a}-{b}"] = min(_dist(f[a], f[b]) for f in fr) / rl
    return {
        "tip_travel_from_rest_px": max(_dist(p, rest["tip"]) for p in tip),
        "tip_path_px": path,
        "tip_extent_px": [max(xs) - min(xs), max(ys) - min(ys)],
        "max_tip_speed_px_per_frame": max(_dist(tip[i], tip[i - 1]) for i in range(1, len(tip))),
        "wrist_travel_from_rest_px": max(_dist(f["wr"], rest["wr"]) for f in fr),
        "min_foreshortening_ratio": min(ratios.values()),
        "min_ratio_by_segment": ratios,
        "frame15_max_error_px": max(_dist(fr[15][j], rest[j]) for j in JOINTS),
    }


# ----------------------------------------------------------------------------- strip (Pillow)
STILLS = {
    "measured-cut": ("game/assets/clips/measured-cut_idle-alert_seed7_fast.ogv", "measured_cut"),
    "strike": ("game/assets/clips/strike_idle-alert_seed5_fast.ogv", "strike"),
    "advance": (None, "advance"),
    "block": (None, "block"),
}


def _still(track: dict, root: Path, override: str | None):
    import subprocess
    import tempfile

    from PIL import Image

    size = tuple(track["size"])
    if override:
        return Image.open(override).convert("RGB").resize(size)
    ogv, lock = STILLS.get(track["character"], (None, None))
    if ogv and (root / ogv).is_file():
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "f0.png"
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(root / ogv), "-frames:v", "1", str(out)],
                           check=True)
            return Image.open(out).convert("RGB").resize(size)
    return Image.open(root / f"game/art/concepts/cards/{lock}-locked.jpg").convert("RGB").resize(size)


def strip(track: dict, out: Path, root: Path, still: str | None = None, cols: int = 8) -> None:
    from PIL import Image, ImageDraw

    base = _still(track, root, still)
    pts = [f[j] for f in track["frames"] for j in JOINTS] + [track["rest"][j] for j in JOINTS]
    m = 30
    x0 = max(0, int(min(p[0] for p in pts)) - m)
    y0 = max(0, int(min(p[1] for p in pts)) - m)
    x1 = min(base.width, int(max(p[0] for p in pts)) + m)
    y1 = min(base.height, int(max(p[1] for p in pts)) + m)
    cw, ch = x1 - x0, y1 - y0
    s = min(1.0, 300 / cw)
    tw, th = round(cw * s), round(ch * s)
    cmap = {"sho": (255, 255, 255), "elb": (255, 200, 0), "wr": (0, 220, 255), "tip": (255, 60, 60)}
    n = len(track["frames"])
    rows = (n + cols - 1) // cols
    sheet = Image.new("RGB", (tw * cols, th * rows + th), (20, 20, 24))
    tip_path = [f["tip"] for f in track["frames"]]

    def draw_frame(img_draw, fr, ox, oy, width, rest=False):
        P = {j: ((fr[j][0] - x0) * s + ox, (fr[j][1] - y0) * s + oy) for j in JOINTS}
        for a, b in SEGMENTS:
            col = (255, 255, 255) if (a, b) != ("wr", "tip") else (255, 60, 60)
            if rest:
                col = (120, 255, 120)
            img_draw.line([P[a], P[b]], fill=col, width=width)
        if not rest:
            for j in JOINTS:
                r = 3 if j != "tip" else 4
                img_draw.ellipse([P[j][0] - r, P[j][1] - r, P[j][0] + r, P[j][1] + r], fill=cmap[j])

    crop = base.crop((x0, y0, x1, y1)).resize((tw, th))
    for i, fr in enumerate(track["frames"]):
        ox, oy = (i % cols) * tw, (i // cols) * th
        sheet.paste(crop, (ox, oy))
        d = ImageDraw.Draw(sheet)
        draw_frame(d, track["rest"], ox, oy, 1, rest=True)
        draw_frame(d, fr, ox, oy, 2)
        d.text((ox + 4, oy + 4), f"f{i:02d}", fill=(255, 255, 0))
    # bottom panel: full tip arc + a few ghosts
    ox, oy = 0, rows * th
    sheet.paste(crop, (ox, oy))
    d = ImageDraw.Draw(sheet)
    for i in (0, 4, 7, 9, 12):
        draw_frame(d, track["frames"][i], ox, oy, 1)
    pl = [((p[0] - x0) * s + ox, (p[1] - y0) * s + oy) for p in tip_path]
    d.line(pl, fill=(255, 200, 0), width=2)
    for i, p in enumerate(pl):
        d.ellipse([p[0] - 2, p[1] - 2, p[0] + 2, p[1] + 2], fill=(255, 60, 60))
        d.text((p[0] + 3, p[1] - 10), str(i), fill=(255, 255, 0))
    st = stats(track)
    d.text((tw + 10, oy + 10), f"{track['character']}  tip travel {st['tip_travel_from_rest_px']:.0f}px  "
           f"path {st['tip_path_px']:.0f}px  min foreshortening {st['min_foreshortening_ratio']:.2f}",
           fill=(255, 255, 255))
    d.text((tw + 10, oy + 26), "white=chain, red=held item, green=rest pose, yellow=tip path (frame numbers)",
           fill=(200, 200, 200))
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("tracks", nargs="+", type=Path)
    ap.add_argument("--max-tip-speed", type=float, default=MAX_TIP_SPEED)
    ap.add_argument("--strip", type=Path, help="write a contact strip PNG (single track only)")
    ap.add_argument("--still", help="background image override for --strip")
    ap.add_argument("--root", type=Path, default=Path.cwd(), help="repo root for default stills")
    a = ap.parse_args(argv)
    bad = 0
    for p in a.tracks:
        t = load(p)
        errs = check(t, a.max_tip_speed)
        if errs:
            bad += 1
            print(f"FAIL {p}")
            for e in errs:
                print("  -", e)
            if a.strip and t.get("frames") and len(t["frames"]) == 16:
                strip(t, a.strip, a.root, a.still)
            continue
        st = stats(t)
        print(f"ok {p.name}: " + json.dumps({k: (round(v, 2) if isinstance(v, float) else v)
                                              for k, v in st.items() if k != "min_ratio_by_segment"}))
        if a.strip:
            strip(t, a.strip, a.root, a.still)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
