"""Contract test: every HTTP route in android/ ControlClient matches control/src/server/routes.py."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from src.server import routes

REPO_ROOT = Path(__file__).resolve().parents[2]
ANDROID_DIR = REPO_ROOT / "android" / "rogue-play"
CLIENT_KT = (
    ANDROID_DIR
    / "app"
    / "src"
    / "main"
    / "kotlin"
    / "com"
    / "rogueplay"
    / "remote"
    / "network"
    / "ControlClient.kt"
)
MANIFEST_XML = ANDROID_DIR / "app" / "src" / "main" / "AndroidManifest.xml"

_REQ_CALL = re.compile(r'request\(\s*"([A-Z]+)"\s*,\s*"(/[^"]+)"')
_PARAM_INTERP = re.compile(r"\$[A-Za-z_][A-Za-z0-9_]*")


def _route_regex(route_path: str) -> re.Pattern[str]:
    pattern = re.sub(r"\{[^}]+\}", r"[^/]+", route_path)
    return re.compile(rf"^{pattern}$")


class AndroidRouteContractTests(unittest.TestCase):
    def test_every_android_control_client_route_exists_in_server_routes(self) -> None:
        self.assertTrue(CLIENT_KT.is_file(), f"missing {CLIENT_KT}")
        text = CLIENT_KT.read_text(encoding="utf-8")
        # Collect literal request("METHOD", "/path") calls plus the dynamic /bus/questions path.
        calls: list[tuple[str, str]] = []
        for method, raw_path in _REQ_CALL.findall(text):
            path_only = raw_path.split("?", 1)[0]
            sample_path = _PARAM_INTERP.sub("0" * 32, path_only)
            calls.append((method, sample_path))
        if '"/bus/questions"' in text:
            calls.append(("GET", "/bus/questions"))
        self.assertGreaterEqual(len(calls), 8, f"expected >= 8 routes, found {calls}")

        compiled = [(r.method, r.path, _route_regex(r.path)) for r in routes.ROUTES]
        for method, sample_path in calls:
            matched = any(
                (rm in (method, "*")) and rx.fullmatch(sample_path) for rm, _, rx in compiled
            )
            self.assertTrue(
                matched,
                f"Android ControlClient calls {method} {sample_path}, which is not in control routes.ROUTES",
            )

    def test_android_uses_json_only_no_graphql_and_no_gradle_caches(self) -> None:
        kt_files = list(ANDROID_DIR.rglob("*.kt"))
        self.assertGreaterEqual(len(kt_files), 10)
        for path in kt_files:
            self.assertNotIn("graphql", path.read_text(encoding="utf-8").lower(), str(path))
        self.assertFalse(
            (ANDROID_DIR / "app" / ".gradle").exists(),
            "app/.gradle cache files must never be committed",
        )
        manifest = MANIFEST_XML.read_text(encoding="utf-8")
        self.assertIn('android:allowBackup="false"', manifest)
        self.assertIn("network_security_config", manifest)


if __name__ == "__main__":
    unittest.main()
