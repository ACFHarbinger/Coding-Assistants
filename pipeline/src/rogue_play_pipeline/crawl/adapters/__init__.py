"""Adapter registry: source name (sources.yaml) → adapter instance (§6.1)."""

from __future__ import annotations

from collections.abc import Mapping

from rogue_play_pipeline.crawl.adapters.base import BooruAdapter, CrawlError
from rogue_play_pipeline.crawl.adapters.danbooru import DANBOORU
from rogue_play_pipeline.crawl.adapters.gelbooru import GELBOORU

# Only the booru family exists this slice; pixiv/deviantart/reddit/praw are
# listed in sources.yaml but have no adapter and refuse to start.
ADAPTERS: dict[str, BooruAdapter] = {
    "danbooru": DANBOORU,
    "gelbooru": GELBOORU,
}


class UnimplementedAdapterError(CrawlError):
    """The source is allowlisted but no adapter exists for it yet."""


def adapter_for(source: str, sources: Mapping[str, Mapping]) -> BooruAdapter:
    block = sources.get(source)
    if block is None:
        raise UnimplementedAdapterError(f"{source}: not an allowlisted source")
    name = block.get("adapter")
    adapter = ADAPTERS.get(str(name))
    if adapter is None:
        raise UnimplementedAdapterError(
            f"{source}: adapter {name!r} is not implemented in this slice")
    return adapter
