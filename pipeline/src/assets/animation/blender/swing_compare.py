"""Compose the motion-reference strip + compare tip travel against the 2D warp keys.
  python3 swing_compare.py FRAMES_DIR TRACKS.json OUT_STRIP.png [OUT_STATS.json]
Frames are 432x576 RGBA (half of the 864x1152 still). Pillow only."""
import glob, json, math, sys
from pathlib import Path
from PIL import Image, ImageDraw

_REPO_ROOT = Path(__file__).resolve().parents[5]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))
from pipeline.src.assets import _paths  # noqa: E402
from pipeline.src.assets.effects import fx_over_idle as fx  # noqa: E402

d, tj, out = sys.argv[1], sys.argv[2], sys.argv[3]
tracks = json.load(open(tj))
still = Image.open(_paths.CONCEPTS_DIR / "cards/measured_cut-locked.jpg").convert("RGB")
still = Image.blend(still, Image.new("RGB", still.size, (37, 42, 74)), 0.6).resize((432, 576))
frames = sorted(glob.glob(d + "/f*.png"))
box = (0, 60, 330, 260)  # crop around the arm (half-res px)
k = 330 / 864 * 2  # unused placeholder
cw, ch = box[2] - box[0], box[3] - box[1]
step = 3
sel = list(range(0, 24, step))
cell = 2  # upscale
strip = Image.new("RGB", (cw * cell * 4, ch * cell * 2))
for n, i in enumerate(sel):
    im = still.copy().convert("RGBA")
    im.alpha_composite(Image.open(frames[i]).convert("RGBA"))
    dr = ImageDraw.Draw(im)
    pts = [(t["tip"][0] / 2, t["tip"][1] / 2) for t in tracks]
    dr.line(pts, fill=(242, 197, 107, 255), width=1)           # full tip arc (mustard)
    wp = [(t["wrist"][0] / 2, t["wrist"][1] / 2) for t in tracks]
    dr.line(wp, fill=(217, 140, 210, 255), width=1)            # wrist path (plum_hi)
    dr.ellipse([pts[i][0] - 3, pts[i][1] - 3, pts[i][0] + 3, pts[i][1] + 3], outline=(201, 54, 110, 255))
    dr.text((4, 4), f"f{i:02d}", fill=(255, 245, 228, 255))
    c = im.crop(box).resize((cw * cell, ch * cell), Image.LANCZOS).convert("RGB")
    strip.paste(c, ((n % 4) * cw * cell, (n // 4) * ch * cell))
strip.save(out)

# --- compare with the 2D warp (T195): tip track at 480x640 ---
elbow, wrist, tip = fx.load_arm_geometry(_paths.COMFY_DATA_DIR / "clips/motions/measured_cut-locked.joints.json", (480, 640))
warp_tip = []
for f in range(16):
    rot, dx, dy = fx.DEFAULT_ARM_WARP_KEYS.get(f, (0, 0, 0))
    warp_tip.append(fx._rotate_pt(tip, elbow, rot, dx, dy))
def path_len(p): return sum(math.dist(a, b) for a, b in zip(p, p[1:]))
def extent(p):
    xs, ys = [q[0] for q in p], [q[1] for q in p]
    return max(xs) - min(xs), max(ys) - min(ys)
s = 480 / 864
b_tip = [(t["tip"][0] * s, t["tip"][1] * s) for t in tracks]
b_wr = [(t["wrist"][0] * s, t["wrist"][1] * s) for t in tracks]
stats = {
    "warp_tip": {"path_px": round(path_len(warp_tip), 1), "extent_px": [round(v, 1) for v in extent(warp_tip)],
                 "max_from_rest_px": round(max(math.dist(q, warp_tip[0]) for q in warp_tip), 1)},
    "blender_tip": {"path_px": round(path_len(b_tip), 1), "extent_px": [round(v, 1) for v in extent(b_tip)],
                    "max_from_rest_px": round(max(math.dist(q, b_tip[0]) for q in b_tip), 1)},
    "blender_wrist": {"path_px": round(path_len(b_wr), 1), "extent_px": [round(v, 1) for v in extent(b_wr)],
                      "max_from_rest_px": round(max(math.dist(q, b_wr[0]) for q in b_wr), 1)},
}
print(json.dumps(stats, indent=1))
if len(sys.argv) > 4:
    json.dump(stats, open(sys.argv[4], "w"), indent=1)
