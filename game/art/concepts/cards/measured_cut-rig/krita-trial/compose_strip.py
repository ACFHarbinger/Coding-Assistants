"""Compose the 4-frame hand-painted strip from the extracted Krita layers.

Frames: f1 anticipation, f2 full smear, f3 smear fading + impact, f4 burst +
sparks. Layer opacity values mirror the ones set in Krita (f3_smear 0.6,
f4_burst 0.75). Crops the swing region and upscales 1.5x.
"""
import sys
from pathlib import Path

from PIL import Image

layers_dir, src, out_dir = map(Path, sys.argv[1:4])
FRAMES = [[("f1_smear", 1)], [("f2_smear", 1)], [("f3_smear", 0.6), ("f3_burst", 1)], [("f4_burst", 0.75), ("f4_sparks", 1)]]
BOX = (0, 140, 400, 480)
base = Image.open(src).convert("RGBA")
files = {p.name.split("_", 1)[1][:-4]: p for p in layers_dir.glob("*.png")}
out_dir.mkdir(parents=True, exist_ok=True)
frames = []
for i, spec in enumerate(FRAMES, 1):
    comp = base.copy()
    for name, op in spec:
        lay = Image.open(files[name]).convert("RGBA")
        if op < 1:
            lay.putalpha(lay.getchannel("A").point(lambda v: int(v * op)))
        comp.alpha_composite(lay)
        lay.save(out_dir / f"frame{i}_{name}.png")
    comp.convert("RGB").save(out_dir / f"frame{i}_flat.png")
    frames.append(comp.crop(BOX).resize((600, 510), Image.LANCZOS))
strip = Image.new("RGB", (600 * 4, 510))
for i, f in enumerate(frames):
    strip.paste(f.convert("RGB"), (600 * i, 0))
strip.save(out_dir / "smear_impact_strip.png")
