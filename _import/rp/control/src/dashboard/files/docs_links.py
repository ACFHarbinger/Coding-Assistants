"""Check local Markdown destinations without changing the documents."""

from __future__ import annotations

from bisect import bisect_right
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from difflib import get_close_matches
from functools import lru_cache
import html
import json
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote, urlsplit


BASELINE = Path("control/config/docs-links-baseline.json")
SCOPES = frozenset({"design", "planning", "all"})
_FALLBACK_EXCLUDED = {"node_modules", ".venv", "venv", "build", "_build", "dist", "out", "site"}
_ATX = re.compile(r"^ {0,3}#{1,6}(?:[ \t]+(.*)|$)")
_SETEXT = re.compile(r"^ {0,3}(?:=+|-+)[ \t]*$")
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_CODE = re.compile(r"(?<!`)(`+)(?!`)(.*?)(?<!`)\1(?!`)", re.S)
_DESTINATION = r'<(?P<angle>[^<>]+)>|(?P<plain>(?:\\[^\s]|[^\s()\\]|\([^()\s]*\))+)'
_INLINE_LINK = re.compile(
    r"(?<!\\)!?\[(?:\\.|[^\[\]\\]|\[[^\[\]]*\])*\]\(\s*(?:" + _DESTINATION + r")"
    r"""(?:\s+(?:"[^"]*"|'[^']*'|\([^)]*\)))?\s*\)"""
)
_REFERENCE = re.compile(r"^ {0,3}\[[^\]]+\]:\s*(?:" + _DESTINATION + r")", re.M)
_LINK_LABEL = re.compile(r"!?\[([^\]]+)\](?:\([^)]*\)|\[[^\]]*\])")
_HTML_ANCHOR = re.compile(r"<a\b[^>]*\b(?:id|name)=(?:\"([^\"]+)\"|'([^']+)')", re.I)
_PANDOC_ID = re.compile(r"\s*\{#([^\s}]+)\}\s*$")
_ART_PATH = re.compile(r"(?<![\w/])game/art/[^\s`<>\"'\[\](){},;]+")
_GITHUB_LINE = re.compile(r"L[1-9]\d*(?:-L[1-9]\d*)?")
_ESCAPED = re.compile(r"\\([^\w\s])")
_HTML_COMMENT = re.compile(r"<!--.*?(?:-->|\Z)", re.S)


@dataclass(frozen=True)
class Finding:
    source: str
    line: int
    kind: str
    target: str
    suggestion: str | None = None

    @property
    def key(self) -> tuple[str, str, str]:
        return self.source, self.kind, self.target


def _visible_lines(text: str):
    # Preserve source line numbers when ignoring Markdown comments and fences.
    text = _HTML_COMMENT.sub(lambda match: "\n" * match[0].count("\n"), text)
    fence = ""
    for number, line in enumerate(text.splitlines(), 1):
        marker = _FENCE.match(line)
        if fence:
            if marker and marker[1].startswith(fence) and not marker[2].strip():
                fence = ""
            yield number, ""
        elif marker:
            fence = marker[1]
            yield number, ""
        elif line.startswith(("    ", "\t")):
            yield number, ""
        else:
            yield number, line


def _slug(heading: str) -> str:
    heading = _LINK_LABEL.sub(r"\1", heading)
    heading = re.sub(r"<[^>]*>", "", heading)
    heading = html.unescape(heading).strip().lower()
    # GitHub keeps Unicode word characters, underscores and hyphens.
    return re.sub(r"[^\w -]", "", heading).replace(" ", "-")


def _heading_text_and_ids(raw: str) -> tuple[str, list[str]]:
    """Strip a trailing Pandoc `{#id}` so GitHub slugs and explicit ids both work."""
    text = re.sub(r"[ \t]+#+[ \t]*$", "", raw or "")
    ids: list[str] = []
    match = _PANDOC_ID.search(text.rstrip())
    if match:
        ids.append(html.unescape(match.group(1)))
        text = text[: match.start()]
    return text, ids


def heading_anchors(lines) -> set[str]:
    anchors = set()
    headings = set()
    previous = ""
    previous_ids: list[str] = []
    for _, line in lines:
        for tag in _HTML_ANCHOR.finditer(line):
            anchors.add(html.unescape(tag[1] or tag[2]))
        match = _ATX.match(line)
        if match:
            text, extra_ids = _heading_text_and_ids(match[1] or "")
            base = _slug(text)
        elif previous and _SETEXT.fullmatch(line):
            extra_ids = previous_ids
            base = _slug(previous)
        else:
            previous, previous_ids = _heading_text_and_ids(line.strip())
            continue
        slug = base
        suffix = 1
        while slug in headings:
            slug = f"{base}-{suffix}"
            suffix += 1
        headings.add(slug)
        anchors.update(extra_ids)
        previous = ""
        previous_ids = []
    return anchors | headings


def _destinations(lines) -> dict[int, list[str]]:
    destinations = defaultdict(list)
    for block in re.finditer(r"[^\n]+(?:\n[^\n]+)*", "\n".join(line for _, line in lines)):
        content = block[0]
        first = block.string.count("\n", 0, block.start()) + 1
        breaks = [match.start() for match in re.finditer("\n", content)]
        code_ranges = [match.span() for match in _CODE.finditer(content)]
        for pattern in (_INLINE_LINK, _REFERENCE):
            for match in pattern.finditer(content):
                if any(start <= match.start() < end for start, end in code_ranges):
                    continue
                number = first + bisect_right(breaks, match.start())
                destinations[number].append(match["angle"] or match["plain"])
    return destinations


def _art_citations(line: str):
    for match in _CODE.finditer(line):
        path = match[2].strip()
        if path.startswith("game/art/"):
            yield path
    for path in _ART_PATH.findall(_CODE.sub("", line)):
        yield path.rstrip(":.!?")


