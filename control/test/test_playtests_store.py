"""Playtests store: round trip, upload guards, id safety, compare, reindex. Real files, real ffmpeg."""

from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path

from rp_host import package

pytest = package("pytest")
from src.dashboard.playtests import store
from src.shared.errors import JobError

from _playtests_util import HAVE_FFMPEG, SAMPLE_JSONL, jsonl_lines, make_png, make_video

needs_ffmpeg = pytest.mark.skipif(not HAVE_FFMPEG, reason="ffmpeg/ffprobe not installed")


@pytest.fixture(autouse=True)
def data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    d = tmp_path / "pt"
    monkeypatch.setenv("ROGUE_PLAY_PLAYTESTS_DIR", str(d))
    monkeypatch.setenv("ROGUE_PLAY_TELEMETRY_DIR", str(tmp_path / "tele"))
    return d


@pytest.fixture(scope="module")
def mp4(tmp_path_factory) -> Path:
    if not HAVE_FFMPEG:
        pytest.skip("ffmpeg missing")
    return make_video(tmp_path_factory.mktemp("vid") / "clip.mp4", 1.0)


def _sess(**kw) -> dict:
    return store.create_session(kw)


def _expect(status: int, fn, *a, **k) -> JobError:
    with pytest.raises(JobError) as exc:
        fn(*a, **k)
    assert exc.value.status == status, (exc.value.status, str(exc.value))
    return exc.value


def _upload(sid: str, tmp_path: Path, data: bytes, name: str | None, **kw):
    src = tmp_path / "up.part"
    src.write_bytes(data)
    return store.add_media(sid, src, name, kw.get("caption"), kw.get("timestamp"))


# ------------------------------------------------------------ round trip


@needs_ffmpeg
def test_round_trip(tmp_path: Path, data_dir: Path, mp4: Path) -> None:
    s = _sess(tester="tester_a", prototype="PA", build={"commit": "abc123", "version": "0.1"},
              platform="linux", scores={"fun": 8, "clarity": 6}, notes="first")
    sid = s["id"]
    assert len(sid) == 32 and s["status"] == "draft"
    folder = data_dir / sid
    assert (folder / "session.json").is_file() and (folder / "media").is_dir()

    png = make_png(tmp_path / "shot.png")
    img = store.add_media(sid, png, "Shot One.PNG", "a caption", "12.5")
    assert not png.exists()  # consumed
    assert img["kind"] == "image" and img["content_type"] == "image/png" and img["timestamp_s"] == 12.5
    assert img["caption"] == "a caption" and img["thumb"] is None

    vsrc = tmp_path / "v.part"
    vsrc.write_bytes(mp4.read_bytes())
    vid = store.add_media(sid, vsrc, "clip.mp4", None, None)
    assert vid["kind"] == "video" and 0.5 < vid["duration_s"] < 2 and vid["thumb"]
    path, ctype = store.media_file(sid, vid["id"])
    assert ctype == "video/mp4" and path.read_bytes() == mp4.read_bytes()
    tpath, tctype = store.media_file(sid, vid["id"], thumb=True)
    assert tctype == "image/jpeg" and tpath.read_bytes()[:3] == b"\xff\xd8\xff"
    ipath, ictype = store.media_file(sid, img["id"], thumb=True)  # no thumb: falls back to the image
    assert ictype == "image/png" and ipath.name == f"{img['id']}.png"

    tsrc = tmp_path / "t.part"
    tsrc.write_bytes(SAMPLE_JSONL.read_bytes())
    tel = store.add_telemetry(sid, tsrc, "run.jsonl")
    assert not tsrc.exists()
    assert tel["filename"] == "run.jsonl" and tel["bytes"] == SAMPLE_JSONL.stat().st_size
    assert store.telemetry_summary(sid, tel["id"]) == tel["summary"]

    back = store.get_session(sid)
    assert [m["id"] for m in back["media"]] == [img["id"], vid["id"]]
    assert back["telemetry"][0]["id"] == tel["id"]

    listed = store.list_sessions({})
    assert listed["total"] == 1
    row = listed["sessions"][0]
    assert row["media_count"] == 2 and row["telemetry_count"] == 1 and row["score_avg"] == 7.0

    patched = store.update_session(sid, {"status": "final", "scores": {"fun": 10},
                                         "custom_scores": [{"name": "juice", "value": 4, "comment": "ok"}]})
    assert patched["status"] == "final" and patched["scores"]["fun"] == 10 and patched["scores"]["clarity"] == 6
    assert patched["custom_scores"] == [{"name": "juice", "value": 4, "comment": "ok"}]
    assert store.list_sessions({})["sessions"][0]["score_avg"] == 8.0

    pm = store.patch_media(sid, img["id"], {"caption": "new", "timestamp_s": 3})
    assert pm["caption"] == "new" and pm["timestamp_s"] == 3

    store.delete_media(sid, vid["id"])
    assert not list((folder / "media").glob(f"{vid['id']}.*"))
    store.delete_telemetry(sid, tel["id"])
    assert not (folder / "telemetry" / f"{tel['id']}.jsonl").exists()
    assert store.get_session(sid)["telemetry"] == [] and len(store.get_session(sid)["media"]) == 1

    assert store.delete_session(sid) == {"deleted": True}
    assert not folder.exists()
    assert store.list_sessions({})["total"] == 0
    _expect(404, store.get_session, sid)
    _expect(404, store.delete_session, sid)


