"""character_lock.v1 compiles through run_batch and wires its stages as documented."""

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.src.assets.images import run_batch  # noqa: E402


def _prompt(**extra):
    prompt = {
        "asset_id": "test.lock",
        "workflow": "character_lock.v1",
        "seed": 7,
        "sampler": "euler_ancestral",
        "scheduler": "normal",
        "steps": 30,
        "cfg": 3.0,
        "denoise": 0.5,
        "width": 864,
        "height": 1152,
        "ship_width": 1296,
        "ship_height": 1728,
        "target": "art/unused.png",
        "positive": "1girl, solo",
        "init_image": "lock.png",
    }
    prompt.update(extra)
    return prompt


def _build(prompt):
    ctx = run_batch.Context()
    run_batch.validate_prompt(ctx, prompt)
    graph = run_batch.build_graph(ctx, prompt) if not ctx.errors else {}
    return ctx, graph


class CharacterLockWorkflowTests(unittest.TestCase):
    def test_default_stages_compile(self):
        ctx, graph = _build(_prompt())
        self.assertEqual(ctx.errors, [])
        sample = graph["sample.sample"]["inputs"]
        self.assertEqual(sample["latent_image"], ["color_init.encode", 0])
        self.assertEqual(sample["positive"], ["controlnet.pos_apply", 0])
        self.assertEqual(sample["denoise"], 0.5)
        self.assertEqual(graph["color_init.shrink"]["inputs"]["scale_by"], 1.0)
        self.assertEqual(graph["refine.resample"]["inputs"]["denoise"], 0.3)
        self.assertEqual(graph["base.pos"]["inputs"]["clip"], ["base.clipskip", 0])
        self.assertEqual(graph["controlnet.canny"]["inputs"]["image"], ["lock.fit", 0])
        self.assertEqual(graph["color_init.shrink"]["inputs"]["image"], ["lock.fit", 0])
        self.assertFalse(any(key.startswith("free_face.") for key in graph))

    def test_face_pass_gets_text_conditioning_not_the_edge_guidance(self):
        _, graph = _build(_prompt())
        detail = graph["face_detail.detail"]["inputs"]
        self.assertEqual(detail["positive"], ["base.face_pos", 0])
        self.assertEqual(detail["negative"], ["base.neg", 0])

    def test_refine_reapplies_edges_at_ship_size_before_the_face_pass(self):
        _, graph = _build(_prompt(refine_denoise=0.3, face_denoise=0.6, color_init_scale=0.0625))
        self.assertEqual(graph["refine.fit"]["inputs"]["width"], 1296)
        self.assertEqual(graph["refine.up"]["inputs"]["height"], 1728)
        resample = graph["refine.resample"]["inputs"]
        self.assertEqual(resample["positive"], ["refine.pos_apply", 0])
        self.assertEqual(resample["denoise"], 0.3)
        self.assertEqual(graph["refine.pos_apply"]["inputs"]["conditioning"], ["base.pos", 0])
        self.assertEqual(graph["decode.decode"]["inputs"]["samples"], ["refine.resample", 0])
        self.assertEqual(graph["face_detail.detail"]["inputs"]["denoise"], 0.6)
        self.assertEqual(graph["color_init.shrink"]["inputs"]["scale_by"], 0.0625)

    def test_stages_off_fall_back_to_plain_text_to_image(self):
        stages = {
            "lock": False,
            "color_init": False,
            "controlnet": False,
            "refine": False,
            "face_detail": False,
            "ink": False,
            "color_match": False,
        }
        ctx, graph = _build(_prompt(stages=stages, denoise=1.0, init_image=""))
        self.assertEqual(ctx.errors, [])
        sample = graph["sample.sample"]["inputs"]
        self.assertEqual(sample["latent_image"], ["base.latent", 0])
        self.assertEqual(sample["positive"], ["base.pos", 0])
        self.assertFalse(
            any(
                key.startswith(
                    (
                        "lock.",
                        "color_init.",
                        "controlnet.",
                        "refine.",
                        "face_detail.",
                        "ink.",
                        "color_match.",
                    )
                )
                for key in graph
            )
        )

    def test_free_face_feeds_the_start_image_and_both_edge_passes(self):
        ctx, graph = _build(_prompt(stages={"free_face": True}, face_denoise=0.6))
        self.assertEqual(ctx.errors, [])
        freed = ["free_face.freed", 0]
        self.assertEqual(graph["free_face.box"]["inputs"]["image"], ["lock.fit", 0])
        self.assertEqual(graph["free_face.freed"]["inputs"]["destination"], ["lock.fit", 0])
        self.assertEqual(graph["color_init.shrink"]["inputs"]["image"], freed)
        self.assertEqual(graph["controlnet.canny"]["inputs"]["image"], freed)
        self.assertEqual(graph["refine.fit"]["inputs"]["image"], freed)

    def test_ink_takes_the_lock_lines_and_runs_before_the_face_pass(self):
        _, graph = _build(_prompt(ink_strength=0.7))
        self.assertEqual(graph["ink.fit"]["inputs"]["image"], ["lock.fit", 0])
        self.assertEqual(graph["ink.fit"]["inputs"]["width"], 1296)
        self.assertEqual(graph["ink.hat"]["inputs"]["operation"], "bottom_hat")
        blend = graph["ink.blend"]["inputs"]
        self.assertEqual(blend["image1"], ["decode.decode", 0])
        self.assertEqual(blend["blend_mode"], "multiply")
        self.assertEqual(blend["blend_factor"], 0.7)
        self.assertEqual(graph["face_detail.detail"]["inputs"]["image"], ["ink.blend", 0])

    def test_colour_match_is_the_last_step_before_ship(self):
        _, graph = _build(_prompt())
        match = graph["color_match.match"]["inputs"]
        self.assertEqual(match["image_target"], ["face_detail.kept", 0])
        self.assertEqual(match["image_ref"], ["lock.fit", 0])
        self.assertEqual(match["method"], "mkl_lab")
        self.assertEqual(graph["ship.scale"]["inputs"]["image"], ["color_match.match", 0])
        _, graph = _build(_prompt(stages={"free_face": True}))
        self.assertEqual(graph["color_match.match"]["inputs"]["image_ref"], ["free_face.freed", 0])

    def test_image_stages_need_the_lock_and_its_image(self):
        ctx, _ = _build(_prompt(init_image=""))
        self.assertIn("test.lock: lock stage on without init_image", ctx.errors)
        ctx, _ = _build(_prompt(stages={"lock": False}))
        self.assertIn("test.lock: controlnet stage needs the lock stage", ctx.errors)

    def test_repose_repaints_one_area_and_becomes_the_lock(self):
        ctx, graph = _build(
            _prompt(stages={"repose": True}, pose_image="pose.png", pose_mask="area.png")
        )
        self.assertEqual(ctx.errors, [])
        reposed = ["repose.reposed", 0]
        self.assertEqual(graph["repose.limit"]["inputs"]["mask"], ["repose.soft", 0])
        self.assertEqual(graph["repose.sample"]["inputs"]["denoise"], 0.9)
        self.assertEqual(
            graph["repose.pos_apply"]["inputs"]["conditioning"], ["base.repose_pos", 0]
        )
        self.assertEqual(
            graph["base.repose_pos"]["inputs"]["text"], graph["base.pos"]["inputs"]["text"]
        )
        self.assertEqual(graph["repose.reposed"]["inputs"]["destination"], ["lock.fit", 0])
        for node in ("controlnet.canny", "color_match.match"):
            self.assertIn(reposed, graph[node]["inputs"].values())

    def test_repose_text_can_leave_out_tags_that_belong_elsewhere(self):
        _, graph = _build(
            _prompt(
                stages={"repose": True},
                pose_image="pose.png",
                pose_mask="area.png",
                positive="1girl, red_gloves, holding_candle",
                repose_positive="1girl, bare_hand",
            )
        )
        repose_text = graph["base.repose_pos"]["inputs"]["text"]
        self.assertTrue(repose_text.endswith("1girl, bare_hand"))
        self.assertNotIn("red_gloves", repose_text)
        self.assertIn("red_gloves", graph["base.pos"]["inputs"]["text"])

    def test_repose_needs_a_pose_and_an_area(self):
        ctx, _ = _build(_prompt(stages={"repose": True}, pose_image="pose.png"))
        self.assertIn("test.lock: repose stage on without pose_image and pose_mask", ctx.errors)

    def test_face_text_defaults_to_the_full_positive(self):
        _, graph = _build(_prompt())
        self.assertEqual(
            graph["base.face_pos"]["inputs"]["text"], graph["base.pos"]["inputs"]["text"]
        )
        _, graph = _build(_prompt(stages={"free_face": True}, face_box_grow=-8))
        self.assertEqual(graph["free_face.box"]["inputs"]["dilation"], -8)

    def test_face_top_trim_restores_rows_and_spares_them_in_free_face(self):
        _, graph = _build(_prompt(stages={"free_face": True}, face_top_trim=60))
        self.assertEqual(graph["face_detail.trim"]["inputs"]["y"], 60)
        self.assertEqual(
            graph["free_face.trim"]["inputs"]["y"], 40
        )  # 60 px at ship size, base is 2/3
        kept = graph["face_detail.kept"]["inputs"]
        self.assertEqual(kept["source"], ["face_detail.detail", 0])
        self.assertEqual(kept["destination"], graph["face_detail.detail"]["inputs"]["image"])
        self.assertEqual(
            graph["color_match.match"]["inputs"]["image_target"], ["face_detail.kept", 0]
        )

    def test_face_keep_box_limits_where_the_face_pass_is_kept(self):
        _, graph = _build(_prompt())
        self.assertEqual(graph["face_detail.keep_box"]["inputs"]["width"], 1296)
        self.assertEqual(graph["face_detail.keep_box"]["inputs"]["height"], 1728)
        _, graph = _build(_prompt(face_keep_box=[100, 50, 400, 450]))
        area = graph["face_detail.keep_area"]["inputs"]
        self.assertEqual((area["x"], area["y"]), (100, 50))
        self.assertEqual(graph["face_detail.keep_box"]["inputs"]["width"], 300)
        self.assertEqual(graph["face_detail.keep_box"]["inputs"]["height"], 400)
        self.assertEqual(graph["face_detail.soft"]["inputs"]["mask"], ["face_detail.limit", 0])

    def test_lock_paste_puts_the_lock_back_over_a_box_before_the_ink(self):
        _, graph = _build(_prompt())
        self.assertFalse(any(key.startswith("lock_paste.") for key in graph))
        ctx, graph = _build(_prompt(stages={"lock_paste": True}, lock_box=[1000, 400, 1700, 700]))
        self.assertEqual(ctx.errors, [])
        self.assertEqual(graph["lock_paste.fit"]["inputs"]["image"], ["lock.fit", 0])
        self.assertEqual(graph["lock_paste.fit"]["inputs"]["width"], 1296)
        area = graph["lock_paste.area"]["inputs"]
        self.assertEqual((area["x"], area["y"]), (1000, 400))
        self.assertEqual(graph["lock_paste.box"]["inputs"]["width"], 700)
        pasted = graph["lock_paste.pasted"]["inputs"]
        self.assertEqual(pasted["destination"], ["decode.decode", 0])
        self.assertEqual(graph["ink.blend"]["inputs"]["image1"], ["lock_paste.pasted", 0])

    def test_lock_box2_adds_a_second_paste_box_and_is_off_without_it(self):
        _, graph = _build(_prompt(stages={"lock_paste": True}, lock_box=[0, 0, 100, 100]))
        self.assertEqual(graph["lock_paste.box2"]["inputs"]["value"], 0.0)
        _, graph = _build(
            _prompt(
                stages={"lock_paste": True},
                lock_box=[0, 0, 100, 100],
                lock_box2=[500, 600, 900, 1000],
            )
        )
        self.assertEqual(graph["lock_paste.box2"]["inputs"]["value"], 1.0)
        self.assertEqual(graph["lock_paste.box2"]["inputs"]["width"], 400)
        self.assertEqual(graph["lock_paste.area2"]["inputs"]["x"], 500)
        self.assertEqual(graph["lock_paste.soft"]["inputs"]["mask"], ["lock_paste.area2", 0])

    def test_lock_paste_without_a_box_is_refused(self):
        ctx, _ = _build(_prompt(stages={"lock_paste": True}))
        self.assertIn("test.lock: lock_paste stage on without lock_box", ctx.errors)

    def test_free_face_smear_strength_is_a_parameter(self):
        _, graph = _build(_prompt(stages={"free_face": True}))
        self.assertEqual(graph["free_face.shrink"]["inputs"]["scale_by"], 0.0625)
        _, graph = _build(_prompt(stages={"free_face": True}, free_face_shrink=0.125))
        self.assertEqual(graph["free_face.shrink"]["inputs"]["scale_by"], 0.125)

    def test_explicit_controlnet_stage_needs_no_separate_image(self):
        ctx, _ = _build(_prompt(stages={"controlnet": True}))
        self.assertEqual(ctx.errors, [])


if __name__ == "__main__":
    unittest.main()
