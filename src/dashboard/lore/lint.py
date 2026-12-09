"""Lore lint for the atlas (#262, Mistral Cross half of lane A).

Consumes Kimi Cross's ``build_index(repo)`` (``control/src/dashboard/lore/index/``)
and adds the repo-hygiene checks the issue lists:

- index build failure (broken §7 mermaid fence, renamed section header,
  unknown pin character id, missing brief, missing plate field) → FAILURE
  "index not servable" (the parser fails loudly; the lint must too)
- plate hash/size mismatch: sha256 + PNG IHDR size of the actual plate file
  vs ``world_map.json`` → FAILURE
- playable/boss/elite characters with no brief → FAILURE
- squad-2 members without a lore-bible §5 section (derived from index data:
  ``lore is None``) → GAP, reported as an open gap, NOT a failure
- untyped pin link roles (``role: null``) → GAP
- box-only ``/workspace/...`` paths in the lore source files → WARNING
  "not yet in repo"
- index coverage (#294): every ``world_map.json`` region/building/link key
  must reach the built index or sit on an explicit commented skip list
  (today: region ``unlock_rules``, link ``id``) → FAILURE
- retired-name leak (#321): a ``retired_names`` entry (lore_bible §1 canon
  rule 5, #305) appearing in any ``docs/design/**/*.md`` outside the §1
  section itself → FAILURE, unless the mention is allowlisted in
  ``control/config/retired-name-allowlist.txt`` (deliberate documentation of
  the retirement); ``docs/archive/`` is out of scope
- portrait gaps (U1 #273): characters with ``available: false`` in
  ``lore_portraits.portrait_map(repo, ids)`` → GAP (never a failure);
  mapped portraits whose tier is not in ``game/data/assets/manifest.json``
  → WARNING "tier unknown, masked under safe=1" (never guessed); a broken
  portrait mapping (mapped file missing, manifest unreadable) → FAILURE

Report shape: ``{"ok", "failures", "gaps", "warnings", "counts"}`` — exit 1
only on failures; gaps and warnings never fail the run. Stdlib only. The
lint never writes to the docs (roadmap rule 1).

CLI (from ``control/`` with ``PYTHONPATH=.``)::

    python3 -m src.dashboard.lore.lint [--repo PATH] [--json]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

from common.paths import repo_root
from src.dashboard.lore import portraits as lore_portraits
from src.dashboard.lore.index import (
    CHARACTERS_DIR_REL,
    LORE_BIBLE_REL,
    LoreIndexError,
    SQUAD2_DOC_REL,
    WORLD_MAP_REL,
    build_index,
)

REPO_ROOT = repo_root()

# Character kinds that must have a brief file. Figures and anonymous
# entities (Izumi, Tsuki, the Bailiff, the client, the childhood friend)
# are allowed to have ``brief: null``; they become gaps, not failures.
BRIEF_KINDS = ("playable", "boss", "elite")
BOX_PATH_PREFIX = "/workspace/"

# Lore source files scanned for box-only paths.
LORE_SCAN_FILES = (LORE_BIBLE_REL, SQUAD2_DOC_REL, WORLD_MAP_REL)

# Keys deliberately NOT passed into /lore/index, with the reason. Every other
# world_map.json key missing from the index is a regression — round 11b lost
# region `buildings` exactly this way (#284 fixed it), so this guard exists.
REGION_KEY_SKIP = {
    "unlock_rules": "hub/game data consumed by game/ (hub unlock rules), not lore — deliberate drop",
}
LINK_KEY_SKIP = {
    "id": "consumed as the character reference (characters[lid].links), not passed through",
}
# Buildings pass through whole-dict since #284, so new keys (e.g. `kind`, #291)
# flow automatically; keep this list empty and commented if one must be dropped.
BUILDING_KEY_SKIP: dict[str, str] = {}

# #321: retired-name leak rule. Allowlist file, one entry per line:
#   <repo-relative file>\t<retired name>\t<quote substring (optional)>
# An entry matches a hit when file and name match and the substring (if given)
# appears in the offending line. Blank lines and `#` comments are ignored.
RETIRED_LEAK_ALLOWLIST_REL = "control/config/retired-name-allowlist.txt"
CANON_RULES_HEADER = "## 1. Canon rules"


def _load_retired_allowlist(repo: Path) -> set[tuple[str, str, str]]:
    path = repo / RETIRED_LEAK_ALLOWLIST_REL
    out: set[tuple[str, str, str]] = set()
    if not path.is_file():
        return out
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = raw.rstrip("\n").split("\t")
        if len(parts) < 2 or not parts[0].strip() or not parts[1].strip():
            continue
        sub = parts[2].strip() if len(parts) > 2 else ""
        out.add((parts[0].strip(), parts[1].strip(), sub))
    return out


def _canon_rules_span(lines: list[str]) -> tuple[int, int] | None:
    """[start, end) 0-based line indices of the lore_bible §1 section, or None."""
    start = None
    for i, line in enumerate(lines):
        if line.strip() == CANON_RULES_HEADER:
            start = i
            break
    if start is None:
        return None
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if lines[j].startswith("## "):
            end = j
            break
    return start, end


def _check_retired_name_leaks(repo: Path, index: dict) -> list[dict]:
    """#321: retired names must not leak into design docs outside lore_bible §1."""
    retired = {r["name"]: r.get("former_of", "") for r in index.get("retired_names", [])}
    if not retired:
        return []
    allow = _load_retired_allowlist(repo)
    findings: list[dict] = []
    scope = repo / "docs" / "design"
    if not scope.is_dir():
        return findings
    for path in sorted(scope.rglob("*.md")):
        rel = path.relative_to(repo).as_posix()
        lines = path.read_text(encoding="utf-8").splitlines()
        skip = _canon_rules_span(lines) if rel == LORE_BIBLE_REL else None
        for lineno, line in enumerate(lines, 1):
            if skip is not None and skip[0] <= lineno - 1 < skip[1]:
                continue
            for name, former_of in retired.items():
                pat = re.compile(r"(?<![0-9A-Za-z_])" + re.escape(name) +
                                 r"(?![0-9A-Za-z_])")
                if not pat.search(line):
                    continue
                if any(a == rel and b == name and (not sub or sub in line)
                       for a, b, sub in allow):
                    continue
                findings.append(_finding(
                    "retired-name-leak",
                    f"{rel}:{lineno}: retired name {name!r} (former slot "
                    f"{former_of!r}) outside lore_bible §1 rule 5 — deliberate "
                    f"mentions belong in {RETIRED_LEAK_ALLOWLIST_REL}",
                    file=rel, line=lineno, name=name, former_of=former_of))
    return findings