def test_root_is_private_and_outside_repo(data_dir: Path) -> None:
    store.root()
    assert data_dir.is_dir() and (data_dir.stat().st_mode & 0o077) == 0


def test_root_refuses_repo_inside(monkeypatch: pytest.MonkeyPatch) -> None:
    from rp_host import HOST as REPO_ROOT

    monkeypatch.setenv("ROGUE_PLAY_PLAYTESTS_DIR", str(REPO_ROOT / "temp" / "pt_should_not_exist"))
    _expect(500, store.root)
    assert not (REPO_ROOT / "temp" / "pt_should_not_exist").exists()


def test_session_field_validation() -> None:
    _expect(400, store.create_session, {"status": "published"})
    _expect(400, store.create_session, {"scores": {"fun": 11}})
    _expect(400, store.create_session, {"scores": {"fun": 0}})
    _expect(400, store.create_session, {"scores": {"fun": True}})
    _expect(400, store.create_session, {"scores": {"fun": 5.5}})
    _expect(400, store.create_session, {"scores": {"bogus": 5}})
    _expect(400, store.create_session, {"tester": "has space"})
    _expect(400, store.create_session, {"tester": "x" * 33})
    _expect(400, store.create_session, {"build": {"commit": "bad;rm"}})
    _expect(400, store.create_session, {"duration_s": -1})
    _expect(400, store.create_session, {"duration_s": float("nan")})
    _expect(400, store.create_session, {"notes": "x" * (store.NOTES_MAX + 1)})
    _expect(400, store.create_session, {"custom_scores": [{"name": "", "value": 3}]})
    _expect(400, store.create_session, {"custom_scores": [{"name": "a", "value": None}]})
    _expect(400, store.create_session, {"custom_scores": [{"name": "a", "value": 3}] * 21})
    _expect(400, store.update_session, store.create_session({})["id"], ["not", "dict"])
    assert store.list_sessions({})["total"] == 1  # only the one valid create above


def test_scores_null_clears_and_avg_none() -> None:
    sid = _sess(scores={"fun": 4})["id"]
    out = store.update_session(sid, {"scores": {"fun": None}})
    assert out["scores"]["fun"] is None
    assert store.list_sessions({})["sessions"][0]["score_avg"] is None