def _markdown_sources(repo: Path) -> list[Path]:
    """Use the index for discovery and the current checkout for file contents."""
    try:
        tracked = subprocess.run(
            ["git", "-C", repo, "ls-files", "--cached", "-z", "--", "docs/"],
            capture_output=True, check=True,
        )
    except FileNotFoundError:
        if (repo / ".git").exists():
            raise
    except subprocess.CalledProcessError as exc:
        if (repo / ".git").exists():
            raise OSError("cannot list tracked documentation") from exc
    else:
        paths = {repo / os.fsdecode(name) for name in tracked.stdout.split(b"\0") if name}
        return sorted(path for path in paths if path.suffix.lower() == ".md"
                      and path.resolve().is_relative_to(repo) and path.is_file())

    paths = []
    for folder, dirs, filenames in os.walk(repo / "docs"):
        dirs[:] = [name for name in dirs if name not in _FALLBACK_EXCLUDED
                   and not name.startswith(("build-", "cmake-build-"))]
        for name in filenames:
            path = Path(folder) / name
            if path.suffix.lower() == ".md" and path.resolve().is_relative_to(repo):
                paths.append(path)
    return sorted(paths)


def scan(repo: Path, *, scope: str = "all", include_archive: bool = True) -> dict:
    repo = repo.resolve()
    if scope not in SCOPES:
        raise ValueError("scope must be design, planning, or all")
    docs = []
    for source in _markdown_sources(repo):
        parts = source.relative_to(repo / "docs").parts
        if parts[0] == "archive":
            selected = include_archive
        else:
            selected = scope == "all" or parts[0] == scope
        if selected:
            docs.append(source)

    @lru_cache(maxsize=None)
    def lines(file: Path):
        return tuple(_visible_lines(file.read_text(encoding="utf-8")))

    @lru_cache(maxsize=None)
    def anchors(file: Path):
        return heading_anchors(lines(file))

    findings = []
    counts = Counter(documents=len(docs), local_links=0, fragments=0, art_citations=0)
    for source in docs:
        rel = source.relative_to(repo).as_posix()
        source_lines = lines(source)
        destinations = _destinations(source_lines)
        for number, line in source_lines:
            cited = set()
            for raw in destinations.get(number, ()):
                try:
                    dest = urlsplit(html.unescape(_ESCAPED.sub(r"\1", raw)))
                except ValueError:
                    continue  # Malformed external URLs are outside the local check.
                if dest.scheme or dest.netloc:
                    continue
                path = unquote(dest.path)
                target = source
                if path.startswith("/"):
                    target = (repo / path.lstrip("/")).resolve()
                elif path:
                    target = (source.parent / path).resolve()
                counts["local_links"] += 1
                cited.add(target)
                if not target.is_relative_to(repo) or not target.exists():
                    findings.append(Finding(rel, number, "missing-file", raw))
                    continue
                if not dest.fragment:
                    continue
                counts["fragments"] += 1
                fragment = unquote(dest.fragment)
                if _GITHUB_LINE.fullmatch(fragment) and target.is_file():
                    continue
                slugs = anchors(target) if target.suffix.lower() == ".md" else set()
                if fragment not in slugs:
                    matches = get_close_matches(fragment, sorted(slug for slug in slugs if slug),
                                                n=1, cutoff=0)
                    findings.append(Finding(rel, number, "missing-anchor", raw,
                                            suggestion=matches[0] if matches else None))
            if rel.startswith("docs/design/bibles/"):
                for citation in dict.fromkeys(_art_citations(line)):
                    if any(ch in citation for ch in "*?{}") or "..." in citation:
                        continue
                    target = (repo / citation).resolve()
                    if target in cited:
                        continue
                    counts["art_citations"] += 1
                    if not target.is_relative_to(repo) or not target.exists():
                        findings.append(Finding(rel, number, "missing-art", citation))
    return {"counts": dict(counts), "findings": findings}


def baseline_rows(findings: list[Finding]) -> list[dict]:
    return [{"source": source, "kind": kind, "target": target, "count": count}
            for (source, kind, target), count
            in sorted(Counter(finding.key for finding in findings).items())]


def report(repo: Path, *, scope: str = "all", include_archive: bool = True) -> dict:
    result = scan(repo, scope=scope, include_archive=include_archive)
    baseline = repo / BASELINE
    rows = json.loads(baseline.read_text(encoding="utf-8")) if baseline.is_file() else []
    known = Counter({(row["source"], row["kind"], row["target"]): row["count"]
                     for row in rows})
    findings = []
    for finding in result["findings"]:
        is_known = known[finding.key] > 0
        if is_known:
            known[finding.key] -= 1
        findings.append({**asdict(finding), "baseline": is_known})
    result["counts"].update(Counter(row["kind"] for row in findings))
    new = sum(not row["baseline"] for row in findings)
    result["counts"].update(broken=len(findings), new=new, baseline=len(findings) - new)
    return {"counts": result["counts"], "findings": findings}


def run(repo: Path, *, as_json: bool = False, strict: bool = False) -> int:
    result = report(repo)
    if as_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        for row in result["findings"]:
            status = "baseline" if row["baseline"] else "new"
            print(f'{row["source"]}:{row["line"]}: warning [{status} {row["kind"]}] {row["target"]}')
        c = result["counts"]
        print(f'Docs links: {c["documents"]} documents, {c["local_links"]} links, '
              f'{c["fragments"]} fragments, {c["art_citations"]} additional art citations, '
              f'{c["broken"]} broken ({c["baseline"]} baseline, {c["new"]} new).')
    return int(strict and result["counts"]["new"] > 0)
