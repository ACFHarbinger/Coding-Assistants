"""asset_rows_check.py: the three-rows rule for locked assets (manifest + provenance + register)."""

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.src.assets.registry import asset_rows_check  # noqa: E402


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class AssetRowsCheckTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.game = root / "game"
        (self.game / "data" / "assets").mkdir(parents=True)
        self.manifest = self.game / "data" / "assets" / "manifest.json"
        self.provenance = self.game / "tools" / "art" / "comfyui" / "provenance.jsonl"
        self.provenance.parent.mkdir(parents=True)
        self.register = self.game / "art" / "ai-register.csv"
        self.register.parent.mkdir(parents=True)
        self.register.write_text(
            "file,model,version,licence,licence_url,seed,prompt_file,date,use,notes\n",
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _write_asset(self, rel: str, content: bytes = b"png-bytes") -> str:
        target = self.game / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        return _sha(content)

    def _manifest(self, assets: list[dict]) -> None:
        self.manifest.write_text(
            json.dumps({"schema_version": 2, "assets": assets}), encoding="utf-8"
        )

    def _prov(self, rows: list[dict]) -> None:
        self.provenance.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")

    def _reg(self, files: list[str]) -> None:
        lines = ["file,model,version,licence,licence_url,seed,prompt_file,date,use,notes"]
        lines += [f"{f},,,, ,,,," for f in files]
        self.register.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def _run(self) -> list[str]:
        entries = asset_rows_check.load_manifest_entries([self.manifest])
        return asset_rows_check.check_entries(
            entries,
            self.game,
            asset_rows_check.load_provenance(self.provenance),
            asset_rows_check.load_register(self.register),
        )

    def test_locked_asset_with_all_three_rows_passes(self) -> None:
        sha = self._write_asset("assets/cards/x.png")
        self._manifest(
            [
                {
                    "id": "card.x.art",
                    "path": "res://assets/cards/x.png",
                    "import_path": "res://assets/cards/x.png",
                    "kind": "card_art",
                    "status": "locked",
                    "sha256": sha,
                    "provenance_id": "card.x",
                }
            ]
        )
        self._prov([{"asset_id": "card.x", "outputs": ["assets/cards/x.png"]}])
        self._reg(["assets/cards/x.png"])
        self.assertEqual(self._run(), [])

    def test_placeholder_needs_no_rows(self) -> None:
        self._write_asset("assets/placeholders/y.svg")
        self._manifest(
            [
                {
                    "id": "card.y.art",
                    "path": "res://assets/placeholders/y.svg",
                    "kind": "card_art",
                    "status": "placeholder",
                    "tier": "T1",
                }
            ]
        )
        self.assertEqual(self._run(), [])

    def test_sha256_mismatch_fails(self) -> None:
        self._write_asset("assets/cards/x.png", b"changed")
        self._manifest(
            [
                {
                    "id": "card.x.art",
                    "path": "res://assets/cards/x.png",
                    "kind": "card_art",
                    "status": "locked",
                    "sha256": "0" * 64,
                    "provenance_id": "card.x",
                }
            ]
        )
        self._prov([{"asset_id": "card.x", "outputs": ["assets/cards/x.png"]}])
        self._reg(["assets/cards/x.png"])
        self.assertTrue(any("sha256 mismatch" in p for p in self._run()))

    def test_missing_provenance_row_fails(self) -> None:
        sha = self._write_asset("assets/cards/x.png")
        self._manifest(
            [
                {
                    "id": "card.x.art",
                    "path": "res://assets/cards/x.png",
                    "kind": "card_art",
                    "status": "locked",
                    "sha256": sha,
                    "provenance_id": "card.x",
                }
            ]
        )
        self._prov([])
        self._reg(["assets/cards/x.png"])
        self.assertTrue(any("no provenance.jsonl row" in p for p in self._run()))

    def test_missing_register_row_fails(self) -> None:
        sha = self._write_asset("assets/cards/x.png")
        self._manifest(
            [
                {
                    "id": "card.x.art",
                    "path": "res://assets/cards/x.png",
                    "kind": "card_art",
                    "status": "locked",
                    "sha256": sha,
                    "provenance_id": "card.x",
                }
            ]
        )
        self._prov([{"asset_id": "card.x", "outputs": ["assets/cards/x.png"]}])
        self._reg([])
        self.assertTrue(any("no ai-register.csv row" in p for p in self._run()))

    def test_clip_links_its_source_still_in_the_register(self) -> None:
        sha = self._write_asset("art/clips/pilot.ogv")
        self._write_asset("art/concepts/cards/measured_cut-locked.jpg", b"jpg")
        self._manifest(
            [
                {
                    "id": "measured_cut_intro",
                    "path": "res://art/clips/pilot.ogv",
                    "import_path": "res://art/clips/pilot.ogv",
                    "kind": "clip",
                    "status": "locked",
                    "sha256": sha,
                    "provenance_id": "measured_cut_intro",
                    "source": {"still": "art/concepts/cards/measured_cut-locked.jpg"},
                }
            ]
        )
        self._prov([{"asset_id": "measured_cut_intro", "outputs": ["art/clips/pilot.ogv"]}])
        # register row for the .ogv but not for the source still -> fail
        self._reg(["art/clips/pilot.ogv"])
        self.assertTrue(any("measured_cut-locked" in p for p in self._run()))
        # source still registered with a tier word (decision 27) -> pass
        self._reg(["art/clips/pilot.ogv", "art/concepts/cards/measured_cut-locked.jpg"])
        lines = self.register.read_text(encoding="utf-8").splitlines()
        lines[-1] += ",row says T1"
        self.register.write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.assertEqual(self._run(), [])

    def test_duplicate_id_and_missing_file_fail(self) -> None:
        self._write_asset("assets/cards/x.png")
        entry = {
            "id": "card.x.art",
            "path": "res://assets/cards/x.png",
            "kind": "card_art",
            "status": "draft",
        }
        self._manifest(
            [
                entry,
                dict(entry),
                {
                    "id": "card.gone",
                    "path": "res://assets/gone.png",
                    "kind": "card_art",
                    "status": "draft",
                },
            ]
        )
        problems = self._run()
        self.assertTrue(any("duplicate id" in p for p in problems))
        self.assertTrue(any("does not exist" in p for p in problems))
        self.assertFalse(any("sha256" in p for p in problems))  # draft: exempt

    def test_non_res_path_fails(self) -> None:
        self._manifest(
            [{"id": "card.x", "path": "assets/cards/x.png", "kind": "card_art", "status": "draft"}]
        )
        self.assertTrue(any("not a res:// path" in p for p in self._run()))

    def test_locked_clip_needs_tier_on_source_still_and_no_own_tier(self) -> None:
        sha = self._write_asset("art/clips/pilot.ogv")
        self._write_asset("art/concepts/cards/measured_cut-locked.jpg", b"jpg")
        base = {
            "id": "measured_cut_intro",
            "path": "res://art/clips/pilot.ogv",
            "kind": "clip",
            "status": "locked",
            "sha256": sha,
            "provenance_id": "measured_cut_intro",
            "source": {"still": "art/concepts/cards/measured_cut-locked.jpg"},
        }
        self._prov([{"asset_id": "measured_cut_intro", "outputs": ["art/clips/pilot.ogv"]}])
        # register row without a tier word -> locked clip must fail (decision 27)
        self._manifest([dict(base)])
        self._reg(["art/concepts/cards/measured_cut-locked.jpg"])
        self.assertTrue(any("names no tier" in p for p in self._run()))
        # with a tier word in the row -> pass
        lines = self.register.read_text(encoding="utf-8").splitlines()
        lines[1] = lines[1].replace('"', "") + ",row notes say T1 here"
        self.register.write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.assertEqual(self._run(), [])
        # a stored tier on the clip row itself -> fail (tier is a link, not a value)
        self._manifest([dict(base, tier="T1")])
        self.assertTrue(any("must link" in p for p in self._run()))

    def test_existing_import_cannot_hide_a_missing_runtime_path(self) -> None:
        self._write_asset("assets/exists.svg")
        self._manifest(
            [
                {
                    "id": "x",
                    "status": "draft",
                    "path": "res://assets/missing.svg",
                    "import_path": "res://assets/exists.svg",
                }
            ]
        )
        problems = self._run()
        self.assertTrue(any("must match path" in p for p in problems))
        self.assertTrue(any("does not exist" in p for p in problems))

    def test_ambiguous_locked_records_fail(self) -> None:
        still = "art/concepts/cards/measured_cut-locked.jpg"
        entry = self._locked_clip_entry({"still": still})
        self._manifest([entry])
        row = {"asset_id": entry["provenance_id"], "outputs": ["art/clips/pilot.ogv"]}
        self._prov([row, row])
        self._tiered_register([still, f"game/{still}"])
        problems = self._run()
        self.assertTrue(any("duplicate provenance" in p for p in problems))
        self.assertTrue(any("duplicate register" in p for p in problems))

    def test_real_repo_manifest_passes(self) -> None:
        # the central manifest on main has only placeholder rows -> exempt, ok
        entries = asset_rows_check.load_manifest_entries([asset_rows_check.MANIFEST_PATH])
        problems = asset_rows_check.check_entries(
            entries,
            asset_rows_check.GAME_DIR,
            asset_rows_check.load_provenance(asset_rows_check.PROVENANCE_PATH),
            asset_rows_check.load_register(asset_rows_check.REGISTER_PATH),
        )
        self.assertEqual(problems, [])

    def _locked_clip_entry(self, source: dict) -> dict:
        sha = self._write_asset("art/clips/pilot.ogv")
        self._write_asset("art/concepts/cards/measured_cut-locked.jpg", b"jpg")
        entry = {
            "id": "measured_cut_intro",
            "path": "res://art/clips/pilot.ogv",
            "kind": "clip",
            "status": "locked",
            "sha256": sha,
            "provenance_id": "measured_cut_intro",
            "source": source,
        }
        self._prov([{"asset_id": "measured_cut_intro", "outputs": ["art/clips/pilot.ogv"]}])
        return entry

    def _tiered_register(self, files: list[str]) -> None:
        lines = ["file,model,version,licence,licence_url,seed,prompt_file,date,use,notes"]
        lines += [f'{f},,,,,,,"ok T1"' for f in files]
        self.register.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def test_locked_clip_with_unregistered_end_still_fails(self) -> None:
        entry = self._locked_clip_entry(
            {
                "still": "art/concepts/cards/measured_cut-locked.jpg",
                "end_still": "art/concepts/cards/measured_cut-lunge-end.png",
                "end_still_provenance": {
                    "kind": "krita_paintover",
                    "register_file": "game/art/concepts/cards/measured_cut-lunge-end.png",
                },
            }
        )
        self._manifest([entry])
        self._tiered_register(["art/concepts/cards/measured_cut-locked.jpg"])
        problems = self._run()
        self.assertTrue(any("not registered" in p for p in problems), problems)

    def test_locked_clip_with_registered_end_still_passes(self) -> None:
        entry = self._locked_clip_entry(
            {
                "still": "art/concepts/cards/measured_cut-locked.jpg",
                "end_still": "art/concepts/cards/measured_cut-lunge-end.png",
                "end_still_provenance": {
                    "kind": "krita_paintover",
                    "register_file": "game/art/concepts/cards/measured_cut-lunge-end.png",
                },
            }
        )
        self._manifest([entry])
        self._tiered_register(
            [
                "art/concepts/cards/measured_cut-locked.jpg",
                "game/art/concepts/cards/measured_cut-lunge-end.png",
            ]
        )
        self.assertEqual(self._run(), [])

    def test_locked_clip_end_still_needs_provenance(self) -> None:
        entry = self._locked_clip_entry(
            {
                "still": "art/concepts/cards/measured_cut-locked.jpg",
                "end_still": "art/concepts/cards/measured_cut-lunge-end.png",
            }
        )
        self._manifest([entry])
        self._tiered_register(
            [
                "art/concepts/cards/measured_cut-locked.jpg",
                "game/art/concepts/cards/measured_cut-lunge-end.png",
            ]
        )
        problems = self._run()
        self.assertTrue(any("end_still_provenance" in p for p in problems), problems)


if __name__ == "__main__":
    unittest.main()
