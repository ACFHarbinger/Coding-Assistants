"""Playtests over a real loopback server (same pattern as test_request_gate.py): auth, uploads, Range.

Real server on a free port, tmp data roots, real ffmpeg for video. Nothing is mocked.
"""

from __future__ import annotations

import http.client
import json
import urllib.parse
from pathlib import Path

from rp_host import package

pytest = package("pytest")
from src.server import serve
from src.server.accounts import bootstrap_overseer, save_account

from _playtests_util import HAVE_FFMPEG, SAMPLE_JSONL, make_png, make_video


class Client:
    def __init__(self, server, token: str | None) -> None:
        self.host, self.port = server.server_address[:2]
        self.token = token

    def req(self, method: str, path: str, body: bytes | dict | None = None, headers: dict | None = None,
            ctype: str | None = None, token: str | None | bool = True):
        h = dict(headers or {})
        tok = self.token if token is True else token
        if tok:
            h["Authorization"] = "Bearer " + tok
        data = body
        if isinstance(body, dict):
            data, ctype = json.dumps(body).encode(), ctype or "application/json"
        if ctype:
            h["Content-Type"] = ctype
        conn = http.client.HTTPConnection(self.host, self.port, timeout=30)
        try:
            conn.request(method, path, body=data, headers=h)
            resp = conn.getresponse()
            raw = resp.read()
            return resp.status, dict(resp.getheaders()), raw
        finally:
            conn.close()

    def json(self, method: str, path: str, body=None, **kw):
        status, _h, raw = self.req(method, path, body, **kw)
        try:
            return status, json.loads(raw)
        except ValueError:
            return status, {"raw": raw}


@pytest.fixture()
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("ROGUE_PLAY_DATA", str(tmp_path / "data"))
    monkeypatch.setenv("ROGUE_PLAY_HOT", str(tmp_path / "hot"))
    monkeypatch.setenv("ROGUE_PLAY_PLAYTESTS_DIR", str(tmp_path / "pt"))
    monkeypatch.setenv("ROGUE_PLAY_TELEMETRY_DIR", str(tmp_path / "tele"))
    (tmp_path / "tele").mkdir()
    overseer = bootstrap_overseer("boss")
    partner = save_account("pal", "partner")["token"]
    server = serve("127.0.0.1", 0)
    try:
        yield {"c": Client(server, overseer), "partner": Client(server, partner), "anon": Client(server, None),
               "tmp": tmp_path, "server": server}
    finally:
        server.shutdown()
        server.server_close()


def _new(c: Client) -> str:
    status, s = c.json("POST", "/playtests/sessions", {"tester": "t1", "prototype": "PA", "scores": {"fun": 7}})
    assert status == 201
    return s["id"]


def test_requires_overseer_role_on_every_method(env) -> None:
    c, partner, anon = env["c"], env["partner"], env["anon"]
    sid = _new(c)
    png = make_png(env["tmp"] / "a.png").read_bytes()
    status, item = c.json("POST", f"/playtests/sessions/{sid}/media", png, headers={"X-File-Name": "a.png"}, ctype="image/png")
    assert status == 201
    routes = [("GET", "/playtests/sessions"), ("POST", "/playtests/sessions"), ("GET", f"/playtests/sessions/{sid}"),
              ("PATCH", f"/playtests/sessions/{sid}"), ("DELETE", f"/playtests/sessions/{sid}"),
              ("GET", f"/playtests/sessions/{sid}/media/{item['id']}"),
              ("GET", f"/playtests/sessions/{sid}/media/{item['id']}?thumb=1"),
              ("POST", f"/playtests/sessions/{sid}/media"), ("POST", f"/playtests/sessions/{sid}/telemetry"),
              ("GET", "/playtests/telemetry/candidates"), ("GET", "/playtests/compare"), ("POST", "/playtests/reindex")]
    for method, path in routes:
        body = {} if method in {"POST", "PATCH"} else None
        assert partner.req(method, path, body)[0] == 403, (method, path)
        assert anon.req(method, path, body)[0] == 401, (method, path)
    # HEAD on the media file is gated too
    assert partner.req("HEAD", f"/playtests/sessions/{sid}/media/{item['id']}")[0] == 403
    assert anon.req("HEAD", f"/playtests/sessions/{sid}/media/{item['id']}")[0] == 401
    # the session survived every refused request
    assert c.json("GET", f"/playtests/sessions/{sid}")[0] == 200
    assert not (env["tmp"] / "pt" / sid / "media" / "x").exists()


