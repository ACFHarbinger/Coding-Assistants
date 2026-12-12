"""Curate promote must refuse when the hot storage guard says no (#60)."""

from __future__ import annotations

from rp_host import needs_host
from src.artlab.png_edit import encode_png
from src.dashboard.review import sets
from src.shared.errors import JobError


def _kept_set() -> str:
    created = sets.create_set("ready batch")
    png = encode_png(1, 1, 3, [bytearray([10, 20, 30])])
    sets.add_image(created["id"], png, "frame.png")
    sets.set_caption(created["id"], "frame.png", "a kept frame")
    sets.move_image(created["id"], "frame.png", "kept")
    return created["id"]


def test_promote_writes_ready_dir_when_the_guard_allows(monkeypatch):
    seen: list[int] = []

    def allow(needed: int) -> None:
        seen.append(needed)

    monkeypatch.setattr(sets, "_enforce_storage_guard", allow)
    set_id = _kept_set()
    result = sets.promote(set_id, adult_confirmed=True)
    ready = sets.data_root() / "dashboard" / "ready" / set_id
    assert result["files"] == ["frame.png"]
    assert result["training_manifest"] is True
    assert (ready / "frame.png").is_file()
    assert (ready / "frame.txt").read_text(encoding="utf-8") == "a kept frame\n"
    assert (ready / "dataset_manifest.json").is_file()
    assert seen and seen[0] > 0


def test_promote_refuses_and_keeps_the_previous_ready_dir(monkeypatch):
    set_id = _kept_set()
    ready = sets.data_root() / "dashboard" / "ready" / set_id
    ready.mkdir(parents=True)
    (ready / "marker.txt").write_text("keep", encoding="utf-8")

    def trip(_needed: int) -> None:
        raise JobError("hot storage guard tripped", 409)

    monkeypatch.setattr(sets, "_enforce_storage_guard", trip)
    try:
        sets.promote(set_id)
    except JobError as exc:
        assert exc.status == 409
        assert "storage guard" in str(exc)
    else:
        raise AssertionError("promote should have refused")
    assert (ready / "marker.txt").read_text(encoding="utf-8") == "keep"
    assert not (ready / "frame.png").exists()


def test_missing_caption_does_not_ask_the_guard(monkeypatch):
    created = sets.create_set("untitled")
    png = encode_png(1, 1, 3, [bytearray([1, 2, 3])])
    sets.add_image(created["id"], png, "blank.png")
    sets.move_image(created["id"], "blank.png", "kept")

    def fail(_needed: int) -> None:
        raise AssertionError("guard should not run")

    monkeypatch.setattr(sets, "_enforce_storage_guard", fail)
    try:
        sets.promote(created["id"])
    except JobError as exc:
        assert exc.status == 400
        assert "caption" in str(exc)
    else:
        raise AssertionError("empty caption should refuse")


@needs_host()  # the storage guard is the host's
def test_real_guard_refuses_an_impossible_copy():
    set_id = _kept_set()
    original = sets._promote_payload_bytes

    def huge(staged, *, adult_confirmed: bool) -> int:
        original(staged, adult_confirmed=adult_confirmed)
        return 10**18

    sets._promote_payload_bytes = huge
    try:
        sets.promote(set_id)
    except JobError as exc:
        assert exc.status == 409
        assert "storage guard" in str(exc).lower()
    else:
        raise AssertionError("an impossible copy should trip the guard")
    finally:
        sets._promote_payload_bytes = original
    ready = sets.data_root() / "dashboard" / "ready" / set_id
    assert not ready.exists()