def check_index_coverage(world_map: dict, index: dict) -> list[dict]:
    """Every world_map.json key must reach the index or be on a commented skip list."""
    findings: list[dict] = []
    idx_regions = {r["id"]: r for r in index.get("regions", [])}
    idx_chars = {c["id"]: c for c in index.get("characters", [])}
    for region in world_map.get("continent", {}).get("regions", []):
        rid = region.get("id")
        ir = idx_regions.get(rid)
        if ir is None:
            findings.append(_finding("index-coverage",
                                     f"region {rid!r} missing from index entirely",
                                     region=rid))
            continue
        for key in region:
            if key not in ir and key not in REGION_KEY_SKIP:
                findings.append(_finding(
                    "index-coverage",
                    f"region {rid!r}: key {key!r} dropped by the index "
                    f"(not on the commented skip list)", region=rid, key=key))
        for link in region.get("characters") or []:
            lid = link.get("id")
            ilink = next((l for l in (idx_chars.get(lid) or {}).get("links", [])
                          if l.get("region_id") == rid), None)
            if ilink is None:
                findings.append(_finding(
                    "index-coverage",
                    f"character link {lid!r} on region {rid!r} missing from index",
                    region=rid, character=lid))
                continue
            for key in link:
                if key in LINK_KEY_SKIP:
                    continue
                if key not in ilink:
                    findings.append(_finding(
                        "index-coverage",
                        f"link {lid!r} on {rid!r}: key {key!r} dropped by the index",
                        region=rid, character=lid, key=key))
        for b in region.get("buildings") or []:
            bid = b.get("id")
            ib = next((x for x in ir.get("buildings") or [] if x.get("id") == bid), None)
            if ib is None:
                findings.append(_finding(
                    "index-coverage",
                    f"building {bid!r} of region {rid!r} missing from index "
                    f"(the #284 regression shape)", region=rid, building=bid))
                continue
            for key in b:
                if key not in ib and key not in BUILDING_KEY_SKIP:
                    findings.append(_finding(
                        "index-coverage",
                        f"building {bid!r}: key {key!r} dropped by the index",
                        region=rid, building=bid, key=key))
    return findings


def _finding(rule: str, message: str, **extra) -> dict:
    f = {"rule": rule, "message": message}
    f.update(extra)
    return f


