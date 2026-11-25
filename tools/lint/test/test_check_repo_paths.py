"""Unit tests for tools/lint/check_repo_paths.py (Issue #177). Stdlib-only, offline."""

from __future__ import annotations

import importlib.util
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "tools" / "lint" / "check_repo_paths.py"

_spec = importlib.util.spec_from_file_location("check_repo_paths", SCRIPT_PATH)
assert _spec is not None and _spec.loader is not None
crp = importlib.util.module_from_spec(_spec)
import sys

sys.modules["check_repo_paths"] = crp
_spec.loader.exec_module(crp)


def _write(base: Path, rel: str, text: str) -> None:
    p = base / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


class CheckRepoPathsTests(unittest.TestCase):
    def test_clean_synthetic_repo_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root, "docs/guide.md", "# Guide\nSee [README](../README.md) and https://example.com\n")
            _write(root, "README.md", "# Demo\n```md\n[ignored](does/not/exist.md)\n```\n")
            _write(root, "docs/mkdocs.yml", "nav:\n  - Guide: guide.md\n")
            _write(root, "game/test/rules_core_smoke.gd", "extends SceneTree\n")
            _write(root, "justfile", "# Example: game/art/concepts/missing.png\nsmoke:\n    godot --script res://test/rules_core_smoke.gd\n")
            findings = crp.scan_repo(root)
            self.assertEqual(findings, [])

    def test_catches_dead_markdown_link_and_mkdocs_nav(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root, "docs/guide.md", "Broken [link](missing.md) and anchor [ok](#top)\n")
            _write(root, "docs/mkdocs.yml", "nav:\n  - Missing: nope.md\n")
            findings = crp.scan_repo(root)
            kinds = {(f.file, f.kind) for f in findings}
            self.assertIn(("docs/guide.md", "dead-link"), kinds)
            self.assertIn(("docs/mkdocs.yml", "mkdocs-nav"), kinds)

    def test_catches_stale_paths_from_s1_s8_and_168(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(
                root,
                "docs/stale.md",
                "\n".join(
                    [
                        "Old pipeline: `pipeline/tests/test_stitch.py`",
                        "Old game smoke: `res://tests/rules_core_smoke.gd`",
                        "Old harness: `tools/stitch_harness/src`",
                        "Old lora: `game/tools/art/lora_training/train_lora.sh`",
                        "Old generation: `generation/llm/presets.ini`",
                        "Old S9 tool: `game/tools/art/rig_preview.py`",
                        "Old S9 test: `game/test/tools/test_arm_skin_warp.py`",
                        "Old S10 tool: `game/tools/art/comfyui/run_batch.py`",
                        "Old S10 test: `game/test/tools/test_clip_run.py`",
                        "Old bare comfyui: `tools/art/comfyui/character_sheet.py`",
                        "Old bare art dir: `game/tools/art/`",
                        "Old dotted import: `from game.tools.art.lora_training.train import metrics`",
                        "Old dotted unittest: `python3 -m unittest game.tests.tools.test_foo`",
                        "Old pytest tests dir: `pytest tests/test_foo.py`",
                        "New generation (valid): `pipeline/data/generation/llm/presets.ini`",
                        "Relative generation inside pipeline (valid): `data/generation/README.md`",
                        "New S9 tool (valid): `pipeline/src/assets/sprites/rig_preview.py`",
                        "New S10 data (valid): `pipeline/data/comfyui/models.lock.json`",
                    ]
                )
                + "\n",
            )
            _write(
                root,
                "pipeline/data/comfyui/clips/demo.json",
                '{"notes": "Motion prompt file: game/tools/art/comfyui/clips/prompts/demo.json"}\n',
            )
            findings = crp.scan_repo(root)
            stale = [f for f in findings if f.kind == "stale-path"]
            self.assertEqual(len(stale), 15, stale)

    def test_catches_missing_workflow_and_res_test_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(
                root,
                ".github/workflows/ci.yml",
                "steps:\n  - run: python3 pipeline/src/nonexistent_tool.py\n"
                "  - run: godot --script res://test/missing_smoke.gd\n"
                "  - run: ./game/build/rp_sim\n",
            )
            findings = crp.scan_repo(root)
            messages = [f.message for f in findings if f.kind == "missing-path"]
            self.assertEqual(len(messages), 2, messages)
            self.assertTrue(any("nonexistent_tool.py" in m for m in messages))
            self.assertTrue(any("res://test/missing_smoke.gd" in m for m in messages))

    def test_ignores_history_archives_logs_and_vendor(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for rel in (
                "STATUS.md",
                "docs/moon/CHANGELOG.md",
                "docs/planning/research/topic/note.md",
                "docs/planning/modularization/move-map.md",
                "docs/archive/old.md",
                "scripts/archive/old.sh",
                "vendor/sub/README.md",
                "game/docs/ci/RP-25A-CI.log",
            ):
                _write(root, rel, "Old `game/tests/foo.gd` and [dead](nope.md) and `tools/stitch_harness/`\n")
            findings = crp.scan_repo(root)
            self.assertEqual(findings, [])

    def test_cli_json_and_exit_codes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root, "README.md", "Bad [ref](missing.md)\n")
            buf_out, buf_err = io.StringIO(), io.StringIO()
            with redirect_stdout(buf_out), redirect_stderr(buf_err):
                code = crp.main(["--root", str(root), "--json"])
            self.assertEqual(code, 1)
            payload = json.loads(buf_out.getvalue())
            self.assertFalse(payload["ok"])
            self.assertEqual(payload["count"], 1)

    def test_live_repository_is_clean(self) -> None:
        findings = crp.scan_repo(REPO_ROOT)
        self.assertEqual(
            findings,
            [],
            "Live repo has broken links or stale paths:\n"
            + "\n".join(f.format_line() for f in findings),
        )


if __name__ == "__main__":
    unittest.main()
