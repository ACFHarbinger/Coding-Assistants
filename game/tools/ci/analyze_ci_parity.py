#!/usr/bin/env python3
"""Compare checker/test invocations in the local and Actions CI sources.

This is a lexical command inventory, not a shell/YAML interpreter. Setup,
messages and comments are excluded. Both runners use literal tool paths.
"""

from pathlib import Path
import re

PROJECT_ROOT = Path(__file__).resolve().parents[3]
LOCAL_RUN_PATH = PROJECT_ROOT / "game/tools/ci/local_run.sh"
GODOT_GAME_YML_PATH = PROJECT_ROOT / ".github/workflows/godot-game.yml"
ALLOW_LIST_PATH = PROJECT_ROOT / "game/tools/ci/ci_parity_allowlist.txt"


def extract_commands(content: str) -> set[str]:
    lines = []
    for line in content.splitlines():
        stripped = line.strip().removeprefix("run: ")
        if stripped.startswith(("#", "echo ", "note ", "- name:")):
            continue
        lines.append(stripped)
    source = "\n".join(lines)
    commands = set(re.findall(r"\bpython3\s+(game/[\w/.-]+\.py)\b", source))
    commands.update(re.findall(r"res://tests/[\w.-]+\.gd", source))
    commands.update(re.findall(r"\b(game/tools/[\w/.-]+\.sh)\b", source))
    commands.update(re.findall(r"\./game/build/(?:[A-Za-z0-9._-]+/)?(rp_validate_\w+)\b", source))
    for name, pattern in {
        "ctest": r"\bctest\s+--(?:test-dir|preset)\b",
        "unittest_tools": r"python3\s+-m\s+unittest\s+discover\s+-s\s+game/tests/tools\b",
        "gdlint": r"\bgdlint\s+\$GD_FILES\b",
        "gdformat": r"\bgdformat\s+--check\b",
        "godot:check-only": r"--check-only\s+-s\b",
    }.items():
        if re.search(pattern, source):
            commands.add(name)
    return commands


def extract_commands_from_file(path: Path) -> set[str]:
    # Missing files must fail rather than compare as two empty inventories.
    return extract_commands(path.read_text(encoding="utf-8"))


def load_allow_list(path: Path = ALLOW_LIST_PATH) -> set[str]:
    allowed = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        name, separator, reason = line.partition("|")
        if not separator or not name.strip() or not reason.strip():
            raise ValueError("Each parity exception needs 'command | reason'")
        allowed.add(name.strip())
    return allowed


def differences(local: set[str], remote: set[str], allowed: set[str]) -> tuple[set[str], set[str]]:
    return local - remote - allowed, remote - local - allowed


def main() -> int:
    local = extract_commands_from_file(LOCAL_RUN_PATH)
    remote = extract_commands_from_file(GODOT_GAME_YML_PATH)
    only_local, only_remote = differences(local, remote, load_allow_list())
    print(f"local: {len(local)} checks; Actions: {len(remote)} checks")
    print(f"Only local: {sorted(only_local)}")
    print(f"Only Actions: {sorted(only_remote)}")
    return int(bool(only_local or only_remote))


if __name__ == "__main__":
    raise SystemExit(main())
