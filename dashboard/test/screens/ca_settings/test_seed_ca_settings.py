#!/usr/bin/env python3
"""The ca-settings seed script's URL guard: only a scratch loopback control, never a live port."""

from __future__ import annotations

import importlib.util
import pathlib
import unittest

_SPEC = importlib.util.spec_from_file_location(
    "seed_ca_settings", pathlib.Path(__file__).with_name("seed_ca_settings.py"))
seed = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(seed)


class ControlBaseTest(unittest.TestCase):
    def test_scratch_port_is_accepted(self) -> None:
        self.assertEqual(seed.control_base("http://127.0.0.1:41234"), "http://127.0.0.1:41234")
        self.assertEqual(seed.control_base("http://127.0.0.1:41234/"), "http://127.0.0.1:41234")

    def test_live_ports_are_refused_however_written(self) -> None:
        for url in ("http://127.0.0.1:8877", "http://127.0.0.1:8878", "http://127.0.0.1:5555",
                    "http://127.0.0.1:08878", "http://127.0.0.1:8877/", "http://127.0.0.1:0"):
            with self.subTest(url=url), self.assertRaises(SystemExit):
                seed.control_base(url)

    def test_anything_after_the_port_is_refused(self) -> None:
        for url in ("http://127.0.0.1:8878/x", "http://127.0.0.1:41234/x:1", "http://127.0.0.1:41234?a=1",
                    "http://127.0.0.1:41234#f"):
            with self.subTest(url=url), self.assertRaises(SystemExit):
                seed.control_base(url)

    def test_other_hosts_schemes_and_bad_ports_are_refused(self) -> None:
        for url in ("http://localhost:41234", "https://127.0.0.1:41234", "http://127.0.0.1",
                    "http://127.0.0.1:99999", "http://127.0.0.1:abc", "http://user@127.0.0.1:41234",
                    "http://127.0.0.2:41234"):
            with self.subTest(url=url), self.assertRaises(SystemExit):
                seed.control_base(url)

    def test_the_seed_never_prints_a_body(self) -> None:
        source = pathlib.Path(__file__).with_name("seed_ca_settings.py").read_text(encoding="utf-8")
        self.assertNotIn("print(body", source)
        self.assertNotIn("print(data", source)
        self.assertNotIn("FAKE_SECRET)", source.replace('"value": FAKE_SECRET}', ""))


if __name__ == "__main__":
    unittest.main()