def test_list_filters_sort_paging() -> None:
    a = _sess(tester="t1", prototype="PA", build={"commit": "c1"}, scores={"fun": 3}, notes="Hello_World 100%")["id"]
    b = _sess(tester="t2", prototype="PB", build={"version": "v2"}, scores={"fun": 9})["id"]
    c = _sess(tester="t1", prototype="PB", status="final")["id"]
    ids = lambda q: [s["id"] for s in store.list_sessions(q)["sessions"]]
    assert set(ids({"tester": ["t1"]})) == {a, c}
    assert ids({"build": ["c1"]}) == [a] and ids({"build": ["v2"]}) == [b]
    assert ids({"status": ["final"]}) == [c]
    assert ids({"q": ["hello_world"]}) == [a]
    assert ids({"q": ["100%"]}) == [a]
    assert ids({"q": ["%"]}) == [a]  # LIKE wildcards are escaped
    assert ids({"q": ["_"]}) == [a]
    assert ids({"sort": ["score"], "order": ["desc"]})[:2] == [b, a]  # unscored last
    assert ids({"sort": ["score"], "order": ["asc"]})[:2] == [a, b]
    assert ids({"sort": ["score"], "order": ["asc"]})[-1] == c
    page = store.list_sessions({"limit": ["1"], "offset": ["1"]})
    assert page["total"] == 3 and len(page["sessions"]) == 1
    _expect(400, store.list_sessions, {"sort": ["nope"]})
    _expect(400, store.list_sessions, {"order": ["up"]})
    _expect(400, store.list_sessions, {"limit": ["x"]})


# ------------------------------------------------------------ upload guards


def _png_bytes(tmp_path: Path) -> bytes:
    return make_png(tmp_path / "p.png").read_bytes()


def test_image_guards(tmp_path: Path) -> None:
    sid = _sess()["id"]
    png = _png_bytes(tmp_path)
    jpg = b"\xff\xd8\xff\xe0" + b"\0" * 32
    webp = b"RIFF\0\0\0\0WEBP" + b"\0" * 32
    assert _upload(sid, tmp_path, png, "a.png")["content_type"] == "image/png"
    assert _upload(sid, tmp_path, jpg, "a.jpeg")["content_type"] == "image/jpeg"
    assert _upload(sid, tmp_path, jpg, "a.JPG")["content_type"] == "image/jpeg"
    assert _upload(sid, tmp_path, webp, "a.webp")["content_type"] == "image/webp"
    n = len(store.get_session(sid)["media"])
    _expect(415, _upload, sid, tmp_path, b"GIF89a" + b"\0" * 20, "a.png")      # wrong magic bytes
    _expect(415, _upload, sid, tmp_path, b"not an image at all!!", "a.png")
    _expect(415, _upload, sid, tmp_path, png, "a.jpg")                         # extension/type mismatch
    _expect(415, _upload, sid, tmp_path, png, "a.mp4")
    _expect(415, _upload, sid, tmp_path, png, "noext")
    _expect(415, _upload, sid, tmp_path, png, None)
    _expect(415, _upload, sid, tmp_path, b"<svg xmlns='http://www.w3.org/2000/svg'/>", "a.svg")
    _expect(415, _upload, sid, tmp_path, b"<svg xmlns='http://www.w3.org/2000/svg'/>", "a.png")
    _expect(415, _upload, sid, tmp_path, b"<html><script>1</script></html>", "a.html")
    _expect(415, _upload, sid, tmp_path, b"MZ\x90\x00" + b"\0" * 40, "a.exe")
    _expect(415, _upload, sid, tmp_path, b"MZ\x90\x00" + b"\0" * 40, "a.png")
    _expect(400, _upload, sid, tmp_path, b"", "a.png")                         # empty body
    _expect(400, _upload, sid, tmp_path, png, "a.png", caption="x" * 1001)
    _expect(400, _upload, sid, tmp_path, png, "a.png", timestamp="abc")
    _expect(400, _upload, sid, tmp_path, png, "a.png", timestamp="-3")
    assert len(store.get_session(sid)["media"]) == n  # nothing stored by the failures
    assert len(list((store.root() / sid / "media").iterdir())) == n


