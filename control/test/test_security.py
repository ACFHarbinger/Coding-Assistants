"""The Host check with a configured host, without binding anything but loopback."""

from __future__ import annotations

import unittest
from types import SimpleNamespace

from src.server.security import _host_allowed, is_loopback


def stub(host: str, port: int = 8878, allowed=()):
    return SimpleNamespace(server_address=(host, port), configured_host=host, allowed_hosts=frozenset(allowed))


class HostCheckTest(unittest.TestCase):
    def test_loopback_server(self) -> None:
        server = stub("127.0.0.1")
        self.assertTrue(_host_allowed(server, "127.0.0.1:8878"))
        self.assertTrue(_host_allowed(server, "localhost:8878"))
        self.assertTrue(_host_allowed(server, "[::1]:8878"))
        self.assertFalse(_host_allowed(server, "localhost"))  # port 80
        self.assertFalse(_host_allowed(server, "evil.example:8878"))
        self.assertFalse(_host_allowed(server, "10.0.0.2:8878"))

    def test_configured_host(self) -> None:
        server = stub("192.168.1.5")
        self.assertTrue(_host_allowed(server, "192.168.1.5:8878"))
        self.assertTrue(_host_allowed(server, "localhost:8878"))
        self.assertFalse(_host_allowed(server, "192.168.1.5:9999"))
        self.assertFalse(_host_allowed(server, "192.168.1.6:8878"))
        self.assertFalse(_host_allowed(server, "rebound.evil.example:8878"))

    def test_configured_name_and_ipv6(self) -> None:
        self.assertTrue(_host_allowed(stub("workstation.lan"), "workstation.lan:8878"))
        self.assertTrue(_host_allowed(stub("fd00::5"), "[fd00::5]:8878"))
        self.assertFalse(_host_allowed(stub("fd00::5"), "[fd00::6]:8878"))

    def test_wildcard_accepts_addresses_not_names(self) -> None:
        for wildcard in ("0.0.0.0", "::"):
            server = stub(wildcard)
            self.assertTrue(_host_allowed(server, "192.168.1.5:8878"))
            self.assertTrue(_host_allowed(server, "[fe80::1]:8878"))
            self.assertFalse(_host_allowed(server, "evil.example:8878"))
            self.assertFalse(_host_allowed(server, "192.168.1.5:1"))

    def test_allowed_hosts(self) -> None:
        server = stub("0.0.0.0", allowed={"studio.lan", "proxy.example:443"})
        self.assertTrue(_host_allowed(server, "studio.lan:8878"))
        self.assertTrue(_host_allowed(server, "proxy.example:443"))
        self.assertFalse(_host_allowed(server, "studio.lan:9999"))

    def test_malformed(self) -> None:
        server = stub("127.0.0.1")
        for host in ("", "a b:8878", "user@127.0.0.1:8878", "127.0.0.1:99999999", "[::1"):
            self.assertFalse(_host_allowed(server, host), host)

    def test_is_loopback(self) -> None:
        for host in ("127.0.0.1", "localhost", "LOCALHOST", "::1", "[::1]", "127.0.0.2"):
            self.assertTrue(is_loopback(host), host)
        for host in ("0.0.0.0", "::", "192.168.1.5", "example.com", ""):
            self.assertFalse(is_loopback(host), host)


if __name__ == "__main__":
    unittest.main()
