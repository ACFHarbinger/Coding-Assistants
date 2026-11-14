"""Shared helpers for the crawl adapter and job tests: recorded fixtures only.

No test here opens a network connection: ``FixtureTransport`` serves the
recorded API payloads under ``fixtures/crawl/`` and fails loudly on any URL
the job was not expected to request.
"""

from __future__ import annotations

import json
import urllib.parse
from datetime import date
from pathlib import Path
from types import SimpleNamespace

from rogue_play_pipeline import config
from rogue_play_pipeline.crawl.adapters.base import TransportError
from rogue_play_pipeline.enrich import artists as artists_mod
from rogue_play_pipeline.enrich import characters as characters_mod
from rogue_play_pipeline.enrich import tagfilter

FIXTURES = Path(__file__).parent / "fixtures" / "crawl"


def small_lists() -> tagfilter.TagFilterLists:
    return tagfilter.lists_from_mapping({
        "version": "test",
        "allowlist": ["1girl", "solo"],
        "hard_deny": ["loli", "shota"],
        "review_tags": ["aged down", "young"],
    })


def empty_blocks() -> characters_mod.CharacterBlockList:
    return characters_mod.blocks_from_mapping({"version": "test"}, small_lists())


def megumin_blocks(state: str = "active") -> characters_mod.CharacterBlockList:
    return characters_mod.blocks_from_mapping({
        "version": "test",
        "blocks": [{
            "tag": "megumin_(konosuba)",
            "state": state,
            "reason": "§10.4 test entry",
            "scopes": [{"source": "danbooru"}],
        }],
    }, small_lists())


def empty_artists() -> artists_mod.ArtistBlockList:
    return artists_mod.artists_from_mapping({"version": "test"}, small_lists())


def blocked_artists(tag: str = "blocked_artist") -> artists_mod.ArtistBlockList:
    return artists_mod.artists_from_mapping({
        "version": "test",
        "booru_artists": [{
            "tag": tag,
            "state": "active",
            "reason": "§10.3 test entry",
        }],
    }, small_lists())


def booru_sources(*, style_filter: bool = False,
                  tags_before_download: bool = True) -> dict[str, dict]:
    """The four booru-family sources with the fields the runner reads."""
    doc = {
        "version": "test",
        "sources": {
            "danbooru": {
                "adapter": "danbooru",
                "host": "danbooru.donmai.us",
                "rate": "test note",
                "interval_s": 1.0,
                "requires_credentials": False,
                "tag_slots": 2,
                "tags_before_download": tags_before_download,
                "paid_tier": False,
                "paid_tier_notes": "test",
                "style_filter": style_filter,
            },
            "gelbooru": {
                "adapter": "gelbooru",
                "host": "gelbooru.com",
                "rate": "test note",
                "interval_s": 0.5,
                "requires_credentials": True,
                "tags_before_download": True,
                "paid_tier": False,
                "paid_tier_notes": "test",
                "style_filter": style_filter,
            },
            "safebooru": {
                "adapter": "gelbooru",
                "host": "safebooru.org",
                "rate": "test note",
                "interval_s": 0.5,
                "requires_credentials": False,
                "tags_before_download": True,
                "paid_tier": False,
                "paid_tier_notes": "test",
                "style_filter": style_filter,
            },
            "rule34": {
                "adapter": "gelbooru",
                "host": "rule34.xxx",
                "rate": "test note",
                "interval_s": 0.5,
                "requires_credentials": True,
                "tags_before_download": True,
                "nsfw_subset": True,
                "paid_tier": False,
                "paid_tier_notes": "test",
                "style_filter": style_filter,
            },
            "pixiv": {
                "adapter": "pixiv",
                "host": "www.pixiv.net",
                "rate": "test note",
                "tags_before_download": False,
                "paid_tier": False,
                "paid_tier_notes": "test",
                "style_filter": False,
            },
        },
    }
    return config.sources_from_mapping(doc, "test sources")


class FixtureTransport:
    """Injectable transport over recorded fixtures; unregistered URLs fail."""

    def __init__(self, fixtures: Path = FIXTURES) -> None:
        self.fixtures = Path(fixtures)
        self.routes: dict[tuple[str, str, str | None], str] = {}
        self.calls: list[str] = []
        self.json_calls = 0
        self.byte_calls = 0

    def route(self, host: str, path: str, fixture_name: str, *,
              marker: str | None = None) -> None:
        """Map a host+path to a fixture; ``marker`` must appear in the query."""
        self.routes[(host, path, marker)] = fixture_name

    def _resolve(self, url: str) -> bytes:
        self.calls.append(url)
        parts = urllib.parse.urlsplit(url)
        key = (parts.hostname or "", parts.path)
        name = self.routes.get((*key, None))
        if name is None:
            for (host, path, marker), candidate in self.routes.items():
                if (host, path) == key and marker is not None and marker in parts.query:
                    name = candidate
                    break
        if name is None:
            raise AssertionError(f"unregistered request: {url}")
        return (self.fixtures / name).read_bytes()

    def get_json(self, url: str, *, max_bytes: int | None = None):
        self.json_calls += 1
        data = self._resolve(url)
        if max_bytes is not None and len(data) > max_bytes:
            raise TransportError(f"response exceeds the {max_bytes}-byte cap")
        return json.loads(data)

    def get_bytes(self, url: str, *, max_bytes: int | None = None) -> bytes:
        self.byte_calls += 1
        data = self._resolve(url)
        if max_bytes is not None and len(data) > max_bytes:
            raise TransportError(f"response exceeds the {max_bytes}-byte cap")
        return data


class FakeClock:
    """monotonic + sleep + today; sleep advances the clock."""

    def __init__(self) -> None:
        self.t = 1000.0
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.t

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.t += seconds

    @staticmethod
    def today() -> date:
        return date(2026, 11, 14)


def storage_cfg(root: Path, *, min_free_gb: float = 50.0) -> dict:
    return {
        "roots": {"hot": str(root / "hot"), "cold": str(root / "cold")},
        "guards": {"min_free_gb": {"hot": min_free_gb, "cold": min_free_gb},
                   "quota_gb": None},
        "layout": {"hot": [], "cold": ["archive/crawl"]},
    }


def statvfs_ok(path):
    return SimpleNamespace(f_frsize=4096, f_bavail=256 * 1024**3 // 4096,
                           f_blocks=512 * 1024**3 // 4096)


def statvfs_full(path):
    return SimpleNamespace(f_frsize=4096, f_bavail=1, f_blocks=512 * 1024**3 // 4096)


def statvfs_with_free(bytes_free: int):
    """Static statvfs with exactly ``bytes_free`` available (f_frsize=1)."""
    def statvfs(path):
        return SimpleNamespace(f_frsize=1, f_bavail=bytes_free, f_blocks=bytes_free * 2)

    return statvfs
