"""Geometric inpaint masks (harness/src/style_lab/masks.py) and their graph wiring.

No model calls: every detector here is a fake callable, so the tests are fast and offline.
The pure geometry is checked directly and through ``prepare_inpaint`` / ``prepare_region_mask``;
``graph.py`` is checked for accepting the new mask sources and refusing bad options.
"""

from __future__ import annotations

import copy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from harness.src.style_lab import graph, masks  # noqa: E402

try:
    import numpy as np
    from PIL import Image
except ImportError:  # pragma: no cover - the lab venv has both
    np = None
    Image = None

IMAGE_SHAPE = (688, 1216)          # (height, width), the dev5 renders
FACE_BOX = (100, 80, 300, 320)     # face box used by the fakes
FACE_DETECTION = [(FACE_BOX, "face", 0.9)]

DEFAULTS = {"ckpt": "ckpt_a.safetensors", "loras": [], "width": 832, "height": 1216, "steps": 28,
            "cfg": 5.0, "sampler": "euler_ancestral", "scheduler": "normal", "seeds": [101]}
SHOT = {"positive": "p a", "negative": "n a", "ipadapter_ref": "ref_a.png", "ipadapter_weight": 0.45}


def fake_faces(detections=FACE_DETECTION):
    return lambda im_rgb: list(detections)


def fake_persons(persons):
    return lambda im_rgb: persons


def pose_person(wrist_right=(300, 400, 0.95), wrist_left=(700, 500, 0.85)):
    points = np.zeros((18, 3), dtype=float)
    points[:, 0] = np.linspace(200, 800, 18)
    points[:, 1] = np.linspace(100, 600, 18)
    points[:, 2] = 1.0
    points[4] = wrist_right
    points[7] = wrist_left
    return points


def collar_step(source="geom_collar", **mask_options):
    mask = {"source": source, **mask_options}
    return graph.post_list({"post": [{"type": "inpaint", "mask": mask, "positive": "collar"}]})[0]


def inpaint_graph(mask: dict, **kwargs) -> dict:
    defaults = copy.deepcopy(DEFAULTS)
    shot = copy.deepcopy(SHOT)
    shot["post"] = [{"type": "inpaint", "mask": mask, "positive": "collar"}]
    return graph.build_graph(defaults, shot, 101, "run_s101", **kwargs)


@unittest.skipUnless(np is not None and Image is not None, "numpy/Pillow not installed")
class CollarGeometryTests(unittest.TestCase):
    def test_collar_mask_is_built_from_the_face_box(self):
        mask = masks.collar_mask_from_face_bbox(IMAGE_SHAPE, FACE_BOX)
        self.assertEqual(mask.shape, IMAGE_SHAPE)
        self.assertEqual(mask.dtype, np.uint8)
        # width_scale 1.5 -> 300 px wide centred on x=200; overlap 0.08 / depth 0.45 -> y 301..428
        self.assertEqual(mask[301:428, 50:350].min(), 255)
        self.assertEqual(int((mask > 0).sum()), 127 * 300)
        self.assertEqual(mask[350, 200], 255)
        self.assertEqual(mask[300, 200], 0)   # just above the band
        self.assertEqual(mask[430, 200], 0)   # just below it
        self.assertEqual(mask[350, 20], 0)    # beside it

    def test_collar_options_move_and_widen_the_band(self):
        narrow = masks.collar_mask_from_face_bbox(IMAGE_SHAPE, FACE_BOX, width_scale=1.0)
        wide = masks.collar_mask_from_face_bbox(IMAGE_SHAPE, FACE_BOX, width_scale=2.0)
        self.assertLess(int((narrow > 0).sum()), int((wide > 0).sum()))
        shallow = masks.collar_mask_from_face_bbox(IMAGE_SHAPE, FACE_BOX, depth=0.1)
        deep = masks.collar_mask_from_face_bbox(IMAGE_SHAPE, FACE_BOX, depth=0.9)
        self.assertLess(int((shallow > 0).sum()), int((deep > 0).sum()))
        self.assertEqual(masks.collar_mask_from_face_bbox(IMAGE_SHAPE, FACE_BOX, overlap=0.0)[300, 200], 0)

    def test_collar_mask_clamps_to_the_image(self):
        mask = masks.collar_mask_from_face_bbox(IMAGE_SHAPE, (0, 0, 400, 300), width_scale=2.0, depth=2.0)
        self.assertEqual(mask.shape, IMAGE_SHAPE)
        self.assertTrue(mask.any())
        self.assertEqual(mask[300, 0], 255)   # left edge, clamped, no crash
        self.assertEqual(mask[687, 500], 255)  # bottom edge, clamped

    def test_empty_face_boxes_give_empty_masks(self):
        for bbox in (None, (10, 10, 10, 20), (300, 80, 100, 320), ("x", 1, 2, 3)):
            with self.subTest(bbox=bbox):
                self.assertFalse(masks.collar_mask_from_face_bbox(IMAGE_SHAPE, bbox).any())