def test_no_token_in_query_accepted(env) -> None:
    c = env["c"]
    sid = _new(c)
    png = make_png(env["tmp"] / "a.png").read_bytes()
    _s, item = c.json("POST", f"/playtests/sessions/{sid}/media", png, headers={"X-File-Name": "a.png"}, ctype="image/png")
    q = urllib.parse.quote(c.token)
    assert env["anon"].req("GET", f"/playtests/sessions/{sid}/media/{item['id']}?token={q}")[0] == 401


def test_crud_over_http(env) -> None:
    c = env["c"]
    sid = _new(c)
    assert c.json("GET", "/playtests/sessions")[1]["total"] == 1
    status, s = c.json("PATCH", f"/playtests/sessions/{sid}", {"notes": "hi", "status": "final"})
    assert status == 200 and s["notes"] == "hi"
    assert c.json("PATCH", f"/playtests/sessions/{sid}", {"scores": {"fun": 99}})[0] == 400
    assert c.json("GET", f"/playtests/sessions/{'0' * 32}")[0] == 404
    assert c.json("GET", "/playtests/sessions/nothex")[0] == 404
    assert c.json("GET", f"/playtests/sessions/{sid}/../../x")[0] == 404
    assert c.json("GET", "/playtests/compare?group=build&metric=fun")[1]["groups"][0]["n"] == 1
    assert c.json("GET", "/playtests/compare?group=nope")[0] == 400
    assert c.json("POST", "/playtests/reindex")[1] == {"sessions": 1}
    assert c.json("POST", "/playtests/sessions", b"not json", ctype="application/json")[0] == 400
    assert c.json("DELETE", "/playtests/sessions")[0] in {404, 405}
    assert c.json("DELETE", f"/playtests/sessions/{sid}") == (200, {"deleted": True})
    assert c.json("GET", f"/playtests/sessions/{sid}")[0] == 404
    assert not (env["tmp"] / "pt" / sid).exists()


def test_image_upload_guards_over_http(env) -> None:
    c = env["c"]
    sid = _new(c)
    png = make_png(env["tmp"] / "a.png").read_bytes()
    path = f"/playtests/sessions/{sid}/media"
    ok = c.json("POST", path, png, headers={"X-File-Name": "a.png", "X-Caption": "hello%20there", "X-Timestamp": "4"}, ctype="image/png")
    assert ok[0] == 201 and ok[1]["caption"] == "hello there" and ok[1]["timestamp_s"] == 4
    assert c.json("POST", path, png, headers={"X-File-Name": "a.jpg"}, ctype="image/png")[0] == 415
    assert c.json("POST", path, b"<svg/>", headers={"X-File-Name": "a.svg"}, ctype="image/svg+xml")[0] == 415
    assert c.json("POST", path, b"<html></html>", headers={"X-File-Name": "a.html"}, ctype="text/html")[0] == 415
    assert c.json("POST", path, b"MZ\x90\x00" * 8, headers={"X-File-Name": "a.exe"}, ctype="application/octet-stream")[0] == 415
    assert c.json("POST", path, b"", headers={"X-File-Name": "a.png"}, ctype="image/png")[0] == 400
    assert c.json("POST", f"/playtests/sessions/{'1' * 32}/media", png, headers={"X-File-Name": "a.png"}, ctype="image/png")[0] == 404
    # traversal in the name header only ever changes the display name
    st, it = c.json("POST", path, png, headers={"X-File-Name": "..%2F..%2Fevil.png"}, ctype="image/png")
    assert st == 201 and it["filename"] == "evil.png"
    assert not (env["tmp"] / "evil.png").exists() and not (env["tmp"] / "pt" / "evil.png").exists()
    got = c.json("GET", f"/playtests/sessions/{sid}")[1]["media"]
    assert len(got) == 2
    # no partial files left in the scratch dir
    assert list((env["tmp"] / "pt" / ".tmp").iterdir()) == []


