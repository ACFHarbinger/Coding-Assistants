"""Paper ingestion: arXiv metadata -> Paper node."""

from __future__ import annotations

import datetime as dt
import urllib.request
import xml.etree.ElementTree as ET

from .schema import Node, NodeType, Provenance, normalize_arxiv_id

ARXIV_API = "https://export.arxiv.org/api/query?id_list={id}"
_ATOM = {"a": "http://www.w3.org/2005/Atom"}


def parse_arxiv_atom(xml_text: str, arxiv_id: str) -> dict[str, object]:
    root = ET.fromstring(xml_text)
    entries = root.findall("a:entry", _ATOM)
    if not entries:
        raise LookupError(f"arXiv returned no entry for {arxiv_id}")
    entry = entries[0]
    title = " ".join((entry.findtext("a:title", "", _ATOM)).split())
    if title.lower() == "error":
        raise LookupError(f"arXiv returned an error for {arxiv_id}")
    authors = [
        " ".join((a.findtext("a:name", "", _ATOM)).split())
        for a in entry.findall("a:author", _ATOM)
    ]
    abstract = " ".join((entry.findtext("a:summary", "", _ATOM)).split())
    published = entry.findtext("a:published", "", _ATOM)[:10]
    return {
        "arxiv_id": normalize_arxiv_id(arxiv_id),
        "title": title,
        "authors": authors,
        "abstract": abstract,
        "published": published or None,
    }


def fetch_arxiv_metadata(arxiv_id: str, timeout: float = 20.0) -> dict[str, object]:
    """Fetch title, authors, date and abstract from the arXiv API."""
    aid = normalize_arxiv_id(arxiv_id)
    req = urllib.request.Request(
        ARXIV_API.format(id=aid), headers={"User-Agent": "research-graph/0.1"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return parse_arxiv_atom(resp.read().decode("utf-8"), aid)


def paper_node_from_metadata(
    meta: dict[str, object], added_by: str, tags: list[str] | None = None
) -> Node:
    aid = str(meta["arxiv_id"])
    published = meta.get("published")
    return Node(
        type=NodeType.PAPER,
        title=str(meta["title"]),
        summary=str(meta.get("abstract", "")),
        date=dt.date.fromisoformat(str(published)) if published else None,
        tags=tags or [],
        attrs={"arxiv_id": aid, "authors": list(meta.get("authors", []))},  # type: ignore[arg-type]
        provenance=Provenance(added_by=added_by, source=f"https://arxiv.org/abs/{aid}"),
    )
