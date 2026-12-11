"""The ``[network]`` host keys (P14-SERVER-FINISH 2, plan D5): ``network.control_host`` and
``network.a2a_host`` in ``settings.toml``, loopback by default, set through ``PATCH /ca/settings``
and read through ``GET /ca/settings/network``. Rust has no such keys, so they stay out of the
effective-settings JSON, are written only once set, and a bad saved value reads as unset.

No socket here binds anything but 127.0.0.1 port 0: the A2A test records the host it was
asked for and binds loopback instead.
"""

from __future__ import annotations

import os
from unittest import mock

from src.agents import listeners
from src.agents.a2a import server as a2a_server
from src.agents.listeners import sockets
from src.agents.settings.model import DEFAULT_HOST
from test_settings_write_routes import WriteRoutesCase, call

_real_listen = sockets.listen


class NetworkHostsTest(WriteRoutesCase):
    def test_defaults_are_loopback_and_nothing_is_written(self) -> None:
        self.assertEqual(call("GET", "/ca/settings/network"),
                         {"control_host": "127.0.0.1", "a2a_host": "127.0.0.1"})
        self.assertEqual(DEFAULT_HOST, "127.0.0.1")
        self.assertFalse(self.path.exists())

    def test_patch_sets_both_hosts_saves_and_audits(self) -> None:
        before = call("PATCH", "/ca/settings", {"patch": {}})
        out = call("PATCH", "/ca/settings", {"patch": {"a2a_host": "0.0.0.0", "control_host": "::1"}})
        self.assertEqual(out, before)  # the effective JSON keeps Rust's shape
        self.assertEqual(call("GET", "/ca/settings/network"), {"control_host": "::1", "a2a_host": "0.0.0.0"})
        text = self.path.read_text()
        self.assertIn('[network]\ncontrol_host = "::1"\na2a_host = "0.0.0.0"\n', text)
        self.assertEqual(self.audit(), [("network.control_host", "global", "update"),
                                        ("network.a2a_host", "global", "update")])
        self.assertEqual(self.store().snapshot.host("a2a_host"), "0.0.0.0")

    def test_a_workspace_in_the_body_still_sets_the_global_host(self) -> None:
        out = call("PATCH", "/ca/settings", {"workspace": "/work/alpha", "patch": {"a2a_host": "192.168.1.5"}})
        self.assertEqual(out["workspace"], "/work/alpha")
        self.assertEqual(self.store().snapshot.a2a_host, "192.168.1.5")
        self.assertEqual(self.audit(), [("network.a2a_host", "global", "update")])

    def test_null_leaves_the_saved_host(self) -> None:
        call("PATCH", "/ca/settings", {"patch": {"a2a_host": "10.0.0.2"}})
        call("PATCH", "/ca/settings", {"patch": {"a2a_host": None, "backup_retention": 4}})
        self.assertEqual(self.store().snapshot.a2a_host, "10.0.0.2")
        self.assertEqual(self.audit(), [("network.a2a_host", "global", "update"),
                                        ("storage.backup_retention", "global", "update")])

    def test_bad_hosts_are_refused_and_nothing_is_saved(self) -> None:
        cases = {
            "localhost": "patch.a2a_host must be an IP address",
            "[::1]": "patch.a2a_host must be an IP address",
            "fe80::1%eth0": "patch.a2a_host must be an IP address",
            " 127.0.0.1": "patch.a2a_host must be an IP address",
            "": "patch.a2a_host must be an IP address",
            5: "patch.a2a_host must be a string or null",
        }
        for value, text in cases.items():
            with self.subTest(value=value):
                self.assertEqual(self.refused(400, "PATCH", "/ca/settings", {"patch": {"a2a_host": value}}), text)
        self.assertEqual(self.refused(400, "PATCH", "/ca/settings", {"patch": {"control_host": "x"}}),
                         "patch.control_host must be an IP address")
        # A refused host refuses the whole patch: the retention beside it is not saved either.
        self.refused(400, "PATCH", "/ca/settings", {"patch": {"backup_retention": 5, "a2a_host": "x"}})
        self.assertFalse(self.path.exists())
        self.assertEqual(self.audit(), [])

    def test_other_saves_never_add_the_network_table(self) -> None:
        call("PATCH", "/ca/settings", {"patch": {"backup_retention": 6}})
        self.assertNotIn("network", self.path.read_text())

    def test_a_bad_saved_value_reads_as_unset_and_is_kept_on_save(self) -> None:
        # Rust ignores [network], so a value it would load must load here too.
        self.path.write_text('schema_version = 1\n\n[storage]\nbackup_retention = 3\n\n'
                             '[network]\na2a_host = "lan-box"\ncontrol_host = 7\n')
        store = self.store()
        self.assertEqual(store.load.to_json(), {"status": "loaded"})
        self.assertEqual((store.snapshot.a2a_host, store.snapshot.control_host), (None, None))
        self.assertEqual(call("GET", "/ca/settings/network"),
                         {"control_host": "127.0.0.1", "a2a_host": "127.0.0.1"})
        call("PATCH", "/ca/settings", {"patch": {"backup_retention": 5}})
        text = self.path.read_text()
        self.assertIn('a2a_host = "lan-box"', text)
        self.assertIn("control_host = 7", text)
        call("PATCH", "/ca/settings", {"patch": {"a2a_host": "127.0.0.2"}})
        self.assertIn('a2a_host = "127.0.0.2"', self.path.read_text())

    def test_the_store_setter_checks_the_key_and_the_address(self) -> None:
        store = self.store()
        with self.assertRaisesRegex(Exception, "unknown network key"):
            store.set_network_host("tcp_host", "0.0.0.0")
        with self.assertRaisesRegex(Exception, "network.a2a_host must be an IP address"):
            store.set_network_host("a2a_host", "nope")


class A2aHostTest(WriteRoutesCase):
    """``start_a2a_server`` binds the saved host when the request names none."""

    def setUp(self) -> None:
        super().setUp()
        self.asked: list[tuple[str, int]] = []

        def record(host: str, port: int):
            self.asked.append((host, port))
            return _real_listen("127.0.0.1", 0)

        for patcher in (mock.patch.object(sockets, "listen", record),
                        mock.patch.object(a2a_server, "DEFAULT_A2A_PORT", 0),
                        mock.patch.dict(os.environ, {"CA_SECRET_BACKEND": "file", "CA_TCP_AUTH_TOKEN": "t"})):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.addCleanup(listeners.stop_all)
        store = self.store()
        store.set_a2a_enabled(True)
        store.save()

    def start(self, bind: str | None = None) -> str:
        listeners.stop_a2a_server()
        return listeners.start_a2a_server(bind, 0)

    def test_unset_binds_loopback(self) -> None:
        self.start()
        self.assertEqual(self.asked, [("127.0.0.1", 0)])

    def test_the_saved_host_is_used_and_bind_wins(self) -> None:
        call("PATCH", "/ca/settings", {"patch": {"a2a_host": "0.0.0.0"}})
        self.start()
        self.start("127.0.0.1")
        self.assertEqual(self.asked, [("0.0.0.0", 0), ("127.0.0.1", 0)])

    def test_port_5555_keeps_its_default(self) -> None:
        # D5: the saved A2A host does not move port 5555 off 0.0.0.0.
        call("PATCH", "/ca/settings", {"patch": {"a2a_host": "127.0.0.1"}})
        self.assertEqual(listeners.bind_address(), ("0.0.0.0", 5555))


if __name__ == "__main__":
    import unittest

    unittest.main()
