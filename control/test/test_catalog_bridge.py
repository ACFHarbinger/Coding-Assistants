"""Offline HTTP-to-stdio catalog integration, permissions and real snapshot export."""

import concurrent.futures
import json
import os
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from unittest.mock import patch

from src.artlab.accounts import bootstrap_owner
from src.artlab.jobs import JobError, repo_root
from src.artlab.server import serve
from src.pipeline.broker import pipeline_command
from src.pipeline.catalog_bridge import CatalogBridge
from src.pipeline.store import JobStore

SEED = """
import base64,hashlib,os
from pathlib import Path
from rogue_play_pipeline.catalog.db import Catalog,default_path
root=Path(os.environ['ROGUE_PLAY_HOT'])
root.mkdir(parents=True,exist_ok=True)
png=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aTWQAAAAASUVORK5CYII=')
with Catalog(default_path()) as cat:
    for label,tags in [('a',['1girl','blue_hair']),('b',['1girl','yellow_hair']),('blocked',['1girl','loli'])]:
        blob=root/(label+'.png'); blob.write_bytes(png)
        cat.insert_image(dict(id=label,sha256=hashlib.sha256(label.encode()).hexdigest(),
            media_type='generated',source_site='owner',source_url='owner:'+label,
            author='owner',licence='owner',artist='owner',content_tier='T1',
            review_state='kept',adult_review={'state':'passed','by':'owner','at':'2026-11-14'},
            caption='1girl',blob_path=str(blob),bytes=len(png),created_at='2026-11-14T00:00:00Z',
            tags=[dict(tag=t,origin='site') for t in tags]))
    cat.insert_image(dict(id='large',sha256=hashlib.sha256(b'large').hexdigest(),media_type='still',
        source_site='owner',review_state='quarantine',caption='tag,'*40000))
"""
BROKER = """
import sys
from functools import partial
from types import SimpleNamespace
from rogue_play_pipeline.catalog.db import Catalog,default_path
from rogue_play_pipeline.catalog.broker import CatalogService,serve
from rogue_play_pipeline.datasets.import_folder import export_snapshot
fake=lambda p: SimpleNamespace(f_frsize=4096,f_bavail=1024**3,f_blocks=2*1024**3)
with Catalog(default_path()) as cat:
    serve(CatalogService(cat,exporter=partial(export_snapshot,statvfs=fake)),sys.stdin,sys.stdout)
"""


class CatalogBridgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        env = patch.dict(os.environ, {"ROGUE_PLAY_DATA": self.tmp.name,
                                     "ROGUE_PLAY_HOT": str(self.root / "hot"),
                                     "ROGUE_PLAY_COLD": str(self.root / "cold")})
        env.start()
        self.addCleanup(env.stop)
        self.bridge = CatalogBridge(command=[pipeline_command()[0], "-c", BROKER])
        subprocess.run([pipeline_command()[0], "-c", SEED], env=self.bridge.env,
                       cwd=repo_root() / "pipeline", check=True, capture_output=True)
        self.owner = bootstrap_owner("owner")
        self.server = serve(port=0, catalog_bridge=self.bridge)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.base = f"http://127.0.0.1:{self.server.server_port}"
        _, _, created = self.call("POST", "/accounts", {"name": "partner", "role": "partner"})
        self.partner = created["token"]

    def call(self, method, path, payload=None, token=None):
        token = self.owner if token is None else token
        data = json.dumps(payload).encode() if payload is not None else None
        headers = {"Authorization": "Bearer " + token} if token else {}
        request = urllib.request.Request(self.base + path, method=method, data=data, headers=headers)
        try:
            response = urllib.request.urlopen(request, timeout=5)
        except urllib.error.HTTPError as exc:
            response = exc
        with response:
            return response.status, response.headers, json.load(response)

    def test_read_routes_auth_cache_filters_cursor_and_errors(self):
        self.assertEqual(self.call("GET", "/catalog/stats", token="")[0], 401)
        status, headers, first = self.call("GET", "/catalog/images?limit=1&review_state=kept", token=self.partner)
        self.assertEqual(status, 200)
        self.assertEqual(headers["Cache-Control"], "no-store")
        cursor = urllib.parse.urlencode({"limit": 1, "cursor": first["cursor"], "review_state": "kept"})
        _, _, second = self.call("GET", "/catalog/images?" + cursor, token=self.partner)
        self.assertEqual({first["images"][0]["id"], second["images"][0]["id"]}, {"a", "b"})
        self.assertEqual(self.call("GET", "/catalog/images/blocked", token=self.partner)[0], 404)
        self.assertEqual(self.call("GET", "/catalog/images/missing")[0], 404)
        q = urllib.parse.urlencode({"q": "source:owner blue_hair"})
        _, _, result = self.call("GET", "/catalog/search?" + q, token=self.partner)
        self.assertEqual([row["id"] for row in result["hits"]], ["a"])
        self.assertIn("drop_stats", result)
        status, _, legacy = self.call("POST", "/catalog/search", {"query": {"include": ["blue_hair"]}})
        self.assertEqual(status, 200)
        self.assertEqual(legacy["hits"][0]["image_id"], "a")
        self.assertIn("blue hair", legacy["hits"][0]["tags"])
        self.assertEqual(legacy["total_estimate"], 1)
        self.assertEqual(self.call("GET", "/catalog/images?limit=0")[0], 400)
        self.assertEqual(self.call("GET", "/catalog/images?limit=not-an-int")[0], 400)
        self.assertEqual(self.call("POST", "/catalog/search", {"cursor": []})[0], 400)
        self.assertEqual(self.call("GET", "/catalog/stats?dataset=missing")[0], 404)
        self.assertEqual(self.call("GET", "/catalog/stats")[2]["images"], 4)
        self.assertTrue(self.call("GET", "/ingest/tag-vocab")[2]["stub"])
        self.assertEqual(self.call("GET", "/catalog")[0], 200)  # existing art catalog

    def test_preview_returns_compiler_shape_and_real_catalog_counts(self):
        status, _, body = self.call("POST", "/pipeline/query/preview", {
            "source": "danbooru", "query": {"include": ["1girl"]}, "style_filter": False,
            "role": "owner",
        }, token=self.partner)
        self.assertEqual(status, 200)
        self.assertEqual(body["preview_count"], 2)
        self.assertEqual(body["drop_stats"], [{"reason": "age", "count": 1}])
        self.assertEqual(body["preview_scope"], "catalog")
        self.assertIn("client_side", body["compiled"])
        self.assertTrue(body["compiled"]["count_upper_bound_only"])
        pid = self.bridge.process.pid
        bad = self.call("POST", "/pipeline/query/preview", {"source": "missing", "query": {}})
        self.assertEqual(bad[0], 400)
        self.assertEqual(self.call("GET", "/catalog/stats")[0], 200)
        self.assertEqual(self.bridge.process.pid, pid)

    def test_dataset_grant_is_owner_managed_and_uses_real_gate(self):
        request = {"image_ids": ["a"], "purpose": "identity", "adult_confirmed": True,
                   "trigger": "rp_charlotte"}
        self.assertEqual(self.call("POST", "/catalog/datasets", {**request, "role": "owner"}, self.partner)[0], 403)
        self.assertEqual(self.call("POST", "/accounts", {"name": "partner", "role": "partner",
                                                          "grants": ["dataset_export"]}, self.partner)[0], 403)
        status, _, account = self.call("POST", "/accounts", {"name": "partner", "role": "partner",
                                                              "grants": ["dataset_export"]})
        self.assertEqual(status, 200)
        self.partner = account["token"]
        status, headers, record = self.call("POST", "/catalog/datasets", request, self.partner)
        self.assertEqual(status, 201, record)
        self.assertEqual(headers["Cache-Control"], "no-store")
        out = self.root / "hot/datasets" / record["id"]
        self.assertTrue((out / "0001.png").is_file())
        self.assertEqual(json.loads((out / "dataset_manifest.json").read_text()), record["manifest"])
        self.assertTrue(record["gate_summary"].startswith("check_dataset: PASS"))
        self.assertEqual(self.call("GET", "/catalog/stats?dataset=" + record["id"])[2]["images"], 1)
        self.assertEqual(self.call("POST", "/catalog/datasets", {**request, "adult_confirmed": False})[0], 400)
        self.assertEqual(self.call("POST", "/catalog/datasets", {**request, "image_ids": ["blocked"]})[0], 400)
        self.assertEqual(self.call("POST", "/catalog/datasets", {**request, "image_ids": ["large"]})[0], 400)
        _, _, revoked = self.call("POST", "/accounts", {"name": "partner", "role": "partner", "grants": []})
        self.assertEqual(self.call("POST", "/catalog/datasets", request, revoked["token"])[0], 403)
        self.assertEqual(self.call("POST", "/accounts", {"name": "partner", "role": "partner",
                                                          "grants": ["owner"]})[0], 400)
        audit = (self.root / "hot/audit.jsonl").read_text()
        self.assertIn('"what": "POST /catalog/datasets"', audit)
        self.assertNotIn(self.partner, audit)

    def test_bridge_serializes_concurrent_calls_and_reads_large_responses(self):
        def fetch(label):
            return self.bridge.call("image", id=label)["id"]
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
            self.assertEqual(list(executor.map(fetch, ["a", "b"] * 6)), ["a", "b"] * 6)
        row = self.bridge.call("image", id="large")
        self.assertEqual(len(row["caption"]), 160000)
        self.assertEqual(self.bridge.call("stats")["images"], 4)

    def test_default_cli_broker_uses_the_hot_root_without_importing_into_control(self):
        bridge = CatalogBridge(database=JobStore().path)
        self.addCleanup(bridge.close)
        self.assertEqual(bridge.command[-1], "catalog-broker")
        self.assertEqual(bridge.call("stats")["images"], 4)

    def test_blocked_request_write_times_out(self):
        bridge = CatalogBridge(command=[sys.executable, "-c", "import time; time.sleep(20)"], timeout=0.02)
        self.addCleanup(bridge.close)
        with self.assertRaises(JobError) as ctx:
            bridge.call("preview", query={"include": ["a" * 1000000]})
        self.assertEqual(ctx.exception.status, 503)

    def test_partial_response_discards_child_and_respawns_on_next_call(self):
        bridge = CatalogBridge(command=[sys.executable, "-c",
                                        "import sys,time; sys.stdout.write('{'); sys.stdout.flush(); time.sleep(20)"],
                               timeout=0.02)
        self.addCleanup(bridge.close)
        with self.assertRaises(JobError) as ctx:
            bridge.call("stats")
        self.assertEqual(ctx.exception.status, 503)
        # The half-read child is gone; the next call gets a fresh process.
        self.assertIsNone(bridge.process)
        with self.assertRaises(JobError):
            bridge.call("dataset", image_ids=["a"])
        self.assertIsNone(bridge.process)

    def test_bridge_recovers_after_a_failed_call(self):
        good = self.bridge.command
        self.bridge.command = [sys.executable, "-c", "import sys; sys.stdout.write('nonsense\\n'); sys.stdout.flush()"]
        with self.assertRaises(JobError):
            self.bridge.call("stats")
        self.bridge.command = good
        self.assertEqual(self.bridge.call("stats")["images"], 4)


if __name__ == "__main__":
    unittest.main()