def test_oversize_declared_length_refused_before_reading(env) -> None:
    c = env["c"]
    sid = _new(c)
    conn = http.client.HTTPConnection(c.host, c.port, timeout=15)
    try:
        conn.putrequest("POST", f"/playtests/sessions/{sid}/media")
        conn.putheader("Authorization", "Bearer " + c.token)
        conn.putheader("Content-Type", "video/mp4")
        conn.putheader("Content-Length", str(500 * 1024 * 1024))
        conn.putheader("X-File-Name", "big.mp4")
        conn.endheaders()
        resp = conn.getresponse()
        assert resp.status == 413
        resp.read()
    finally:
        conn.close()
    conn = http.client.HTTPConnection(c.host, c.port, timeout=15)
    try:
        conn.putrequest("POST", f"/playtests/sessions/{sid}/telemetry")
        conn.putheader("Authorization", "Bearer " + c.token)
        conn.putheader("Content-Type", "application/octet-stream")
        conn.putheader("Content-Length", str(21 * 1024 * 1024))
        conn.endheaders()
        resp = conn.getresponse()
        assert resp.status == 413
        resp.read()
    finally:
        conn.close()
    assert c.json("GET", f"/playtests/sessions/{sid}")[1]["media"] == []


def test_missing_content_length_411(env) -> None:
    c = env["c"]
    sid = _new(c)
    conn = http.client.HTTPConnection(c.host, c.port, timeout=15)
    try:
        conn.putrequest("POST", f"/playtests/sessions/{sid}/media")
        conn.putheader("Authorization", "Bearer " + c.token)
        conn.putheader("Content-Type", "image/png")
        conn.endheaders()
        resp = conn.getresponse()
        assert resp.status == 411
    finally:
        conn.close()


def test_telemetry_upload_json_auto_and_delete(env) -> None:
    c = env["c"]
    sid = _new(c)
    base = f"/playtests/sessions/{sid}/telemetry"
    status, item = c.json("POST", base, SAMPLE_JSONL.read_bytes(), headers={"X-File-Name": "run.jsonl"}, ctype="application/octet-stream")
    assert status == 201 and item["filename"] == "run.jsonl"
    assert c.json("GET", f"{base}/{item['id']}/summary")[1] == item["summary"]
    assert c.json("POST", base, b"x", headers={"X-File-Name": "run.txt"}, ctype="text/plain")[0] == 415
    assert c.json("POST", base, {"auto": True})[0] == 404  # empty telemetry folder
    assert c.json("POST", base, {"nope": 1})[0] == 400
    (env["tmp"] / "tele" / "latest.jsonl").write_bytes(SAMPLE_JSONL.read_bytes())
    cands = c.json("GET", "/playtests/telemetry/candidates")[1]
    assert [r["path_name"] for r in cands["runs"]] == ["latest.jsonl"]
    status, auto = c.json("POST", base, {"auto": True})
    assert status == 201 and auto["filename"] == "latest.jsonl"
    assert c.json("DELETE", f"{base}/{item['id']}") == (200, {"deleted": True})
    assert c.json("GET", f"{base}/{item['id']}/summary")[0] == 404
    assert len(c.json("GET", f"/playtests/sessions/{sid}")[1]["telemetry"]) == 1