@unittest.skipUnless(np is not None and Image is not None, "numpy/Pillow not installed")
class WristGeometryTests(unittest.TestCase):
    def test_wrist_mask_discs(self):
        mask = masks.wrist_masks_from_keypoints(
            IMAGE_SHAPE, [(200, 300, 0.9), (1000, 600, 0.8), (0, 0, 0.1), (1216, 688, 0.9)])
        self.assertEqual(mask.shape, IMAGE_SHAPE)
        self.assertEqual(mask[300, 200], 255)
        self.assertEqual(mask[600, 1000], 255)
        self.assertEqual(mask[0, 0], 0)        # below min_confidence
        self.assertEqual(mask[500, 500], 0)    # between the discs
        count = int((mask > 0).sum())
        self.assertGreater(count, 6000)        # two discs of radius 34 px
        self.assertLess(count, 8000)

    def test_wrist_radius_and_confidence(self):
        small = masks.wrist_masks_from_keypoints(IMAGE_SHAPE, [(200, 300, 0.9)], radius=0.02)
        big = masks.wrist_masks_from_keypoints(IMAGE_SHAPE, [(200, 300, 0.9)], radius=0.08)
        self.assertLess(int((small > 0).sum()), int((big > 0).sum()))
        self.assertFalse(masks.wrist_masks_from_keypoints(IMAGE_SHAPE, [(200, 300, 0.1)]).any())

    def test_no_keypoints_gives_empty_mask(self):
        for keypoints in (None, [], np.zeros((0, 3)), np.array([])):
            with self.subTest(keypoints=repr(keypoints)):
                self.assertFalse(masks.wrist_masks_from_keypoints(IMAGE_SHAPE, keypoints).any())