def test_oversize_image(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sid = _sess()["id"]
    monkeypatch.setattr(store.media, "IMAGE_MAX", 1024)
    big = _png_bytes(tmp_path) + b"\0" * 2048
    _expect(413, _upload, sid, tmp_path, big, "big.png")
    assert store.get_session(sid)["media"] == []


def test_real_size_limit_constants() -> None:
    assert store.IMAGE_MAX == 25 * 1024 * 1024 and store.VIDEO_MAX == 200 * 1024 * 1024
    assert store.TELEMETRY_MAX == 20 * 1024 * 1024 and store.VIDEO_SECONDS_MAX == 60.0


def test_filename_traversal_is_sanitised(tmp_path: Path) -> None:
    sid = _sess()["id"]
    png = _png_bytes(tmp_path)
    for name in ("../../evil.png", "..\\..\\evil.png", "/etc/passwd.png", "%2e%2e%2f%2e%2e%2fevil.png"):
        item = _upload(sid, tmp_path, png, name)
        assert item["filename"] == "evil.png" or item["filename"] == "passwd.png", item["filename"]
        stored = store.media_file(sid, item["id"])[0]
        assert stored.parent == (store.root() / sid / "media").resolve()
        assert stored.name == f"{item['id']}.png"  # file name on disk never comes from the client
    assert not (store.root().parent / "evil.png").exists()
    assert not (store.root() / "evil.png").exists()
    assert len(list((store.root() / sid / "media").iterdir())) == 4  # nothing else leaked into the store


@needs_ffmpeg
def test_video_guards(tmp_path: Path, mp4: Path) -> None:
    sid = _sess()["id"]
    good = mp4.read_bytes()
    assert _upload(sid, tmp_path, good, "ok.mp4")["kind"] == "video"
    _expect(415, _upload, sid, tmp_path, good, "ok.webm")                      # mp4 bytes, webm name
    _expect(415, _upload, sid, tmp_path, good, "ok.png")
    # right magic, unreadable body: ffprobe refuses
    _expect(415, _upload, sid, tmp_path, b"\0\0\0\x18ftypmp42" + b"\0" * 64, "junk.mp4")
    _expect(415, _upload, sid, tmp_path, b"\x1a\x45\xdf\xa3" + b"\0" * 64, "junk.webm")
    assert len(store.get_session(sid)["media"]) == 1


@needs_ffmpeg
def test_webm_ok(tmp_path: Path) -> None:
    sid = _sess()["id"]
    w = make_video(tmp_path / "c.webm", 1.0)
    item = _upload(sid, tmp_path, w.read_bytes(), "c.webm")
    assert item["content_type"] == "video/webm" and item["duration_s"] > 0


@needs_ffmpeg
def test_video_over_60_seconds(tmp_path: Path) -> None:
    sid = _sess()["id"]
    long = make_video(tmp_path / "long.mp4", 61.0)
    _expect(413, _upload, sid, tmp_path, long.read_bytes(), "long.mp4")
    assert store.get_session(sid)["media"] == []
    assert not list((store.root() / sid / "media").iterdir())


@needs_ffmpeg
def test_video_at_limit_ok(tmp_path: Path) -> None:
    sid = _sess()["id"]
    ok = make_video(tmp_path / "sixty.mp4", 59.0)
    assert _upload(sid, tmp_path, ok.read_bytes(), "sixty.mp4")["duration_s"] < 60



def test_telemetry_summary_is_computed(tmp_path: Path) -> None:
    sid = _sess()["id"]
    p = tmp_path / "t.part"
    p.write_bytes(SAMPLE_JSONL.read_bytes())
    item = store.add_telemetry(sid, p, "run.jsonl")
    assert item["summary"]["fights"] == 2 and item["summary"]["cards_played"] == 4
    assert item["run_id"].startswith("run-7-") and item["summary"]["malformed_lines"] >= 1


def test_telemetry_guards(tmp_path: Path) -> None:
    sid = _sess()["id"]

    def up(data: bytes, name: str | None = "r.jsonl"):
        p = tmp_path / "t.part"
        p.write_bytes(data)
        return store.add_telemetry(sid, p, name)

    _expect(400, up, b"")
    _expect(415, up, jsonl_lines({"event": "run_start"}), "r.txt")
    _expect(415, up, jsonl_lines({"event": "run_start"}), "r.json")
    _expect(415, up, b'{"event": "x"}\n\x00\x01', "r.jsonl")  # binary
    assert up(jsonl_lines({"event": "run_start"}), "../../r.jsonl")["filename"] == "r.jsonl"
    assert up(b"garbage only\n", None)["filename"] == "run.jsonl"  # tolerated, default name
    assert up(b"\n", "blank.jsonl")["filename"] == "blank.jsonl"
    assert len(store.get_session(sid)["telemetry"]) == 3


def test_telemetry_size_limit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sid = _sess()["id"]
    monkeypatch.setattr(store.media, "TELEMETRY_MAX", 100)
    p = tmp_path / "big.part"
    p.write_bytes(b'{"event": "a"}\n' * 20)
    _expect(413, store.add_telemetry, sid, p, "big.jsonl")


def test_auto_import_newest(tmp_path: Path) -> None:
    tdir = tmp_path / "tele"
    tdir.mkdir()
    sid = _sess()["id"]
    _expect(404, store.add_telemetry, sid, None, None, auto=True)  # empty folder
    old, new = tdir / "old.jsonl", tdir / "new.jsonl"
    old.write_text('{"event": "run_start", "run_id": "old-run"}\n')
    new.write_bytes(SAMPLE_JSONL.read_bytes())
    os.utime(old, (1_000, 1_000))
    os.utime(new, (2_000, 2_000))
    cands = store.telemetry_candidates()
    assert [r["path_name"] for r in cands["runs"]] == ["new.jsonl", "old.jsonl"]
    item = store.add_telemetry(sid, None, None, auto=True)
    assert item["filename"] == "new.jsonl"
    assert new.exists()  # the game's own log is copied, never moved
    assert (store.root() / sid / "telemetry" / f"{item['id']}.jsonl").read_bytes() == SAMPLE_JSONL.read_bytes()


# ------------------------------------------------------------ ids


BAD_IDS = ["", "../x", "..", "A" * 32, "g" * 32, "0" * 31, "0" * 33, "0" * 32 + "/", "0" * 32 + "\n",
           "../" + "0" * 29, "%2e%2e", "0" * 30 + "..", None, 5]


@pytest.mark.parametrize("bad", BAD_IDS)
def test_bad_session_ids(bad, tmp_path: Path) -> None:
    for fn, args in ((store.get_session, ()), (store.update_session, ({},)), (store.delete_session, ()),
                     (store.media_file, ("0" * 12,)), (store.telemetry_summary, ("0" * 12,))):
        _expect(404, fn, bad, *args)
    _expect(404, store.delete_media, bad, "0" * 12)
    p = make_png(tmp_path / "x.part")
    _expect(404, store.add_media, bad, p, "a.png", None, None)


@pytest.mark.parametrize("bad", ["", "..", "A" * 12, "g" * 12, "0" * 11, "0" * 13, "../" + "0" * 9, "0" * 11 + "/", None])
def test_bad_item_ids(bad) -> None:
    sid = _sess()["id"]
    _expect(404, store.patch_media, sid, bad, {})
    _expect(404, store.delete_media, sid, bad)
    _expect(404, store.media_file, sid, bad)
    _expect(404, store.telemetry_summary, sid, bad)
    _expect(404, store.delete_telemetry, sid, bad)


def test_unknown_but_wellformed_ids_404() -> None:
    sid = _sess()["id"]
    _expect(404, store.get_session, "0" * 32)
    _expect(404, store.patch_media, sid, "0" * 12, {})
    _expect(404, store.delete_telemetry, sid, "0" * 12)
    _expect(404, store.media_file, sid, "0" * 12)


def test_session_dir_symlink_escape_not_followed(tmp_path: Path, data_dir: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "session.json").write_text("{}")
    store.root()
    (data_dir / ("a" * 32)).symlink_to(outside)
    _expect(404, store.get_session, "a" * 32)


# ------------------------------------------------------------ compare / reindex


def test_compare_aggregates() -> None:
    _sess(build={"commit": "c1"}, prototype="PA", scores={"fun": 4, "clarity": 6})
    _sess(build={"commit": "c1"}, prototype="PA", scores={"fun": 8})
    _sess(build={"version": "v9"}, prototype="PB", scores={"fun": 10, "pacing": 2})
    _sess(prototype="PB")  # no build, no scores
    by_build = store.compare("build", "fun")
    assert by_build["group"] == "build" and by_build["metric"] == "fun"
    g = {e["key"]: e for e in by_build["groups"]}
    assert set(g) == {"c1", "v9", "(none)"}
    assert g["c1"]["sessions"] == 2 and g["c1"]["n"] == 2
    assert g["c1"]["mean"]["fun"] == 6.0 and g["c1"]["min"]["fun"] == 4 and g["c1"]["max"]["fun"] == 8
    assert g["c1"]["mean"]["clarity"] == 6.0 and g["c1"]["mean"]["pacing"] is None
    assert g["c1"]["mean"]["avg"] == 6.5  # (5 + 8) / 2
    assert g["(none)"]["n"] == 0 and g["(none)"]["mean"]["fun"] is None
    by_proto = {e["key"]: e for e in store.compare("prototype", "avg")["groups"]}
    assert set(by_proto) == {"PA", "PB"} and by_proto["PB"]["sessions"] == 2 and by_proto["PB"]["n"] == 1
    assert by_proto["PB"]["mean"]["avg"] == 6.0
    _expect(400, store.compare, "tester", "fun")
    _expect(400, store.compare, "build", "bogus")
    assert store.compare("build", "avg")["groups"]


def test_compare_empty() -> None:
    assert store.compare("build", "avg")["groups"] == []


def test_reindex_rebuilds_from_session_json(data_dir: Path) -> None:
    a = _sess(tester="t1", scores={"fun": 5})["id"]
    b = _sess(tester="t2")["id"]
    (data_dir / "playtests.db").unlink()
    store._DB_READY.clear()
    assert store.list_sessions({})["total"] == 2  # a fresh db rebuilds itself
    # stale index: drop rows, then an explicit reindex restores them
    conn = sqlite3.connect(data_dir / "playtests.db")
    conn.execute("DELETE FROM sessions")
    conn.commit()
    conn.close()
    assert store.list_sessions({})["total"] == 0
    assert store.reindex() == {"sessions": 2}
    assert {s["id"] for s in store.list_sessions({})["sessions"]} == {a, b}
    # junk folders and corrupt/mismatched session.json are skipped, not fatal
    (data_dir / "not-an-id").mkdir()
    bad = data_dir / ("b" * 32)
    bad.mkdir()
    (bad / "session.json").write_text("{not json")
    mis = data_dir / ("c" * 32)
    mis.mkdir()
    (mis / "session.json").write_text(json.dumps({"id": "d" * 32}))
    assert store.reindex() == {"sessions": 2}
    assert store.list_sessions({"tester": ["t1"]})["sessions"][0]["score_avg"] == 5.0


def test_reindex_on_empty_store() -> None:
    assert store.reindex() == {"sessions": 0}


def test_session_json_is_truth_for_get(data_dir: Path) -> None:
    sid = _sess(tester="t1")["id"]
    path = data_dir / sid / "session.json"
    data = json.loads(path.read_text())
    data["tester"] = "edited"
    path.write_text(json.dumps(data))
    assert store.get_session(sid)["tester"] == "edited"
    path.write_text("{broken")
    _expect(500, store.get_session, sid)


def test_nothing_written_into_repo(data_dir: Path) -> None:
    from rp_host import HOST as REPO_ROOT

    sid = _sess()["id"]
    assert data_dir.resolve() in (data_dir / sid).resolve().parents
    assert REPO_ROOT.resolve() not in data_dir.resolve().parents
    assert os.environ["ROGUE_PLAY_PLAYTESTS_DIR"] == str(data_dir)


def _fake_mp4(path: Path) -> Path:
    path.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 64)
    return path


