"""Contact strip: python3 contact_strip.py OUT.png DIR [step] [cell]  (Pillow; frames on plum-navy bg)."""
import sys, glob
from PIL import Image
out, d = sys.argv[1], sys.argv[2]
step = int(sys.argv[3]) if len(sys.argv) > 3 else 3
cell = int(sys.argv[4]) if len(sys.argv) > 4 else 256
fs = sorted(glob.glob(d + "/f*.png"))[::step]
im = Image.new("RGBA", (cell * len(fs), cell), (37, 42, 74, 255))
for i, f in enumerate(fs):
    fr = Image.open(f).convert("RGBA").resize((cell, cell), Image.LANCZOS)
    im.alpha_composite(fr, (i * cell, 0))
im.convert("RGB").save(out)