@unittest.skipUnless(np is not None and Image is not None, "numpy/Pillow not installed")
class DetectGeomMasksTests(unittest.TestCase):
    def setUp(self):
        self.im_rgb = np.full((*IMAGE_SHAPE, 3), 128, dtype=np.uint8)

    def test_collar_uses_the_most_confident_face(self):
        detections = [((500, 400, 700, 600), "face", 0.4), FACE_DETECTION[0]]
        raw, info = masks.detect_geom_masks(self.im_rgb, {"source": "geom_collar"},
                                            face_detector=fake_faces(detections))
        expected = masks.collar_mask_from_face_bbox(IMAGE_SHAPE, FACE_BOX)
        np.testing.assert_array_equal(raw, expected)
        self.assertEqual(info["bbox"], FACE_BOX)
        self.assertEqual(info["detected"], 2)

    def test_collar_accepts_plain_detection_shapes(self):
        expected = masks.collar_mask_from_face_bbox(IMAGE_SHAPE, FACE_BOX)
        for detections in ([{"bbox": FACE_BOX, "score": 0.9}], [(FACE_BOX, 0.9)], [FACE_BOX]):
            with self.subTest(detections=detections):
                raw, info = masks.detect_geom_masks(
                    self.im_rgb, {"source": "geom_collar"}, face_detector=fake_faces(detections))
                np.testing.assert_array_equal(raw, expected)
                self.assertEqual(info["bbox"], FACE_BOX)

    def test_collar_with_no_face_gives_empty_mask(self):
        raw, info = masks.detect_geom_masks(self.im_rgb, {"source": "geom_collar"},
                                            face_detector=fake_faces([]))
        self.assertFalse(raw.any())
        self.assertEqual(info["detected"], 0)
        self.assertIsNone(info["bbox"])

    def test_wrist_takes_the_main_person_and_the_op18_wrists(self):
        nobody = np.zeros((18, 3), dtype=float)
        raw, info = masks.detect_geom_masks(
            self.im_rgb, {"source": "geom_wrist"}, pose_detector=fake_persons([nobody, pose_person()]))
        self.assertEqual(raw[400, 300], 255)
        self.assertEqual(raw[500, 700], 255)
        self.assertEqual(info["detected"], 2)
        self.assertEqual(info["keypoints"], 2)
        self.assertEqual(info["bbox"], (300, 400, 700, 500))

    def test_wrist_accepts_a_bare_wrist_list(self):
        raw, _ = masks.detect_geom_masks(
            self.im_rgb, {"source": "geom_wrist"}, pose_detector=fake_persons([[(300, 400, 0.9)]]))
        self.assertEqual(raw[400, 300], 255)
        self.assertEqual(int((raw > 0).sum()), int((masks.wrist_masks_from_keypoints(
            IMAGE_SHAPE, [(300, 400, 0.9)]) > 0).sum()))

    def test_wrist_with_no_person_gives_empty_mask(self):
        raw, info = masks.detect_geom_masks(self.im_rgb, {"source": "geom_wrist"},
                                            pose_detector=fake_persons([]))
        self.assertFalse(raw.any())
        self.assertEqual(info["detected"], 0)
        self.assertIsNone(info["bbox"])

    def test_unknown_source_is_refused(self):
        for source in ("auto_bib", "geom_elbow", None):
            with self.subTest(source=source):
                with self.assertRaises(ValueError):
                    masks.detect_geom_masks(self.im_rgb, {"source": source})

    def test_missing_imgutils_names_the_dependency(self):
        missing = {"imgutils": None, "imgutils.detect": None,
                   "imgutils.pose": None, "imgutils.pose.dwpose": None}
        with patch.dict(sys.modules, missing):
            for source, message in (("geom_collar", "imgutils"),
                                    ("geom_wrist", "imgutils")):
                with self.subTest(source=source):
                    with self.assertRaises(masks.DetectorUnavailable) as ctx:
                        masks.detect_geom_masks(self.im_rgb, {"source": source})
                    self.assertIn(message, str(ctx.exception))
                    self.assertIn(source, str(ctx.exception))