def test_slow_probe_does_not_hold_store_lock(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import threading

    sid = _sess(tester="t1", prototype="PA")["id"]
    entered, release = threading.Event(), threading.Event()

    def slow_probe(_path):
        entered.set()
        assert release.wait(10)
        return 2.0

    monkeypatch.setattr(store.media, "_probe_duration", slow_probe)
    monkeypatch.setattr(store.media, "_thumbnail", lambda video, out, duration: out.write_bytes(b"jpg") and True)
    src = _fake_mp4(tmp_path / "up.part")
    result: dict = {}
    worker = threading.Thread(target=lambda: result.update(item=store.add_media(sid, src, "c.mp4", None, None)))
    worker.start()
    assert entered.wait(10)
    done = threading.Event()

    def others():
        store.list_sessions({})
        store.get_session(sid)
        store.create_session({"tester": "t2", "prototype": "PB"})
        done.set()

    other = threading.Thread(target=others)
    other.start()
    try:
        assert done.wait(5), "store operations blocked behind a slow probe"
    finally:
        release.set()
        worker.join(10)
        other.join(10)
    item = result["item"]
    assert item["kind"] == "video" and item["thumb"] and item["duration_s"] == 2.0
    folder = store.root() / sid / "media"
    assert sorted(p.name for p in folder.iterdir()) == sorted([f"{item['id']}.mp4", f"{item['id']}.thumb.jpg"])
    assert not src.exists()
    assert [m["id"] for m in store.get_session(sid)["media"]] == [item["id"]]


def test_failed_probe_or_save_leaves_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sid = _sess(tester="t1", prototype="PA")["id"]
    monkeypatch.setattr(store.media, "_probe_duration", lambda _p: 3.0)
    monkeypatch.setattr(store.media, "_thumbnail", lambda video, out, duration: out.write_bytes(b"jpg") and True)
    src = _fake_mp4(tmp_path / "a.part")

    def boom(_session):
        raise OSError("disk full")

    real_save = store._save
    monkeypatch.setattr(store.media, "_save", boom)
    with pytest.raises(OSError):
        store.add_media(sid, src, "c.mp4", None, None)
    media = store.root() / sid / "media"
    assert not media.exists() or list(media.iterdir()) == []
    assert list(tmp_path.glob("a.part.thumb.jpg")) == []
    monkeypatch.setattr(store.media, "_save", real_save)
    assert store.get_session(sid)["media"] == []

    # probe failure and too-long video: no thumbnail temp is left, no media recorded
    src2 = _fake_mp4(tmp_path / "b.part")
    monkeypatch.setattr(store.media, "_probe_duration", lambda _p: store.VIDEO_SECONDS_MAX + 1)
    assert _expect(413, store.add_media, sid, src2, "c.mp4", None, None)
    assert list(tmp_path.glob("*.thumb.jpg")) == []


def test_session_deleted_during_probe_cleans_thumbnail(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sid = _sess(tester="t1", prototype="PA")["id"]

    def probe_then_delete(_p):
        store.delete_session(sid)
        return 1.0

    monkeypatch.setattr(store.media, "_probe_duration", probe_then_delete)
    monkeypatch.setattr(store.media, "_thumbnail", lambda video, out, duration: out.write_bytes(b"jpg") and True)
    src = _fake_mp4(tmp_path / "c.part")
    assert _expect(404, store.add_media, sid, src, "c.mp4", None, None)
    assert list(tmp_path.glob("c.part.thumb.jpg")) == []
