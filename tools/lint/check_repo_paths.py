#!/usr/bin/env python3
"""Offline, stdlib-only repo path-reference and dead-link linter (Issue #177).

Scans live docs, justfiles, CI workflows, scripts, pre-commit config, skills,
and project configs for:
  1. Dead relative Markdown links (``dead-link``).
  2. Missing ``docs/mkdocs.yml`` nav targets (``mkdocs-nav``).
  3. Re-introduced stale/retired paths after modularization S1-S10 & #168 (``stale-path``).
  4. Missing explicit repo-relative file paths in workflows, justfiles,
     pre-commit, CI scripts, and skills, plus missing ``res://test/`` targets
     (``missing-path``).

History files (STATUS.md, CHANGELOG.md, research notes, modularization docs,
roadmap proposals, notes, archives, logs), ``vendor/``, ``AGENTS.md``, and
protected filter files are intentionally excluded.

Usage:
    python3 tools/lint/check_repo_paths.py [--root DIR] [--json]
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import os
import re
import subprocess
import sys
from pathlib import Path

# Directories / exact paths treated as history, archives, external submodules,
# or governance/protected files (never linted as live references).
IGNORED_PREFIXES: tuple[str, ...] = (
    "vendor/",
    "docs/planning/research/",
    "docs/planning/modularization/",
    "docs/planning/roadmap-proposals/",
    "docs/planning/notes/",
    "docs/archive/",
    "scripts/archive/",
    ".agent/cache/",
    ".agent/archive/",
    ".agent/handoff/",
    ".git/",
)

IGNORED_EXACT: frozenset[str] = frozenset(
    {
        "STATUS.md",
        "docs/moon/CHANGELOG.md",
        "AGENTS.md",
        # Point-in-time historical reviews & pre-move research prompt
        "docs/planning/stitch-harness-gates-review.md",
        "docs/planning/stitch-harness-generator-review.md",
        "docs/planning/stitcher-v0-gate-report.md",
        ".agent/prompts/research/gemini-modularization.md",
        # Self & own unit tests intentionally contain retired path strings
        "tools/lint/check_repo_paths.py",
        "tools/lint/test/test_check_repo_paths.py",
    }
)

# Retired/moved path patterns from S1-S8 (#166, #177) and tests->test (#168).
STALE_PATH_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "tests/ dir renamed to test/ (#168)",
        re.compile(
            r"(?:^|[\s`'\"(=/:])"
            r"(?:pipeline/tests|pipeline\.tests|game/tests|game\.tests|res://tests\b|"
            r"harness/tests|harness\.tests|control/tests|control\.tests|"
            r"dashboard/tests|dashboard\.tests|"
            r"tools/stitch_harness/tests|tools/learned_judge/tests|"
            r"(?:pytest|discover\s+-s)\s+tests/|"
            r"(?:\.\./)+tests/(?:tools|native))"
        ),
    ),
    (
        "moved/removed path from S1-S8 (#166/#177)",
        re.compile(
            r"(?:^|[\s`'\"(=/:])"
            r"(?:art/llm/|"
            r"scripts/(?:install_godot_export_templates|sync_playtest_session|"
            r"apply_github_issue_updates_20260811|comment_github_progress_20260811|"
            r"comment_s4_flatbuffers)\.sh|"
            r"tools/art/hitl\b|tools\.art\.hitl\b|"
            r"tools/art/(?:comfyui|lora_training)\b|"
            r"game/tools/generate_placeholder_art\.py|"
            r"tools/learned_judge\b|tools\.learned_judge\b|"
            r"game/tools/audio/gen_sfx\.py|game\.tools\.audio\b|"
            r"tools/stitch_harness\b|tools\.stitch_harness\b|"
            r"game/tools/art/lora_training\b|"
            r"game/test/tools/test_hitl_art_tools\.py|"
            r"game/test/tools/test_eval_harness\.py|"
            r"game/tools/ci/validate_cards\.py)"
        ),
    ),
    (
        "top-level generation/ moved to pipeline/data/generation/ (S8, #177)",
        re.compile(
            r"(?<!data)(?:^|[\s`'\"(=/:])"
            r"generation/(?:llm|lora|eval|models-ledger\.csv|README\.md)"
        ),
    ),
    (
        "non-ComfyUI art tools moved to pipeline/src/assets/ and pipeline/test/assets/ (S9, #186)",
        re.compile(
            r"(?:^|[\s`'\"(=/:])"
            r"(?:game/tools/art/(?:arm_skin_warp|arm_track_check|assets_status|blender|"
            r"fx_over_idle|fx_over_idle_roster|icon_sheet|idle_loops|loop_seam|"
            r"opentoonz|rig_cutout|rig_preview|roster_montage)\b|"
            r"game/test/tools/(?:test_(?:arm_skin_warp|arm_track|assets_status|"
            r"fx_over_idle|fx_over_idle_roster|idle_loops|loop_seam|rig_cutout|"
            r"rig_preview|roster_montage)|_synthetic_clips)\.py|"
            r"game/test/tools/fixtures/rig_rest\b)"
        ),
    ),
    (
        "retired game/tools/art/ & ComfyUI tools/data moved to pipeline/ (S10, #191/#196)",
        re.compile(
            r"(?:^|[\s`'\"(=/:])"
            r"(?:game/tools/art(?:/|\b)|game\.tools\.art\b|"
            r"game/test/tools/(?:mocap_fixture|test_(?:asset_manifest|asset_rows_check|"
            r"character_lock_workflow|character_sheet(?:_cli|_schema)?|"
            r"clip_(?:arm_energy|compare|duplication|effect_travel|ghost|identity|"
            r"lessons|limb|metrics|run|sheet)|frame_metrics|guide_checks|icon_check|"
            r"motion_sources|ogv_encode|pose_(?:from_bvh|guide_preview|motion)|"
            r"regress(?:_skip_seeds)?|rig_record|sheet_status|skin_lock|sweep_batch|"
            r"take_record|verdict_export))\.py)"
        ),
    ),
)

MD_LINK_RE = re.compile(r"!?\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
MKDOCS_NAV_RE = re.compile(r":\s+([\w./-]+\.md)\s*$")
RES_TEST_RE = re.compile(r"res://test/([A-Za-z0-9_./-]+)")

REPO_PATH_RE = re.compile(
    r"(?<![A-Za-z0-9_./-])"
    r"((?:game|pipeline|control|dashboard|harness|tools|scripts|docs|config|\.github|\.agent)"
    r"/[A-Za-z0-9_./-]+\.[A-Za-z0-9]+)"
)

# Output / generated / example substrings skipped by explicit-path existence checks.
SKIP_PATH_SUBSTRINGS: tuple[str, ...] = (
    "build/",
    "bin/",
    "temp/",
    ".godot/",
    "dist/",
    "node_modules/",
    ".venv/",
    "example",
    "your-",
    "foo",
    "bar",
    "/tmp/",
    "build_stamp.json",
)


@dataclasses.dataclass(frozen=True)
class Finding:
    file: str
    line: int
    kind: str
    message: str

    def format_line(self) -> str:
        return f"{self.file}:{self.line}: [{self.kind}] {self.message}"

    def to_dict(self) -> dict[str, object]:
        return {
            "file": self.file,
            "line": self.line,
            "kind": self.kind,
            "message": self.message,
        }


def is_ignored(rel: str) -> bool:
    norm = rel.replace("\\", "/")
    if norm in IGNORED_EXACT:
        return True
    if norm.endswith(".log"):
        return True
    # protected filter files are never read by this linter (matched by name, not listed by path)
    if "banned" in norm.rsplit("/", 1)[-1]:
        return True
    return any(norm.startswith(prefix) for prefix in IGNORED_PREFIXES)


def _is_binary(raw: bytes) -> bool:
    return b"\x00" in raw[:4096]


def list_repo_files(root: Path) -> list[str]:
    """List tracked files via git ls-files, falling back to a directory walk."""
    if (root / ".git").exists():
        try:
            out = subprocess.check_output(
                ["git", "ls-files"],
                cwd=str(root),
                text=True,
                stderr=subprocess.DEVNULL,
            )
            return sorted(line.strip() for line in out.splitlines() if line.strip())
        except (OSError, subprocess.SubprocessError):
            pass

    files: list[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            d for d in dirnames if d not in (".git", "node_modules", "__pycache__", ".venv", "vendor")
        )
        for name in sorted(filenames):
            full = Path(dirpath) / name
            files.append(full.relative_to(root).as_posix())
    return files


def _is_ops_or_config_file(rel: str) -> bool:
    name = Path(rel).name
    if rel in ("justfile", ".pre-commit-config.yaml", "game/tools/ci/local_run.sh"):
        return True
    if name == "justfile" or name == "CMakeLists.txt":
        return True
    if rel.startswith((".github/workflows/", ".agent/skills/", ".agent/workflows/")):
        return True
    return False


def _is_stale_scan_target(rel: str) -> bool:
    if rel == "package-lock.json" or rel.startswith("pipeline/data/comfyui/clips/prompts/"):
        return False
    if rel.endswith(
        (".md", ".py", ".sh", ".gd", ".yml", ".yaml", ".toml", ".ini", ".cfg", ".cmake", ".json")
    ):
        return True
    name = Path(rel).name
    return name in ("justfile", "CMakeLists.txt")


def _check_markdown_links(root: Path, rel: str, lines: list[str]) -> list[Finding]:
    findings: list[Finding] = []
    parent = (root / rel).parent
    in_fence = False
    for lineno, line in enumerate(lines, start=1):
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        for match in MD_LINK_RE.finditer(line):
            target = match.group(2)
            if target.startswith(
                ("http://", "https://", "mailto:", "#", "file://", "res://", "user://")
            ):
                continue
            target_path = target.split("#", 1)[0].split("?", 1)[0]
            if not target_path:
                continue
            resolved = (parent / target_path).resolve()
            if not resolved.exists():
                findings.append(
                    Finding(
                        file=rel,
                        line=lineno,
                        kind="dead-link",
                        message=f"broken relative link '{target}'",
                    )
                )
    return findings


def _check_mkdocs_nav(root: Path) -> list[Finding]:
    mkdocs_path = root / "docs" / "mkdocs.yml"
    if not mkdocs_path.is_file():
        return []
    findings: list[Finding] = []
    text = mkdocs_path.read_text(encoding="utf-8", errors="ignore")
    for lineno, line in enumerate(text.splitlines(), start=1):
        if line.lstrip().startswith("#"):
            continue
        m = MKDOCS_NAV_RE.search(line)
        if not m:
            continue
        nav_rel = m.group(1)
        if not (root / "docs" / nav_rel).exists():
            findings.append(
                Finding(
                    file="docs/mkdocs.yml",
                    line=lineno,
                    kind="mkdocs-nav",
                    message=f"nav target 'docs/{nav_rel}' does not exist",
                )
            )
    return findings


def _check_stale_paths(rel: str, lines: list[str]) -> list[Finding]:
    findings: list[Finding] = []
    for lineno, line in enumerate(lines, start=1):
        for reason, rx in STALE_PATH_RULES:
            m = rx.search(line)
            if m:
                findings.append(
                    Finding(
                        file=rel,
                        line=lineno,
                        kind="stale-path",
                        message=f"retired path '{m.group(0).strip()}' ({reason})",
                    )
                )
                break
    return findings


def _check_explicit_ops_paths(root: Path, rel: str, lines: list[str]) -> list[Finding]:
    findings: list[Finding] = []
    in_fence = False
    is_md = rel.endswith(".md")
    for lineno, line in enumerate(lines, start=1):
        stripped = line.strip()
        if is_md and stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if stripped.startswith("#"):
            continue
        for match in REPO_PATH_RE.finditer(line):
            cand = match.group(1)
            if any(tok in cand for tok in SKIP_PATH_SUBSTRINGS):
                continue
            if "*" in cand or "<" in cand or ">" in cand or "$" in cand:
                continue
            # Ignore URLs containing matching path substrings (e.g. github.com/.../docs/foo.md)
            start = match.start(1)
            prefix = line[max(0, start - 16) : start]
            if "://" in prefix or ".com/" in prefix or ".org/" in prefix:
                continue
            if not (root / cand).exists():
                findings.append(
                    Finding(
                        file=rel,
                        line=lineno,
                        kind="missing-path",
                        message=f"referenced path '{cand}' does not exist",
                    )
                )
    return findings


def _check_res_test_paths(root: Path, rel: str, lines: list[str]) -> list[Finding]:
    findings: list[Finding] = []
    for lineno, line in enumerate(lines, start=1):
        for m in RES_TEST_RE.finditer(line):
            sub = m.group(1).rstrip(".,;:\"'`)")
            if any(c in sub for c in "*$<>"):
                continue
            if not (root / "game" / "test" / sub).exists():
                findings.append(
                    Finding(
                        file=rel,
                        line=lineno,
                        kind="missing-path",
                        message=f"referenced 'res://test/{sub}' does not exist under game/test/",
                    )
                )
    return findings


def scan_repo(root: Path) -> list[Finding]:
    root = root.resolve()
    findings: list[Finding] = []
    findings.extend(_check_mkdocs_nav(root))

    for rel in list_repo_files(root):
        if is_ignored(rel):
            continue
        path = root / rel
        if not path.is_file():
            continue
        try:
            raw = path.read_bytes()
        except OSError:
            continue
        if _is_binary(raw):
            continue
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue
        lines = text.splitlines()

        if rel.endswith(".md"):
            findings.extend(_check_markdown_links(root, rel, lines))
        if _is_stale_scan_target(rel):
            findings.extend(_check_stale_paths(rel, lines))
            findings.extend(_check_res_test_paths(root, rel, lines))
        if _is_ops_or_config_file(rel):
            findings.extend(_check_explicit_ops_paths(root, rel, lines))

    findings.sort(key=lambda f: (f.file, f.line, f.kind, f.message))
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="check_repo_paths",
        description="Offline stdlib-only repo path-reference and dead-link linter (#177).",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parents[2],
        help="Repository root directory (defaults to this checkout).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Emit machine-readable JSON output.",
    )
    args = parser.parse_args(argv)
    findings = scan_repo(args.root)

    if args.as_json:
        print(
            json.dumps(
                {
                    "ok": len(findings) == 0,
                    "count": len(findings),
                    "findings": [f.to_dict() for f in findings],
                },
                indent=2,
            )
        )
    else:
        for finding in findings:
            print(finding.format_line())
        if not findings:
            print("check_repo_paths: ok (0 broken links or stale path references)")
        else:
            print(f"check_repo_paths: FAILED ({len(findings)} issue(s))", file=sys.stderr)

    return 0 if not findings else 1


if __name__ == "__main__":
    raise SystemExit(main())