@unittest.skipUnless(np is not None and Image is not None, "numpy/Pillow not installed")
class PrepareTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)
        self.image = np.full((*IMAGE_SHAPE, 3), 128, dtype=np.uint8)
        self.image[0:64, :] = (200, 80, 70)   # a marker band to check the init is untouched
        self.src = self.dir / "in.png"
        Image.fromarray(self.image).save(self.src)

    def read_mask(self, name="mask.png"):
        return np.array(Image.open(self.dir / name).convert("L"))

    def test_prepare_inpaint_geom_collar(self):
        step = collar_step(dilate=9, blur=0.0)
        report = masks.prepare_inpaint(step, self.src, self.dir / "mask.png", self.dir / "init.png",
                                       face_detector=fake_faces())
        mask = self.read_mask()
        self.assertEqual(mask.shape, IMAGE_SHAPE)
        self.assertEqual(report["bbox"], FACE_BOX)
        self.assertEqual(mask[350, 200], 255)
        self.assertEqual(report["mask_pct"], round(100.0 * float((mask > 0).mean()), 3))
        init = np.array(Image.open(self.dir / "init.png").convert("RGB"))
        np.testing.assert_array_equal(init, self.image)   # no prefill: init is the input

    def test_dilation_and_blur_grow_the_soft_mask(self):
        tight = masks.prepare_inpaint(collar_step(dilate=3, blur=0.0), self.src,
                                      self.dir / "tight.png", self.dir / "tight_init.png",
                                      face_detector=fake_faces())
        loose = masks.prepare_inpaint(collar_step(dilate=21, blur=0.0), self.src,
                                      self.dir / "loose.png", self.dir / "loose_init.png",
                                      face_detector=fake_faces())
        blurred = masks.prepare_inpaint(collar_step(dilate=3, blur=9.0), self.src,
                                        self.dir / "blur.png", self.dir / "blur_init.png",
                                        face_detector=fake_faces())
        self.assertGreater(loose["mask_pct"], tight["mask_pct"])
        self.assertGreater(int((self.read_mask("blur.png") > 0).sum()),
                           int((self.read_mask("tight.png") > 0).sum()))

    def test_prepare_inpaint_geom_wrist(self):
        step = graph.post_list({"post": [{"type": "inpaint", "mask": {"source": "geom_wrist", "dilate": 7},
                                          "positive": "wrist"}]})[0]
        report = masks.prepare_inpaint(step, self.src, self.dir / "mask.png", self.dir / "init.png",
                                       pose_detector=fake_persons([pose_person()]))
        mask = self.read_mask()
        self.assertEqual(report["bbox"], (300, 400, 700, 500))
        self.assertEqual(mask[400, 300], 255)
        self.assertEqual(mask[500, 700], 255)
        self.assertGreater(report["mask_pct"], 0.0)

    def test_prepare_inpaint_empty_detection_writes_an_empty_mask(self):
        report = masks.prepare_inpaint(collar_step(dilate=9), self.src, self.dir / "mask.png",
                                       self.dir / "init.png", face_detector=fake_faces([]))
        self.assertFalse(self.read_mask().any())
        self.assertEqual(report["mask_pct"], 0.0)
        self.assertIsNone(report["bbox"])

    def test_prepare_inpaint_geom_with_prefill(self):
        step = graph.post_list({"post": [{"type": "inpaint", "mask": {"source": "geom_collar"},
                                          "prefill": [10, 20, 30], "positive": "collar"}]})[0]
        masks.prepare_inpaint(step, self.src, self.dir / "mask.png", self.dir / "init.png",
                              face_detector=fake_faces())
        init = np.array(Image.open(self.dir / "init.png").convert("RGB"))
        self.assertFalse((init[350, 200] == self.image[350, 200]).all())  # pre-filled inside the mask

    def test_prepare_inpaint_detects_on_the_base_size(self):
        big = np.array(Image.fromarray(self.image).resize((2432, 1376), Image.NEAREST))
        src = self.dir / "big.png"
        Image.fromarray(big).save(src)
        step = collar_step(dilate=9)
        report = masks.prepare_inpaint(step, src, self.dir / "mask.png", self.dir / "init.png",
                                       base_size=(1216, 688), face_detector=fake_faces())
        mask = self.read_mask()
        self.assertEqual(mask.shape, (1376, 2432))
        self.assertGreater(report["mask_pct"], 0.0)
        self.assertEqual(report["bbox"], FACE_BOX)   # bbox stays in detection coordinates

    def test_prepare_inpaint_missing_detector_raises(self):
        missing = {"imgutils": None, "imgutils.detect": None,
                   "imgutils.pose": None, "imgutils.pose.dwpose": None}
        with patch.dict(sys.modules, missing):
            with self.assertRaises(masks.DetectorUnavailable):
                masks.prepare_inpaint(collar_step(), self.src, self.dir / "mask.png",
                                      self.dir / "init.png")

    def test_prepare_region_mask_supports_both_geom_sources(self):
        for source, detector in (("geom_collar", {"face_detector": fake_faces()}),
                                 ("geom_wrist", {"pose_detector": fake_persons([pose_person()])})):
            with self.subTest(source=source):
                spec = {"source": source, "dilate": 7, "blur": 1.0}
                report = masks.prepare_region_mask(spec, self.src, self.dir / "region.png", **detector)
                mask = self.read_mask("region.png")
                self.assertEqual(mask.shape, IMAGE_SHAPE)
                self.assertGreater(report["mask_pct"], 0.0)
                self.assertIsNotNone(report["bbox"])

    def test_prepare_region_mask_refuses_other_sources(self):
        with self.assertRaises(ValueError):
            masks.prepare_region_mask({"source": "file"}, self.src, self.dir / "region.png")


