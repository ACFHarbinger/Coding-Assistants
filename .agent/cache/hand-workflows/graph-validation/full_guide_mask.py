import json
from pathlib import Path

import cv2
import numpy as np

root = Path(__file__).resolve().parent.parent
inputs = root / "runtime/input"
guide = cv2.imread(str(inputs / "painted-hand-guide.png"))
prior = cv2.imread(str(inputs / "sleeve-trial-mask.png"), cv2.IMREAD_UNCHANGED)
# The guide's flat RGB color is (225, 166, 150), in OpenCV's BGR order.
hand = np.all(guide == (150, 166, 225), axis=2).astype(np.uint8) * 255
hand = cv2.dilate(hand, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (41, 41)))
hand = cv2.GaussianBlur(hand, (0, 0), 5)
area = np.maximum(hand, 255 - prior[:, :, 3])
mask = np.zeros((*area.shape, 4), dtype=np.uint8)
mask[:, :, 3] = 255 - area
cv2.imwrite(str(inputs / "painted-hand-full-mask.png"), mask)
graph_path = root / "graph-validation/openpose-painted.json"
graph = json.loads(graph_path.read_text())
graph["3"]["inputs"]["image"] = "painted-hand-full-mask.png"
graph["13"]["inputs"]["filename_prefix"] = "trial-painted-full-mask"
(root / "graph-validation/openpose-painted-full-mask.json").write_text(
    json.dumps(graph, indent=2) + "\n"
)
print("Guide pixels covered:", int(np.count_nonzero(hand)))
