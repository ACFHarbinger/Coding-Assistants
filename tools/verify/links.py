"""Relative links in the docs and the contributor guides must resolve on disk.

HTTP links are left to lychee in pre-commit. This check is offline.
"""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import unquote

# Destination of an inline link or image, including the outer href of a badge
# `[![alt](image)](href)`.
LINK = re.compile(r"(?<!\\)\]\(([^)\s]+)")
SKIP_PREFIXES = ("http://", "https://", "mailto:", "irc:")


def markdown_files(root: Path) -> list[Path]:
    files = list((root / "docs").rglob("*.md"))
    for extra in (
        root / "README.md",
        root / "AGENTS.md",
        root / ".agent" / "AGENTS.md",
        root / "git" / "CONTRIBUTING.md",
    ):
        if extra.is_file():
            files.append(extra)
    return files


def link_target(url: str) -> str | None:
    url = url.strip()
    if not url or url.startswith("<"):
        return None
    # Optional markdown title: (path "title") or (path 'title').
    url = url.split()[0]
    if url.startswith("<") and url.endswith(">"):
        url = url[1:-1]
    if url.startswith(SKIP_PREFIXES) or url.startswith("#"):
        return None
    path = unquote(url.split("#", 1)[0].split("?", 1)[0])
    return path or None


def check(root: Path) -> list[str]:
    errors: list[str] = []
    for path in markdown_files(root):
        text = path.read_text(encoding="utf-8", errors="replace")
        for match in LINK.finditer(text):
            target = link_target(match.group(1))
            if target is None:
                continue
            resolved = (path.parent / target).resolve()
            if not resolved.exists():
                rel = path.relative_to(root)
                errors.append(f"{rel}: missing link target `{target}`")
    return errors
