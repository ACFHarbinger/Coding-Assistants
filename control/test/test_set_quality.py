# Ported from Project-Dark-Star control/src/datasets/{warn,diversity,agent_api,stage,frames}.py at 7d720ab; adapted for Rogue Play.
"""Curation-set quality checks: soft images, aspects, revision, stage_folder, add_frames.

CPU only. ffmpeg is never run: ``subprocess.run`` and ``shutil.which`` are faked.
"""

from __future__ import annotations

import random
import subprocess

from rp_host import package

pytest = package("pytest")
from src.artlab.png_edit import decode_png, encode_png
from src.dashboard.review import set_quality, sets
from src.shared.errors import JobError


def _png(width: int, height: int, pixel) -> bytes:
    rows = [bytearray(c for x in range(width) for c in pixel(x, y)) for y in range(height)]
    return encode_png(width, height, 3, rows)


def _checker(x: int, y: int) -> tuple[int, int, int]:
    value = 255 if (x + y) % 2 else 0
    return value, value, value


def _blur(x: int, y: int) -> tuple[int, int, int]:
    value = (x * 4) % 256
    return value, value, value


def _flat(_x: int, _y: int) -> tuple[int, int, int]:
    return 40, 80, 120


def _variance(data: bytes) -> float:
    return set_quality.laplacian_variance(*decode_png(data))


# --- pure helpers ---------------------------------------------------------------------


def test_sharp_checkerboard_is_not_soft_and_a_gradient_is():
    sharp = _variance(_png(32, 32, _checker))
    soft = _variance(_png(32, 32, _blur))
    assert sharp > set_quality.LAPLACIAN_VARIANCE_MIN
    assert soft < set_quality.LAPLACIAN_VARIANCE_MIN
    assert set_quality.is_soft(soft) and not set_quality.is_soft(sharp)
    assert set_quality.laplacian_variance(2, 2, 3, [bytearray(6), bytearray(6)]) == 0.0


def test_laplacian_matches_the_dark_star_pillow_measure():
    image_module = pytest.importorskip("PIL.Image")
    filters = pytest.importorskip("PIL.ImageFilter")
    stats = pytest.importorskip("PIL.ImageStat")
    rng = random.Random(7)
    pixels = [[tuple(rng.randrange(256) for _ in range(3)) for _x in range(17)] for _y in range(13)]
    data = _png(17, 13, lambda x, y: pixels[y][x])
    image = image_module.new("RGB", (17, 13))
    image.putdata([pixel for row in pixels for pixel in row])
    kernel = filters.Kernel((3, 3), (0, 1, 0, 1, -4, 1, 0, 1, 0), scale=1, offset=0)
    interior = image.convert("L").filter(kernel).crop((1, 1, 16, 12))
    expected = float(stats.Stat(interior).var[0])
    assert _variance(data) == pytest.approx(expected, rel=1e-9)


def test_aspect_bucket():
    assert set_quality.aspect_bucket(10, 10) == "square"
    assert set_quality.aspect_bucket(10, 20) == "portrait"
    assert set_quality.aspect_bucket(20, 10) == "landscape"
    assert set_quality.aspect_bucket(None, 10) is None
    assert set_quality.aspect_bucket(True, 10) is None


def test_revision_stamp_is_order_free():
    rows = [("inbox/a.png", 3, 1), ("meta/a.json", 4, 2)]
    assert set_quality.revision_stamp(rows) == set_quality.revision_stamp(list(reversed(rows)))
    assert set_quality.revision_stamp(rows) != set_quality.revision_stamp(
        [("kept/a.png", 3, 1), rows[1]]
    )


def test_url_duration_and_frame_plan():
    assert set_quality.looks_like_url("https://example.invalid/a.mp4")
    assert set_quality.looks_like_url("ftp:/host/a.mp4")
    assert not set_quality.looks_like_url("/tmp/clip.mp4")
    assert set_quality.parse_duration("  Duration: 00:01:02.50, start: 0") == 62.5
    assert set_quality.parse_duration("title: Duration: 00:00:05.00") is None
    assert set_quality.frame_times(10.0, 2) == [2.5, 7.5]
    assert set_quality.frame_names("My Clip!", 2) == ["my-clip-01.png", "my-clip-02.png"]
    with pytest.raises(ValueError):
        set_quality.check_frame_count(41)