def _png_size(path: Path) -> tuple[int, int]:
    """Read (width, height) from a PNG IHDR chunk, stdlib only."""
    with path.open("rb") as fh:
        header = fh.read(24)
    if len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{path}: not a PNG")
    if header[12:16] != b"IHDR":
        raise ValueError(f"{path}: first chunk is not IHDR")
    width, height = struct.unpack(">II", header[16:24])
    return width, height


def _check_plate(repo: Path) -> list[dict]:
    """Plate hash + size must match the actual asset (roadmap rule 5)."""
    findings = []
    wm_path = repo / WORLD_MAP_REL
    try:
        data = json.loads(wm_path.read_text(encoding="utf-8"))
        continent = data["continent"]
        plate = {
            "path": continent["plate_path"],
            "size": continent["plate_size"],
            "sha256": continent["plate_sha256"],
        }
    except (OSError, json.JSONDecodeError, KeyError, TypeError) as exc:
        return [_finding("world-map-parse", f"{WORLD_MAP_REL}: cannot read plate fields: {exc}")]

    plate_path = repo / plate["path"]
    if not plate_path.is_file():
        return [_finding("plate-missing", f"plate asset not in repo: {plate['path']}")]
    digest = hashlib.sha256(plate_path.read_bytes()).hexdigest()
    if digest != plate["sha256"]:
        findings.append(_finding(
            "plate-hash",
            f"plate hash mismatch: {plate['path']} is {digest}, "
            f"world_map.json says {plate['sha256']} — pins would land wrong; "
            f"re-lock or re-hash before drawing",
            file=plate["path"]))
    try:
        actual_size = list(_png_size(plate_path))
    except ValueError as exc:
        findings.append(_finding("plate-size", str(exc), file=plate["path"]))
    else:
        if actual_size != list(plate["size"]):
            findings.append(_finding(
                "plate-size",
                f"plate size mismatch: {plate['path']} is {actual_size}, "
                f"world_map.json says {plate['size']}",
                file=plate["path"]))
    return findings


def _check_briefs(index: dict) -> tuple[list[dict], list[dict]]:
    """playable/boss/elite without a brief → failure; figure/anonymous → gap."""
    failures, gaps = [], []
    for c in index.get("characters", []):
        if c.get("brief") is None:
            if c.get("kind") in BRIEF_KINDS:
                failures.append(_finding(
                    "missing-brief",
                    f"{c['id']} ({c.get('kind')}) has no brief file under "
                    f"{CHARACTERS_DIR_REL}/",
                    character=c["id"]))
            else:
                gaps.append(_finding(
                    "no-brief",
                    f"{c['id']} ({c.get('kind')}) has no brief file — allowed "
                    f"for figures/anonymous, but it cannot be pinned to art",
                    character=c["id"]))
    return failures, gaps


def _check_squad2_gaps(index: dict) -> list[dict]:
    """Squad-2 members with no lore_bible §5 entry: open gap, not a failure."""
    gaps = []
    for c in index.get("characters", []):
        if c.get("squad") == 2 and c.get("lore") is None:
            src = c.get("squad_source") or {}
            gaps.append(_finding(
                "squad2-bible-gap",
                f"{c['id']} (squad 2) has no lore_bible §5 section "
                f"(squad membership source: {src.get('file', '?')}) — open gap",
                character=c["id"], source=src))
    return gaps


def _check_untyped_pin_roles(index: dict) -> list[dict]:
    gaps = []
    for r in index.get("regions", []):
        for link in r.get("characters", []):
            if link.get("role") is None:
                gaps.append(_finding(
                    "untyped-pin-role",
                    f"pin {r['id']} links {link.get('id')} with role null — "
                    f"render as '?' until typed",
                    region=r["id"], character=link.get("id")))
    return gaps


# Anonymous mysteries never get a portrait by design; the other gaps are
# real missing identity stills.
ANONYMOUS_IDS = frozenset({"client", "childhood_friend"})


def _check_portraits(repo: Path, index: dict) -> tuple[list[dict], list[dict], list[dict]]:
    """U1 (#273) portrait rules: gaps + tier warnings; mapping rot fails loudly."""
    failures: list[dict] = []
    gaps: list[dict] = []
    warnings: list[dict] = []
    ids = [c["id"] for c in index.get("characters", [])]
    try:
        pmap = lore_portraits.portrait_map(repo, ids)
    except LoreIndexError as exc:
        failures.append(_finding("portrait-map", f"portrait mapping broken: {exc}"))
        return failures, gaps, warnings
    for cid, rec in pmap.items():
        if not rec["available"]:
            note = ("anonymous mystery, no portrait by design"
                    if cid in ANONYMOUS_IDS else "no identity still mapped")
            gaps.append(_finding("portrait-gap", f"{cid}: no portrait ({note})",
                                 character=cid))
        elif rec["tier"] is None:
            warnings.append(_finding(
                "portrait-tier-null",
                f"{cid}: portrait {rec['path']} is not tracked in "
                f"{lore_portraits.MANIFEST_REL} — tier unknown (never guessed), "
                f"masked under safe=1",
                character=cid, file=rec["path"]))
    return failures, gaps, warnings


