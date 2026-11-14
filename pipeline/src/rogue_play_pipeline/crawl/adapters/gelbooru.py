"""Gelbooru adapter: official DAPI listing (§6.1).

``GET /index.php?page=dapi&s=post&q=index&json=1&tags=...&pid=N`` with the
owner's ``api_key`` plus ``user_id`` or ``user_name``. Rule 34 and Safebooru
are the same adapter family with their own ``sources.yaml`` blocks.

The DAPI JSON has no per-tag categories, so :attr:`Post.character_tags` and
:attr:`Post.artist_tags` are empty. The post's ``owner`` field is the
*uploading account*, not the artwork's artist, and is deliberately not mapped.
Permanent character and artist exclusions are checked against exact flat tags
before download. Listing responses may be a Gelbooru ``post`` envelope or a
Rule34/Safebooru top-level array. Only envelopes with ``@attributes.count``
provide a site-wide total.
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

GELBOORU_PAGE_SIZE = 100


_RATINGS = {"general": "g", "safe": "s", "sensitive": "s", "questionable": "q", "explicit": "e"}


def _rating(raw: object) -> str:
    rating = str(raw or "").strip().lower()
    # Unknown values remain unknown so the runner refuses them, rather than
    # assigning an unrecorded content rating.
    return _RATINGS.get(rating, rating)


class GelbooruAdapter(BooruAdapter):
    def listing_url(self, host: str, sent: str, page: int,
                    auth: Mapping[str, str]) -> str:
        params = {
            "page": "dapi", "s": "post", "q": "index", "json": "1",
            "tags": sent, "pid": str(page - 1), "limit": str(self.page_size),
        }
        params.update(auth)
        query = urllib.parse.urlencode(params, quote_via=urllib.parse.quote)
        return f"https://{host}/index.php?{query}"

    def parse_listing(self, doc: Any, host: str) -> Listing:
        site_count = None
        if isinstance(doc, list):
            raw_posts = doc
        elif isinstance(doc, dict):
            attributes = doc.get("@attributes")
            if isinstance(attributes, dict) and attributes.get("count") is not None:
                try:
                    site_count = int(attributes["count"])
                except (TypeError, ValueError):
                    pass
            raw_posts = doc.get("post") or ()
        else:
            raise AdapterError(
                f"gelbooru: expected a JSON object or array from the DAPI, got {type(doc).__name__}")
        if isinstance(raw_posts, dict):
            raw_posts = [raw_posts]
        if not isinstance(raw_posts, (list, tuple)):
            raise AdapterError(f"gelbooru: 'post' is not a list: {raw_posts!r}")
        posts = []
        for raw in raw_posts:
            if not isinstance(raw, dict):
                raise AdapterError(f"gelbooru: listing entry is not an object: {raw!r}")
            post_id = self._post_id(raw, host=host, source="gelbooru")
            posts.append(Post(
                post_id=post_id,
                tags=_norm_tag_list(raw.get("tags")),
                character_tags=(),
                artist_tags=(),  # owner is the uploader account, not the artist
                score=self._score(raw),
                rating=_rating(raw.get("rating")),
                file_url=raw.get("file_url"),
                page_url=f"https://{host}/index.php?page=post&s=view&id={post_id}",
            ))
        return Listing(posts=tuple(posts), site_count=site_count)

    def _check_auth_pair(self, auth: Mapping[str, str], *, source: str) -> None:
        have = set(auth)
        if not have:
            return
        if "api_key" in have and ("user_id" in have or "user_name" in have):
            return
        raise SecretsError(
            f"{source}: gelbooru-family secrets need 'api_key' plus 'user_id' or "
            f"'user_name' (got: {', '.join(sorted(have))})")


GELBOORU = GelbooruAdapter(name="gelbooru", page_size=GELBOORU_PAGE_SIZE,
                           auth_keys=("api_key", "user_id", "user_name"),
                           categorized_tags=False)
