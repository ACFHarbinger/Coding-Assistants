import json
from pathlib import Path
from PIL import Image, ImageDraw

root = Path(__file__).resolve().parent.parent
plate = Image.open(root / "runtime/input/sleeve-trial-plate.png").convert("RGB")
raw = json.loads((root / "aligned-reference-landmarks.json").read_text())["points"]
points = [((x - 330) * 2, (y - 280) * 2) for x, y in raw]
draw = ImageDraw.Draw(plate)
skin = (225, 166, 150)
draw.polygon([points[i] for i in [0, 1, 2, 5, 9, 13, 17]], fill=skin)
for ids, width in [([1, 2, 3, 4], 34), ([5, 6, 7, 8], 30),
                   ([9, 10, 11, 12], 31), ([13, 14, 15, 16], 29),
                   ([17, 18, 19, 20], 27)]:
    draw.line([points[i] for i in ids], fill=skin, width=width, joint="curve")
    x, y = points[ids[-1]]
    draw.ellipse((x-width/2, y-width/2, x+width/2, y+width/2), fill=skin)
plate.save(root / "runtime/input/painted-hand-guide.png")
