"""Shared test helpers: a temporary CA_HOME and a server on 127.0.0.1, port 0."""

from __future__ import annotations

import http.client
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src.agents import events
from src.server.serving import serve


class TempHome(unittest.TestCase):
    """Every test gets its own CA_HOME and a fresh event log."""

    def setUp(self) -> None:
        super().setUp()
        tmp = tempfile.TemporaryDirectory(prefix="ca-control-test-")
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        patcher = mock.patch.dict(os.environ, {"CA_HOME": tmp.name})
        patcher.start()
        self.addCleanup(patcher.stop)
        events.reset()


class ServerCase(TempHome):
    """Starts a server for the test and stops it afterwards."""

    def start(self, rows=None, params=None, **options):
        server = serve("127.0.0.1", 0, rows=rows, params=params, **options)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.server = server
        self.port = server.server_address[1]
        return server

    def call(self, method: str, path: str, body=None, *, token: str | None = None,
             headers: dict | None = None, timeout: float = 10.0):
        """(status, headers, decoded JSON or None)."""
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        try:
            sent = dict(headers or {})
            if token is not None:
                sent["Authorization"] = f"Bearer {token}"
            data = None
            if body is not None:
                data = body if isinstance(body, bytes) else json.dumps(body).encode()
                sent.setdefault("Content-Type", "application/json")
            connection.request(method, path, body=data, headers=sent)
            response = connection.getresponse()
            raw = response.read()
            payload = json.loads(raw) if raw and "json" in response.getheader("Content-Type", "") else None
            return response.status, response, payload
        finally:
            connection.close()