# --- sets integration -----------------------------------------------------------------


def _set() -> str:
    return sets.create_set("quality")["id"]


def test_warnings_flag_soft_images_only():
    set_id = _set()
    sets.add_image(set_id, _png(32, 32, _checker), "sharp.png")
    sets.add_image(set_id, _png(32, 32, _blur), "blur.png")
    codes = {(w["image"], w["code"]) for w in sets.warnings(set_id)["warnings"]}
    assert ("blur.png", "soft") in codes
    assert ("sharp.png", "soft") not in codes
    assert ("sharp.png", "short_side") in codes


def test_diversity_counts_aspects():
    set_id = _set()
    sets.add_image(set_id, _png(4, 8, _flat), "portrait.png")
    sets.add_image(set_id, _png(8, 4, _flat), "landscape.png")
    sets.add_image(set_id, _png(5, 5, _checker), "square.png")
    report = sets.diversity(set_id)
    assert report["aspects"] == {"square": 1, "portrait": 1, "landscape": 1}
    assert report["images"] == 3


def test_revision_changes_after_a_move_and_is_stable_otherwise():
    set_id = _set()
    sets.add_image(set_id, _png(4, 4, _flat), "one.png")
    first = sets.revision(set_id)["revision"]
    sets.warnings(set_id)
    sets.diversity(set_id)
    sets.get_set(set_id)
    assert sets.revision(set_id)["revision"] == first
    sets.move_image(set_id, "one.png", "kept")
    assert sets.revision(set_id)["revision"] != first


def test_caption_write_leaves_no_temp_file():
    set_id = _set()
    sets.add_image(set_id, _png(4, 4, _flat), "one.png")
    sets.set_caption(set_id, "one.png", "a caption")
    meta_dir = sets.data_root() / "dashboard" / "sets" / set_id / "meta"
    assert sorted(path.name for path in meta_dir.iterdir()) == ["one.json"]


def test_stage_folder_copies_pngs_and_skips_symlinks_and_non_images(tmp_path):
    set_id = _set()
    source = tmp_path / "source"
    source.mkdir()
    (source / "good.png").write_bytes(_png(4, 4, _flat))
    (source / "good.txt").write_text("staged caption\n", encoding="utf-8")
    (source / "Bad Name.png").write_bytes(_png(4, 4, _checker))
    (source / "notes.md").write_text("x", encoding="utf-8")
    (source / "broken.png").write_bytes(b"not a png")
    outside = tmp_path / "outside.png"
    outside.write_bytes(_png(4, 4, _blur))
    (source / "link.png").symlink_to(outside)
    result = sets.stage_folder(set_id, source)
    added = {item["source"]: item for item in result["added"]}
    skipped = {item["name"]: item["reason"] for item in result["skipped"]}
    assert set(added) == {"good.png", "Bad Name.png"}
    assert added["good.png"]["name"] == "good.png"
    assert added["good.png"]["caption"] == "staged caption"
    assert added["Bad Name.png"]["name"].startswith("img-")
    assert skipped["link.png"] == "symlink"
    assert skipped["notes.md"] == "not a png"
    assert "broken.png" in skipped
    assert sorted(p.name for p in source.iterdir()) == sorted(
        ["good.png", "good.txt", "Bad Name.png", "notes.md", "broken.png", "link.png"]
    )
    again = sets.stage_folder(set_id, source)
    assert "good.png" in {item["name"] for item in again["skipped"]}


def test_stage_folder_refuses_a_url_and_a_symlinked_folder(tmp_path):
    set_id = _set()
    real = tmp_path / "real"
    real.mkdir()
    (tmp_path / "alias").symlink_to(real)
    with pytest.raises(JobError, match="URL"):
        sets.stage_folder(set_id, "https://example.invalid/images")
    with pytest.raises(JobError, match="symlink"):
        sets.stage_folder(set_id, tmp_path / "alias")