def test_range_and_head_on_image(env) -> None:
    c = env["c"]
    sid = _new(c)
    png = make_png(env["tmp"] / "a.png").read_bytes()
    _s, it = c.json("POST", f"/playtests/sessions/{sid}/media", png, headers={"X-File-Name": "a.png"}, ctype="image/png")
    url = f"/playtests/sessions/{sid}/media/{it['id']}"
    status, h, body = c.req("GET", url)
    assert status == 200 and body == png and h["Content-Type"] == "image/png"
    assert h["Accept-Ranges"] == "bytes" and h["X-Content-Type-Options"] == "nosniff"
    assert h["Cache-Control"].startswith("private")
    status, h, body = c.req("GET", url, headers={"Range": "bytes=0-7"})
    assert status == 206 and body == png[:8] and h["Content-Range"] == f"bytes 0-7/{len(png)}"
    status, h, body = c.req("GET", url, headers={"Range": "bytes=-4"})
    assert status == 206 and body == png[-4:]
    status, h, body = c.req("GET", url, headers={"Range": f"bytes={len(png) + 10}-"})
    assert status == 416 and h["Content-Range"] == f"bytes */{len(png)}"
    status, h, body = c.req("HEAD", url)
    assert status == 200 and body == b"" and h["Content-Length"] == str(len(png))
    assert c.req("GET", f"/playtests/sessions/{sid}/media/{'0' * 12}")[0] == 404
    assert c.req("GET", f"/playtests/sessions/{sid}/media/zzzzzzzzzzzz")[0] == 404


@pytest.mark.skipif(not HAVE_FFMPEG, reason="ffmpeg/ffprobe not installed")
def test_video_upload_range_and_limits(env) -> None:
    c = env["c"]
    sid = _new(c)
    mp4 = make_video(env["tmp"] / "c.mp4", 1.0).read_bytes()
    path = f"/playtests/sessions/{sid}/media"
    status, it = c.json("POST", path, mp4, headers={"X-File-Name": "c.mp4"}, ctype="video/mp4")
    assert status == 201 and it["kind"] == "video" and it["thumb"]
    url = f"{path}/{it['id']}"
    status, h, body = c.req("GET", url, headers={"Range": "bytes=0-99"})
    assert status == 206 and body == mp4[:100] and h["Content-Type"] == "video/mp4"
    assert h["Content-Range"] == f"bytes 0-99/{len(mp4)}"
    status, h, body = c.req("GET", url, headers={"Range": "bytes=100-"})
    assert status == 206 and body == mp4[100:]
    status, h, body = c.req("GET", url + "?thumb=1")
    assert status == 200 and h["Content-Type"] == "image/jpeg" and body[:3] == b"\xff\xd8\xff"
    long = make_video(env["tmp"] / "long.mp4", 61.0).read_bytes()
    assert c.json("POST", path, long, headers={"X-File-Name": "long.mp4"}, ctype="video/mp4")[0] == 413
    assert len(c.json("GET", f"/playtests/sessions/{sid}")[1]["media"]) == 1
    assert list((env["tmp"] / "pt" / ".tmp").iterdir()) == []


def test_cross_site_write_refused(env) -> None:
    c = env["c"]
    status, _h, _b = c.req("POST", "/playtests/sessions", {"tester": "x"}, headers={"Origin": "https://evil.example"})
    assert status == 403
    assert c.json("GET", "/playtests/sessions")[1]["total"] == 0


def test_delete_media_and_unknown_methods(env) -> None:
    c = env["c"]
    sid = _new(c)
    png = make_png(env["tmp"] / "a.png").read_bytes()
    _s, it = c.json("POST", f"/playtests/sessions/{sid}/media", png, headers={"X-File-Name": "a.png"}, ctype="image/png")
    url = f"/playtests/sessions/{sid}/media/{it['id']}"
    assert c.json("PATCH", url, {"caption": "c2"})[1]["caption"] == "c2"
    assert c.json("DELETE", url) == (200, {"deleted": True})
    assert c.req("GET", url)[0] == 404
    assert c.json("PUT", f"/playtests/sessions/{sid}", {})[0] in {404, 405}