class GraphWiringTests(unittest.TestCase):
    def test_graph_accepts_both_geom_sources(self):
        for source in ("geom_collar", "geom_wrist"):
            with self.subTest(source=source):
                step = collar_step(source)
                self.assertEqual(step["mask"]["source"], source)
                self.assertTrue(graph.needs_pixels(step))
                defaults = copy.deepcopy(DEFAULTS)
                shot = copy.deepcopy(SHOT)
                shot["post"] = [{"type": "inpaint", "mask": {"source": source}, "positive": "collar"}]
                eff = graph.resolve(defaults, shot, 101)
                self.assertEqual(graph.segments(eff), [(0, 0), (0, 1)])

    def test_geom_mask_defaults_are_merged(self):
        collar = collar_step()
        self.assertEqual(collar["mask"]["dilate"], 15)
        self.assertEqual(collar["mask"]["width_scale"], 1.5)
        wrist = collar_step("geom_wrist")
        self.assertEqual(wrist["mask"]["radius"], 0.05)
        self.assertEqual(wrist["mask"]["min_confidence"], 0.3)

    def test_base_geom_mask_shorthand(self):
        step = graph.post_list({"post": [{"type": "inpaint", "mask": "geom_collar", "positive": "c"}]})[0]
        self.assertEqual(step["mask"]["source"], "geom_collar")

    def test_geom_mask_graph_builds_its_second_segment(self):
        shot = copy.deepcopy(SHOT)
        shot["post"] = [{"type": "inpaint", "mask": {"source": "geom_collar"}, "positive": "collar"}]
        wf = graph.build_graph(copy.deepcopy(DEFAULTS), shot, 101, "run_s101", segment=1,
                               source_image="run_s101_in1.png",
                               pixel_inputs={"init": "run_s101_init1.png", "mask": "run_s101_mask1.png"})
        self.assertEqual(graph.check_links(wf), [])
        self.assertEqual(wf["102"]["class_type"], "LoadImage")
        self.assertEqual(wf["102"]["inputs"]["image"], "run_s101_mask1.png")
        self.assertEqual(wf["112"]["class_type"], "ImageCompositeMasked")
        self.assertNotIn("EmptyLatentImage", [n["class_type"] for n in wf.values()])

    def test_unknown_geom_options_are_refused(self):
        for mask in ({"source": "geom_collar", "roii": [1, 2, 3, 4]},
                     {"source": "geom_wrist", "radiu": 0.1},
                     {"source": "geom_collar", "dilate": 8},         # must be odd
                     {"source": "geom_collar", "dilate": 0},
                     {"source": "geom_collar", "width_scale": -1},
                     {"source": "geom_collar", "depth": "deep"},
                     {"source": "geom_wrist", "radius": 2.0},
                     {"source": "geom_wrist", "min_confidence": 2.0}):
            with self.subTest(mask=mask):
                with self.assertRaises(graph.ConfigError):
                    graph.post_list({"post": [{"type": "inpaint", "mask": mask, "positive": "c"}]})

    def test_median_red_prefill_needs_an_auto_mask(self):
        for source in ("geom_collar", "geom_wrist", "file"):
            mask = {"source": source}
            if source == "file":
                mask["file"] = "m.png"
            with self.subTest(source=source):
                with self.assertRaises(graph.ConfigError):
                    graph.post_list({"post": [{"type": "inpaint", "mask": mask,
                                              "prefill": "median_red", "positive": "c"}]})


if __name__ == "__main__":
    unittest.main()
