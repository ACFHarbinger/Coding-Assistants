#!/usr/bin/env python3
"""Draw OpenPose-style skeleton maps for the SDXL OpenPose ControlNet (RP-35).

Procedural, so no OpenPose body-model preprocessor weights are needed. The 18
keypoints follow the COCO-18 order and the standard OpenPose limb colours.
Requires Pillow (run with: uv run --no-project --with pillow python pose_maps.py OUT_DIR).
Maps are 832x1344, the base render size.
"""

import sys
from pathlib import Path

from PIL import Image, ImageDraw

W, H = 832, 1344
COLORS = [
    (255, 0, 0),
    (255, 85, 0),
    (255, 170, 0),
    (255, 255, 0),
    (170, 255, 0),
    (85, 255, 0),
    (0, 255, 0),
    (0, 255, 85),
    (0, 255, 170),
    (0, 255, 255),
    (0, 170, 255),
    (0, 85, 255),
    (0, 0, 255),
    (85, 0, 255),
    (170, 0, 255),
    (255, 0, 255),
    (255, 0, 170),
    (255, 0, 85),
]
LIMBS = [
    (1, 2),
    (1, 5),
    (2, 3),
    (3, 4),
    (5, 6),
    (6, 7),
    (1, 8),
    (8, 9),
    (9, 10),
    (1, 11),
    (11, 12),
    (12, 13),
    (1, 0),
    (0, 14),
    (14, 16),
    (0, 15),
    (15, 17),
]
# index: 0 nose,1 neck,2 Rsho,3 Relb,4 Rwri,5 Lsho,6 Lelb,7 Lwri,8 Rhip,9 Rkne,10 Rank,
# 11 Lhip,12 Lkne,13 Lank,14 Reye,15 Leye,16 Rear,17 Lear. R/L are the character's sides
# (R appears on the viewer's left).
BASE = {
    0: (416, 215),
    1: (416, 320),
    2: (336, 330),
    5: (496, 330),
    8: (366, 720),
    11: (466, 720),
    14: (396, 195),
    15: (436, 195),
    16: (368, 212),
    17: (464, 212),
}
LEGS_STAND = {9: (362, 960), 10: (352, 1200), 12: (472, 960), 13: (486, 1200)}
LEGS_CLOSE = {9: (385, 960), 10: (392, 1200), 12: (447, 960), 13: (440, 1200)}
C2_BASE = {
    0: (416, 215),
    1: (450, 296),
    2: (357, 327),
    3: (288, 446),
    4: (265, 327),
    5: (534, 327),
    8: (418, 604),
    9: (242, 473),
    10: (199, 815),
    11: (518, 604),
    12: (707, 623),
    13: (449, 888),
    14: (395, 202),
    15: (441, 192),
    16: (372, 227),
    17: (476, 200),
}
C3_BASE = {
    0: (413, 217),
    1: (446, 282),
    2: (355, 321),
    3: (220, 460),
    4: (259, 356),
    5: (537, 312),
    8: (424, 538),
    9: (250, 638),
    10: (468, 903),
    11: (546, 534),
    12: (811, 503),
    13: (737, 847),
    14: (389, 199),
    15: (436, 193),
    16: (357, 208),
    17: (468, 199),
}
POSES = {
    # guarded poses (Character 1 neutral/flustered tests)
    "crossed": {**LEGS_CLOSE, 3: (395, 500), 4: (520, 470), 6: (440, 500), 7: (330, 470)},
    "capbrim": {**LEGS_CLOSE, 3: (284, 330), 4: (352, 168), 6: (520, 500), 7: (430, 570)},
    "attention": {**LEGS_CLOSE, 3: (330, 520), 4: (395, 690), 6: (502, 520), 7: (437, 690)},
    "holdarm": {**LEGS_CLOSE, 3: (330, 500), 4: (382, 650), 6: (470, 520), 7: (352, 470)},
    "hip": {**LEGS_STAND, 3: (285, 500), 4: (348, 700), 6: (535, 520), 7: (548, 710)},
    "hair": {**LEGS_STAND, 3: (300, 510), 4: (296, 690), 6: (548, 330), 7: (480, 168)},
    "armsout": {**LEGS_STAND, 3: (255, 450), 4: (180, 570), 6: (578, 450), 7: (652, 570)},
    "stride": {
        9: (352, 950),
        10: (292, 1195),
        12: (486, 925),
        13: (566, 1130),
        3: (300, 520),
        4: (330, 700),
        6: (530, 520),
        7: (500, 700),
    },
    "behindback": {**LEGS_STAND, 3: (318, 520), 4: (392, 690), 6: (514, 520), 7: (440, 690)},
    "lhip": {**LEGS_STAND, 3: (295, 515), 4: (268, 650), 6: (555, 500), 7: (488, 685)},
    "salute": {**LEGS_STAND, 3: (262, 410), 4: (336, 225), 6: (535, 520), 7: (548, 710)},
    "palm": {**LEGS_STAND, 3: (285, 485), 4: (225, 535), 6: (535, 520), 7: (548, 710)},
    "c2_face": {**C2_BASE, 6: (603, 395), 7: (465, 246)},
    "c2_thigh": {**C2_BASE, 6: (638, 462), 7: (612, 612)},
    "c3_bed": {**C3_BASE, 6: (677, 412), 7: (755, 469)},
    "c3_face": {**C3_BASE, 6: (646, 295), 7: (485, 243)},
    "c3_pillow": {**C3_BASE, 6: (675, 315), 7: (635, 180)},
}


def draw(points, path):
    img = Image.new("RGB", (W, H), (0, 0, 0))
    dr = ImageDraw.Draw(img)
    for i, (a, b) in enumerate(LIMBS):
        pa, pb = points[a], points[b]
        dr.line([pa, pb], fill=tuple(int(c * 0.6) for c in COLORS[i]), width=9)
    for i, p in points.items():
        dr.ellipse([p[0] - 5, p[1] - 5, p[0] + 5, p[1] + 5], fill=COLORS[i])
    img.save(path)


def main(out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for name, extra in POSES.items():
        pts = {**BASE, **extra}
        assert len(pts) == 18, name
        draw(pts, out / f"pose_{name}.png")
        print(out / f"pose_{name}.png")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "pose_maps")
