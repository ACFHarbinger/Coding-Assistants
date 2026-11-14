"""Catalog HTTP adapter. Roles/grants are resolved locally, never from request JSON."""

from __future__ import annotations

import re

from src.artlab.accounts import audit, require_grant
from src.artlab.jobs import JobError

_IMAGE = re.compile(r"^/catalog/images/([^/]{1,256})$")
_READS = {"/catalog/images": "images", "/catalog/search": "search",
          "/catalog/stats": "stats", "/ingest/tag-vocab": "tag-vocab"}
_ALLOWED = {"query", "q", "source", "artist", "rating", "min_site_score", "limit", "cursor",
            "style_filter", "review_state", "content_tier", "source_site", "site_rating",
            "media_type", "dataset", "subreddit"}


def handle(handler, method, path, query):
    if method == "GET" and (path in _READS or _IMAGE.fullmatch(path)):
        unknown = set(query) - _ALLOWED - {"tag"}
        if unknown:
            raise JobError("unknown catalog query parameter")
        args = {key: value[-1] for key, value in query.items() if key != "tag"}
        for name in ("limit", "min_site_score"):
            if name in args:
                try:
                    args[name] = int(args[name])
                except ValueError as exc:
                    raise JobError(f"{name} must be an integer") from exc
        if "style_filter" in args:
            if args["style_filter"] not in {"true", "false"}:
                raise JobError("style_filter must be true or false")
            args["style_filter"] = args["style_filter"] == "true"
        if "tag" in query:
            if "query" in args or "q" in args:
                raise JobError("use query/q or repeated tag parameters")
            args["query"] = {"include": query["tag"]}
        match = _IMAGE.fullmatch(path)
        if match:
            args["id"] = match[1]
        operation = "image" if match else _READS[path]
    elif method == "POST" and path in {"/pipeline/query/preview", "/catalog/datasets", "/catalog/search"}:
        args = handler._read_json()
        operation = {"/pipeline/query/preview": "preview", "/catalog/datasets": "dataset",
                     "/catalog/search": "search"}[path]
        if operation == "dataset":
            handler.privileged_action = f"POST {path}"
            require_grant(handler.account, "dataset_export")
            audit(handler.account["name"], handler.privileged_action, "attempt")
    else:
        return False
    result = handler.server.catalog_bridge.call(operation, **args)
    if method == "POST" and operation == "search":
        # The existing Search screen predates the canonical GET row schema.
        result["hits"] = [{"image_id": row["id"], "sha256_prefix": row["sha256"][:12],
                           "tags": sorted({tag["tag"] for tag in row["tags"]})}
                          for row in result["hits"]]
        result["total_estimate"] = result["total"]  # Actual catalog count, not a synthetic estimate.
    handler._send(201 if operation == "dataset" else 200, result)
    return True
