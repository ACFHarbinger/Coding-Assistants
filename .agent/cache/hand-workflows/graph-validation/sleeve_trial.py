"""Prepare a hand-free working crop and a matched seeded OpenPose trial."""
import json
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent
INPUT = ROOT.parent / "runtime" / "input"
original = cv2.imread(str(INPUT / "compare-original.png"))
prior_mask = cv2.imread(str(INPUT / "compare-mask.png"), cv2.IMREAD_UNCHANGED)

# Trace the painted silhouette, stopping across the forearm below the wrist.
outline = np.array([
    (248, 419), (267, 412), (324, 463), (335, 471), (331, 448),
    (252, 359), (246, 339), (258, 330), (282, 339), (355, 402),
    (357, 388), (333, 357), (269, 300), (260, 279), (272, 264),
    (298, 278), (391, 367), (372, 313), (304, 255), (294, 232),
    (307, 214), (327, 215), (405, 275), (422, 319), (430, 346),
    (426, 296), (399, 219), (397, 198), (411, 184), (433, 195),
    (474, 290), (486, 382), (478, 554), (488, 572), (516, 593),
    (472, 660), (405, 634), (344, 593), (317, 563), (303, 527),
    (249, 453), (240, 431),
], dtype=np.int32)
removal = np.zeros(original.shape[:2], dtype=np.uint8)
cv2.fillPoly(removal, [outline], 255)
# Close gaps between traced fingers so no warm fragments seed the fill.
removal = cv2.morphologyEx(removal, cv2.MORPH_CLOSE,
                           cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (77, 77)))
removal = cv2.dilate(removal, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11)))
# A small feather avoids introducing a high-contrast tracing edge.
filled = cv2.inpaint(original, removal, 7, cv2.INPAINT_TELEA)
alpha = cv2.GaussianBlur(removal, (0, 0), 2).astype(np.float32)[..., None] / 255
plate = np.rint(original * (1 - alpha) + filled * alpha).astype(np.uint8)
cv2.imwrite(str(INPUT / "sleeve-trial-plate.png"), plate)

# Keep the previous target pose area and cover every erased pixel.
expanded = cv2.dilate(removal, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17)))
new_area = cv2.GaussianBlur(expanded, (0, 0), 4)
edit = np.maximum(255 - prior_mask[..., 3], new_area)
mask = np.zeros((*edit.shape, 4), dtype=np.uint8)
mask[..., 3] = 255 - edit
cv2.imwrite(str(INPUT / "sleeve-trial-mask.png"), mask)

graph = json.loads((ROOT / "openpose.json").read_text())
graph["2"]["inputs"]["image"] = "sleeve-trial-plate.png"
graph["3"]["inputs"]["image"] = "sleeve-trial-mask.png"
graph["13"]["inputs"]["filename_prefix"] = "trial-openpose-sleeve"
(ROOT / "openpose-sleeve.json").write_text(json.dumps(graph, indent=2) + "\n")
