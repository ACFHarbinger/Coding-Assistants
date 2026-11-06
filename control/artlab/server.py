"""Loopback HTTP desk for queue, edit, and human keep or reject."""

from __future__ import annotations

import argparse
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from artlab.jobs import (
    JobError,
    attach_image,
    create_job,
    decide_job,
    edit_job,
    get_job,
    image_bytes,
    list_jobs,
    record_comfy,
    undo_job,
    workflow_names,
)
from artlab.presets import describe_presets

_STUDIO = Path(__file__).with_name("studio.html")
_JOB_PATH = re.compile(r"^/jobs/([a-f0-9]{32})(?:/(image|edit|undo|decision|comfy))?$")
_JSON_LIMIT = 65_536
_IMAGE_LIMIT = 32 * 1024 * 1024
_LOOPBACK = {"127.0.0.1", "localhost", "::1"}


class ArtLabHandler(BaseHTTPRequestHandler):
    server_version = "RoguePlayArtLab/1.0"

    def do_GET(self) -> None:  # noqa: N802 — stdlib name
        self._dispatch("GET")

    def do_POST(self) -> None:  # noqa: N802 — stdlib name
        self._dispatch("POST")

    def log_message(self, fmt: str, *args: object) -> None:
        # Loopback desk: keep the terminal readable during a review session.
        return

    def _dispatch(self, method: str) -> None:
        try:
            path = urlparse(self.path).path
            if ".." in path or "\\" in path:
                raise JobError("not found", 404)
            if method == "GET" and path == "/":
                self._send(200, _STUDIO.read_bytes(), "text/html; charset=utf-8")
                return
            if method == "GET" and path == "/health":
                self._send(200, {"ok": True, "service": "rogue-play-artlab"})
                return
            if method == "GET" and path == "/workflows":
                self._send(200, {"workflows": workflow_names()})
                return
            if method == "GET" and path == "/presets":
                self._send(200, {"presets": describe_presets()})
                return
            if method == "GET" and path == "/jobs":
                self._send(200, {"jobs": list_jobs()})
                return
            if method == "POST" and path == "/jobs":
                body = self._read_json()
                created = create_job(
                    workflow=body.get("workflow"),
                    prompt=body.get("prompt"),
                    seed=body.get("seed"),
                    asset_id=body.get("asset_id") or None,
                )
                self._send(201, created)
                return
            match = _JOB_PATH.fullmatch(path)
            if match is None:
                raise JobError("not found", 404)
            job_id, action = match.group(1), match.group(2)
            self._job(method, job_id, action)
        except JobError as exc:
            self._send(exc.status, {"error": str(exc)})
        except Exception:
            self._send(500, {"error": "internal error"})

    def _job(self, method: str, job_id: str, action: str | None) -> None:
        if method == "GET" and action is None:
            self._send(200, get_job(job_id))
            return
        if method == "GET" and action == "image":
            self._send(200, image_bytes(job_id), "image/png")
            return
        if method == "POST" and action == "image":
            self._send(200, attach_image(job_id, self._read_bytes()))
            return
        if method == "POST" and action == "edit":
            body = self._read_json()
            self._send(
                200,
                edit_job(
                    job_id,
                    x=body.get("x"),
                    y=body.get("y"),
                    w=body.get("w"),
                    h=body.get("h"),
                    rotate_degrees=body.get("rotate"),
                ),
            )
            return
        if method == "POST" and action == "undo":
            self._send(200, undo_job(job_id))
            return
        if method == "POST" and action == "decision":
            body = self._read_json()
            self._send(
                200,
                decide_job(job_id, decision=str(body.get("decision") or ""), note=str(body.get("note") or "")),
            )
            return
        if method == "POST" and action == "comfy":
            body = self._read_json()
            url = body.get("url")
            self._send(200, record_comfy(job_id, url if isinstance(url, str) and url else None))
            return
        raise JobError("not found", 404)

    def _read_json(self) -> dict:
        raw = self._read_limited(_JSON_LIMIT)
        if not raw:
            return {}
        try:
            value = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise JobError("body must be JSON") from exc
        if not isinstance(value, dict):
            raise JobError("body must be a JSON object")
        return value

    def _read_bytes(self) -> bytes:
        return self._read_limited(_IMAGE_LIMIT)

    def _read_limited(self, limit: int) -> bytes:
        try:
            length = int(self.headers.get("Content-Length", "0") or 0)
        except ValueError as exc:
            raise JobError("bad content length") from exc
        if length < 0 or length > limit:
            raise JobError("body is too large", 413)
        return self.rfile.read(length) if length else b""

    def _send(self, status: int, body: bytes | dict, content_type: str = "application/json; charset=utf-8") -> None:
        data = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)


def serve(host: str = "127.0.0.1", port: int = 8877) -> ThreadingHTTPServer:
    if host not in _LOOPBACK:
        raise SystemExit("art desk binds to loopback only")
    server = ThreadingHTTPServer((host, port), ArtLabHandler)
    thread = threading.Thread(target=server.serve_forever, name="artlab", daemon=True)
    thread.start()
    return server


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Serve the Rogue Play art desk on loopback.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8877)
    args = parser.parse_args(argv)
    if args.host not in _LOOPBACK:
        raise SystemExit("art desk binds to loopback only")
    server = ThreadingHTTPServer((args.host, args.port), ArtLabHandler)
    bound_host, bound_port = server.server_address[:2]
    print(f"art desk http://{bound_host}:{bound_port}/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("art desk stopped", flush=True)
    finally:
        server.server_close()