def _check_box_paths(repo: Path) -> list[dict]:
    """Box-only /workspace/... paths in the lore sources → warning."""
    warnings = []
    scan = list(LORE_SCAN_FILES)
    chars_dir = repo / CHARACTERS_DIR_REL
    if chars_dir.is_dir():
        scan.extend(str(p.relative_to(repo)) for p in sorted(chars_dir.rglob("*.md")))
    for rel in scan:
        path = repo / rel
        if not path.is_file():
            continue
        for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if BOX_PATH_PREFIX in line:
                warnings.append(_finding(
                    "box-only-path",
                    f"{rel}:{i}: box-only path not yet in repo: "
                    f"{line.strip()[:120]}",
                    file=rel, line=i))
    return warnings


def lint(repo: Path) -> dict:
    """Run all lore lint rules against the checkout at ``repo``."""
    repo = Path(repo)
    failures: list[dict] = []
    gaps: list[dict] = []
    warnings: list[dict] = []

    index = None
    try:
        index = build_index(repo)
    except LoreIndexError as exc:
        failures.append(_finding("index-build", f"lore index is not servable: {exc}"))

    failures.extend(_check_plate(repo))

    if index is not None:
        brief_failures, brief_gaps = _check_briefs(index)
        failures.extend(brief_failures)
        gaps.extend(brief_gaps)
        gaps.extend(_check_squad2_gaps(index))
        gaps.extend(_check_untyped_pin_roles(index))
        p_failures, p_gaps, p_warnings = _check_portraits(repo, index)
        failures.extend(p_failures)
        gaps.extend(p_gaps)
        warnings.extend(p_warnings)
        # #294 part 1: world_map.json keys must not be dropped by the index
        try:
            wm = json.loads((repo / WORLD_MAP_REL).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            failures.append(_finding("world-map-parse", f"{WORLD_MAP_REL}: {exc}"))
        else:
            failures.extend(check_index_coverage(wm, index))
        # #321: retired names must not leak into design docs outside §1
        failures.extend(_check_retired_name_leaks(repo, index))

    warnings.extend(_check_box_paths(repo))

    portrait_gaps = sum(1 for g in gaps if g["rule"] == "portrait-gap")
    tier_warnings = sum(1 for w in warnings if w["rule"] == "portrait-tier-null")
    retired_leaks = sum(1 for f in failures if f["rule"] == "retired-name-leak")
    return {
        "ok": not failures,
        "failures": failures,
        "gaps": gaps,
        "warnings": warnings,
        "counts": {
            "failures": len(failures),
            "gaps": len(gaps),
            "warnings": len(warnings),
            "characters": len(index["characters"]) if index else 0,
            "regions": len(index["regions"]) if index else 0,
            "edges": len(index["graph"]["edges"]) if index else 0,
            "portrait_gaps": portrait_gaps,
            "portrait_tier_unknown": tier_warnings,
            "retired_name_leaks": retired_leaks,
        },
    }


def _print_human(report: dict, repo: Path) -> None:
    print(f"lore lint on {repo}")
    for f in report["failures"]:
        print(f"  FAIL  [{f['rule']}] {f['message']}")
    for g in report["gaps"]:
        print(f"  GAP   [{g['rule']}] {g['message']}")
    for w in report["warnings"]:
        print(f"  WARN  [{w['rule']}] {w['message']}")
    c = report["counts"]
    print(f"  -> ok={report['ok']}  failures={c['failures']} gaps={c['gaps']} "
          f"warnings={c['warnings']} (index: {c['characters']} characters, "
          f"{c['regions']} regions, {c['edges']} edges)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lore lint (#262 lane A)")
    parser.add_argument("--repo", default=str(REPO_ROOT), help="checkout to lint")
    parser.add_argument("--json", action="store_true", help="print the JSON report")
    args = parser.parse_args(argv)

    repo = Path(args.repo).resolve()
    report = lint(repo)
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        _print_human(report, repo)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
