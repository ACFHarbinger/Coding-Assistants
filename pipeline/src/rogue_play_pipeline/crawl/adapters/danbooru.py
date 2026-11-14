"""Danbooru adapter: official REST listing (§6.1).

``GET /posts.json?tags=...&page=N&limit=...`` with the owner's ``login`` +
``api_key`` when a secrets file exists. The response is a bare JSON array with
no total count; pagination ends on a short or empty page. Tag categories are
first-class fields, so §10.4 layer-1 screening runs client-side pre-download.
"""

from __future__ import annotations

import urllib.parse
from collections.abc import Mapping
from typing import Any

from rogue_play_pipeline.crawl.adapters.base import (
    AdapterError,
    BooruAdapter,
    Listing,
    Post,
    SecretsError,
    _norm_tag_list,
)

# Member tier allows 200 per page; stay conservative.
DANBOORU_PAGE_SIZE = 100


class DanbooruAdapter(BooruAdapter):
    def listing_url(self, host: str, sent: str, page: int,
                    auth: Mapping[str, str]) -> str:
        params = {"tags": sent, "page": str(page), "limit": str(self.page_size)}
        params.update(auth)
        query = urllib.parse.urlencode(params, quote_via=urllib.parse.quote)
        return f"https://{host}/posts.json?{query}"

    def parse_listing(self, doc: Any, host: str) -> Listing:
        if not isinstance(doc, list):
            raise AdapterError(
                f"danbooru: expected a JSON array from /posts.json, got "
                f"{type(doc).__name__}")
        posts = []
        for raw in doc:
            if not isinstance(raw, dict):
                raise AdapterError(f"danbooru: listing entry is not an object: {raw!r}")
            post_id = self._post_id(raw, host=host, source="danbooru")
            posts.append(Post(
                post_id=post_id,
                tags=_norm_tag_list(raw.get("tag_string")),
                character_tags=_norm_tag_list(raw.get("tag_string_character")),
                artist_tags=_norm_tag_list(raw.get("tag_string_artist")),
                score=self._score(raw),
                rating=str(raw.get("rating") or ""),
                file_url=raw.get("file_url") or raw.get("large_file_url"),
                page_url=f"https://{host}/posts/{post_id}",
            ))
        return Listing(posts=tuple(posts), site_count=None)

    def _check_auth_pair(self, auth: Mapping[str, str], *, source: str) -> None:
        have = set(auth)
        if have == {"login", "api_key"} or not have:
            return
        raise SecretsError(
            f"{source}: danbooru secrets need exactly 'login' and 'api_key' "
            f"(got: {', '.join(sorted(have)) or 'none'})")


DANBOORU = DanbooruAdapter(name="danbooru", page_size=DANBOORU_PAGE_SIZE,
                           auth_keys=("login", "api_key"), categorized_tags=True)
