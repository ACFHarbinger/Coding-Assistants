"""Booru adapter base: post/listing shapes, transport protocol, urllib client (§6.1).

Adapters translate one listing page of a booru API into normalised
:class:`Post` rows. Tags are normalised with :func:`tagfilter.normalize_tag`
and matched by exact whole-tag equality everywhere downstream (§10.2).

The transport is injectable: production uses :class:`UrllibTransport`, tests
use recorded fixtures under ``pipeline/tests/fixtures/crawl/`` and never open
a socket. Error messages must never carry credential query parameters — use
:func:`safe_url` when mentioning a URL.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol

from rogue_play_pipeline.enrich import tagfilter

READ_CHUNK = 64 * 1024


class CrawlError(Exception):
    """Base error for crawl adapters and the crawl job runner."""


class AdapterError(CrawlError, ValueError):
    """A listing payload does not match the source's recorded API shape."""


class TransportError(CrawlError, RuntimeError):
    """HTTP, timeout, size-cap, or JSON failure on one request."""


class SecretsError(CrawlError):
    """Credentials file is missing, too permissive, or not what the adapter expects."""


@dataclass(frozen=True)
class Post:
    """One listing entry. Tags are normalised; categories may be empty.

    ``artist_tags`` holds the source's *artist* category only. Sources whose
    listings do not tag categories (the Gelbooru DAPI) leave every category
    tuple empty even though the uploader account is present in the payload —
    the uploader is not the artist and is never reported as one.
    """

    post_id: str
    tags: tuple[str, ...]              # every tag the listing carried, all categories
    character_tags: tuple[str, ...]    # empty when the API has no tag categories (Gelbooru DAPI)
    artist_tags: tuple[str, ...]
    score: int | None
    rating: str                        # booru letter: g | s | q | e
    file_url: str | None               # absent for removed/banned posts
    page_url: str


@dataclass(frozen=True)
class Listing:
    posts: tuple[Post, ...]
    site_count: int | None = None      # sources that publish a total (Gelbooru DAPI)


class Transport(Protocol):
    """One GET at a time; ``max_bytes`` caps the response body."""

    def get_json(self, url: str, *, max_bytes: int | None = None) -> Any: ...

    def get_bytes(self, url: str, *, max_bytes: int | None = None) -> bytes: ...


def safe_url(url: str) -> str:
    """URL without its query string, for logs and errors (credentials live there)."""
    parts = urllib.parse.urlsplit(url)
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))


def _read_capped(stream: Any, max_bytes: int | None) -> bytes:
    out = bytearray()
    while True:
        chunk = stream.read(READ_CHUNK)
        if not chunk:
            return bytes(out)
        out += chunk
        if max_bytes is not None and len(out) > max_bytes:
            raise TransportError(f"response exceeds the {max_bytes}-byte cap")


class UrllibTransport:
    """Real stdlib transport. The runner throttles calls per host, not this class."""

    def __init__(self, user_agent: str, *, timeout: float = 30.0) -> None:
        self.user_agent = user_agent
        self.timeout = timeout

    def _get(self, url: str, *, max_bytes: int | None) -> bytes:
        request = urllib.request.Request(
            url, headers={"User-Agent": self.user_agent, "Accept": "application/json,*/*"})
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return _read_capped(response, max_bytes)
        except urllib.error.HTTPError as exc:
            raise TransportError(f"{safe_url(url)}: HTTP {exc.code}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise TransportError(f"{safe_url(url)}: {exc}") from exc

    def get_json(self, url: str, *, max_bytes: int | None = None) -> Any:
        body = self._get(url, max_bytes=max_bytes)
        try:
            return json.loads(body)
        except json.JSONDecodeError as exc:
            raise TransportError(f"{safe_url(url)}: invalid JSON: {exc}") from exc

    def get_bytes(self, url: str, *, max_bytes: int | None = None) -> bytes:
        return self._get(url, max_bytes=max_bytes)


def _norm_tag_list(text: object) -> tuple[str, ...]:
    if not text:
        return ()
    out = []
    for token in str(text).split():
        tag = tagfilter.normalize_tag(token)
        if tag:
            out.append(tag)
    return tuple(out)


@dataclass(frozen=True)
class BooruAdapter:
    """One booru API family. Instances are stateless and shared."""

    name: str
    page_size: int
    auth_keys: tuple[str, ...]     # secret JSON keys this family accepts as query params
    categorized_tags: bool         # listings carry tag categories (character/artist)

    def listing_url(self, host: str, sent: str, page: int, auth: Mapping[str, str]) -> str:
        raise NotImplementedError

    def parse_listing(self, doc: Any, host: str) -> Listing:
        raise NotImplementedError

    def validate_auth(self, secrets: Mapping[str, Any], *, source: str) -> dict[str, str]:
        """Filter the owner's secret JSON to this family's query parameters.

        Unknown keys and incomplete pairs are an owner-facing error, never a
        silent partial auth. Values never appear in exception messages.
        """
        unknown = sorted(set(secrets) - set(self.auth_keys))
        if unknown:
            raise SecretsError(
                f"{source}: secrets file has unknown keys for the {self.name} adapter: "
                f"{', '.join(unknown)}")
        auth = {key: str(value) for key, value in secrets.items() if value is not None}
        self._check_auth_pair(auth, source=source)
        return auth

    def _check_auth_pair(self, auth: Mapping[str, str], *, source: str) -> None:
        raise NotImplementedError

    @staticmethod
    def _post_id(raw: Mapping[str, Any], *, host: str, source: str) -> str:
        post_id = raw.get("id")
        if post_id is None or str(post_id) == "":
            raise AdapterError(f"{source}: listing entry without an id from {host}")
        return str(post_id)

    @staticmethod
    def _score(raw: Mapping[str, Any]) -> int | None:
        try:
            return int(raw["score"])
        except (KeyError, TypeError, ValueError):
            return None

    @staticmethod
    def _merge(url: str, params: Mapping[str, str]) -> str:
        query = urllib.parse.urlencode(params, quote_via=urllib.parse.quote)
        joiner = "&" if urllib.parse.urlsplit(url).query else "?"
        return f"{url}{joiner}{query}"