class _FakeFfmpeg:
    """Answers the duration probe and writes a PNG for each still command."""

    def __init__(self, fail_on: int | None = None) -> None:
        self.calls: list[list[str]] = []
        self.fail_on = fail_on

    def __call__(self, command, **kwargs):
        assert isinstance(command, list) and "shell" not in kwargs
        self.calls.append(command)
        if "-frames:v" not in command:
            return subprocess.CompletedProcess(
                command, 1, b"", b"  Duration: 00:00:10.00, start: 0\n"
            )
        still = len(self.calls) - 1
        if self.fail_on is not None and still >= self.fail_on:
            return subprocess.CompletedProcess(command, 1, b"", b"boom")
        with open(command[-1], "wb") as handle:
            handle.write(_png(6, 4, lambda x, y: (still, x, y)))
        return subprocess.CompletedProcess(command, 0, b"", b"")


def _video(tmp_path):
    video = tmp_path / "clip.mp4"
    video.write_bytes(b"not really a video")
    return video


def test_add_frames_writes_stills_through_add_image(tmp_path, monkeypatch):
    set_id = _set()
    fake = _FakeFfmpeg()
    monkeypatch.setattr(sets.shutil, "which", lambda _name: "/usr/bin/ffmpeg")
    monkeypatch.setattr(sets.subprocess, "run", fake)
    result = sets.add_frames(set_id, _video(tmp_path), count=3)
    assert result["count"] == 3
    names = [image["name"] for image in sets.get_set(set_id)["images"]]
    assert names == ["clip-01.png", "clip-02.png", "clip-03.png"]
    assert all(image["bucket"] == "inbox" for image in sets.get_set(set_id)["images"])
    assert fake.calls[1][fake.calls[1].index("-ss") + 1] == f"{10 / 6:.6f}"
    assert "-pix_fmt" in fake.calls[1]
    with pytest.raises(JobError, match="already has"):
        sets.add_frames(set_id, _video(tmp_path), count=3)


def test_add_frames_refusals_run_no_ffmpeg(tmp_path, monkeypatch):
    set_id = _set()
    fake = _FakeFfmpeg()
    monkeypatch.setattr(sets.shutil, "which", lambda _name: "/usr/bin/ffmpeg")
    monkeypatch.setattr(sets.subprocess, "run", fake)
    video = _video(tmp_path)
    (tmp_path / "link.mp4").symlink_to(video)
    with pytest.raises(JobError, match="URL"):
        sets.add_frames(set_id, "https://example.invalid/clip.mp4")
    with pytest.raises(JobError, match="symlink"):
        sets.add_frames(set_id, tmp_path / "link.mp4")
    with pytest.raises(JobError, match="1 to 40"):
        sets.add_frames(set_id, video, count=41)
    with pytest.raises(JobError, match="missing"):
        sets.add_frames(set_id, tmp_path / "nope.mp4")
    assert fake.calls == []


def test_add_frames_ffmpeg_failure_leaves_the_set_unchanged(tmp_path, monkeypatch):
    set_id = _set()
    before = sets.revision(set_id)["revision"]
    monkeypatch.setattr(sets.shutil, "which", lambda _name: "/usr/bin/ffmpeg")
    monkeypatch.setattr(sets.subprocess, "run", _FakeFfmpeg(fail_on=3))
    with pytest.raises(JobError) as caught:
        sets.add_frames(set_id, _video(tmp_path), count=4)
    assert caught.value.status == 502
    assert sets.get_set(set_id)["images"] == []
    assert sets.revision(set_id)["revision"] == before


def test_add_frames_without_ffmpeg_is_503(tmp_path, monkeypatch):
    set_id = _set()
    monkeypatch.setattr(sets.shutil, "which", lambda _name: None)
    with pytest.raises(JobError) as caught:
        sets.add_frames(set_id, _video(tmp_path), count=1)
    assert caught.value.status == 503
