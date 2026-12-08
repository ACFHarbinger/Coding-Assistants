"""Serialized stdio catalog calls; the HTTP process never imports the pipeline."""

from __future__ import annotations

import json
import os
import selectors
import subprocess
import threading
import time

from common.paths import repo_root

from src.shared.errors import JobError
from src.supervise.broker import pipeline_command, worker_environment
from src.supervise.store import database_path


class CatalogBridge:
    def __init__(self, *, database=None, command=None, timeout=150):
        database = database or database_path()
        self.command = command or [*pipeline_command(), "catalog-broker"]
        self.env = worker_environment(database)
        self.env["ROGUE_PLAY_HOT"] = str(database.parent)
        self.timeout = timeout
        self.process = None
        self._lock = threading.Lock()
        self._closed = False

    def call(self, operation: str, **args):
        with self._lock:
            if self._closed:
                raise JobError("catalog bridge closed", 503)
            try:
                if self.process is None:
                    self.process = subprocess.Popen(
                        self.command, env=self.env, cwd=repo_root() / "pipeline",
                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                        bufsize=0, start_new_session=True,
                    )
                payload = (json.dumps({"op": operation, "args": args}, allow_nan=False) + "\n").encode()
                deadline = time.monotonic() + self.timeout
                view = memoryview(payload)
                fd = self.process.stdin.fileno()
                os.set_blocking(fd, False)
                with selectors.DefaultSelector() as selector:
                    selector.register(fd, selectors.EVENT_WRITE)
                    while view:
                        remaining = deadline - time.monotonic()
                        if remaining <= 0 or not selector.select(remaining):
                            raise TimeoutError("catalog request timeout")
                        try:
                            written = os.write(fd, view[:65536])
                        except BlockingIOError:
                            continue
                        if not written:
                            raise OSError("catalog pipe closed")
                        view = view[written:]
                data = bytearray()
                with selectors.DefaultSelector() as selector:
                    selector.register(self.process.stdout, selectors.EVENT_READ)
                    while not data.endswith(b"\n"):
                        remaining = deadline - time.monotonic()
                        if remaining <= 0 or not selector.select(remaining):
                            raise TimeoutError("catalog bridge timeout")
                        chunk = os.read(self.process.stdout.fileno(), 65536)
                        if not chunk:
                            raise OSError("catalog worker exited")
                        data.extend(chunk)
                        if len(data) > 16 * 1024 * 1024:
                            raise ValueError("catalog response too large")
                result = json.loads(data)
                if not isinstance(result, dict) or not isinstance(result.get("ok"), bool):
                    raise TypeError("invalid catalog response")
            except (OSError, ValueError, TypeError, TimeoutError) as exc:
                # A half-consumed stream cannot be reused; the worker holds no GPU or
                # lease, so discard it and let the next call spawn a fresh one.
                self._discard()
                raise JobError("catalog bridge communication failed; retry", 503) from exc
            if not result["ok"]:
                status = result.get("status", 400)
                raise JobError(result.get("error", "catalog request failed"), status)
            return result["result"]

    def _discard(self):
        process, self.process = self.process, None
        if process is None:
            return
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        process.stdin.close()
        process.stdout.close()

    def close(self):
        with self._lock:
            self._closed = True
            self._discard()