def test_truncated_upload_leaves_no_temp_file_or_media(env) -> None:
    """Client hangs up mid-body (declared 5 MB, sends 1 KB): nothing is stored, no .part file remains."""
    import socket
    import time

    c = env["c"]
    sid = _new(c)
    sock = socket.create_connection((c.host, c.port), timeout=10)
    head = (f"POST /playtests/sessions/{sid}/media HTTP/1.1\r\nHost: x\r\nAuthorization: Bearer {c.token}\r\n"
            "X-File-Name: t.mp4\r\nContent-Length: 5000000\r\n\r\n")
    sock.sendall(head.encode() + b"\x00" * 1024)
    sock.close()
    tmp = env["tmp"] / "pt" / ".tmp"
    for _ in range(50):
        if not tmp.exists() or not list(tmp.iterdir()):
            break
        time.sleep(0.1)
    assert not tmp.exists() or list(tmp.iterdir()) == []
    assert c.json("GET", f"/playtests/sessions/{sid}")[1]["media"] == []


def _rss_mib() -> float:
    with open("/proc/self/status") as handle:
        for line in handle:
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) / 1024
    return 0.0


def _stream_zeros(c: Client, sid: str, declared: int, send: int, head: bytes = b"") -> tuple[int, int]:
    """POST ``declared`` bytes (a ``head`` then zero chunks from a generator) to the media route.

    Returns (status, bytes actually sent). Stops sending if the server answers early and hangs up."""
    import socket

    def body():
        yield head
        left = send - len(head)
        chunk = b"\x00" * (1 << 20)
        while left > 0:
            part = chunk[: min(len(chunk), left)]
            left -= len(part)
            yield part

    sock = socket.create_connection((c.host, c.port), timeout=60)
    sent = 0
    try:
        sock.sendall((f"POST /playtests/sessions/{sid}/media HTTP/1.1\r\nHost: {c.host}:{c.port}\r\n"
                      f"Authorization: Bearer {c.token}\r\nContent-Type: video/mp4\r\nX-File-Name: big.mp4\r\n"
                      f"Content-Length: {declared}\r\n\r\n").encode())
        try:
            for piece in body():
                sock.sendall(piece)
                sent += len(piece)
        except OSError:
            pass  # server answered 413 and closed without reading the rest
        try:
            sock.shutdown(socket.SHUT_WR)
        except OSError:
            pass
        raw = b""
        while b"\r\n" not in raw:
            try:
                got = sock.recv(4096)
            except OSError:
                break
            if not got:
                break
            raw += got
        return int(raw.split(b" ", 2)[1]), sent
    finally:
        sock.close()


def test_real_body_over_video_limit_is_413_and_leaves_nothing(env) -> None:
    from src.dashboard.playtests import store

    c = env["c"]
    sid = _new(c)
    over = store.VIDEO_MAX + 1
    before = _rss_mib()
    status, sent = _stream_zeros(c, sid, over, over, head=b"\x00\x00\x00\x18ftypmp42")
    assert status == 413
    assert _rss_mib() - before < 64
    pt = env["tmp"] / "pt"
    assert not (pt / ".tmp").exists() or list((pt / ".tmp").iterdir()) == []
    assert not (pt / sid / "media").exists() or list((pt / sid / "media").iterdir()) == []
    assert c.json("GET", f"/playtests/sessions/{sid}")[1]["media"] == []


@pytest.mark.skipif(not __import__("os").environ.get("ROGUE_PLAY_BIG_UPLOAD"),
                    reason="set ROGUE_PLAY_BIG_UPLOAD=1 to stream ~199 MiB through the server")
def test_real_199_mib_body_streams_without_memory_growth(env) -> None:
    """Just under the limit: fully streamed to a temp file, rejected as unreadable video, nothing remains."""
    import time

    c = env["c"]
    sid = _new(c)
    size = 199 * 1024 * 1024
    before, start = _rss_mib(), time.time()
    status, sent = _stream_zeros(c, sid, size, size, head=b"\x00\x00\x00\x18ftypmp42")
    elapsed = time.time() - start
    print(f"199 MiB upload: status {status}, sent {sent}, {elapsed:.1f}s, rss delta {_rss_mib() - before:.1f} MiB")
    assert sent == size
    assert status == 415
    assert _rss_mib() - before < 64
    pt = env["tmp"] / "pt"
    assert not (pt / ".tmp").exists() or list((pt / ".tmp").iterdir()) == []
    assert not (pt / sid / "media").exists() or list((pt / sid / "media").iterdir()) == []
