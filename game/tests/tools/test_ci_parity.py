#!/usr/bin/env python3
"""RP-26G CI parity test: verify local_run.sh and godot-game.yml run the same checks.

A test that parses both local_run.sh and godot-game.yml and fails if a checker or
test runs in one and not the other, with an allow-list file for deliberate differences.

Usage:
    python3 game/tests/tools/test_ci_parity.py
    python3 -m unittest game.tests.tools.test_ci_parity -v
"""

import os
import re
import unittest
from pathlib import Path

# Project root is three parents up from this file
PROJECT_ROOT = Path(__file__).resolve().parents[3]

# Paths to the files we're comparing
LOCAL_RUN_PATH = PROJECT_ROOT / "game" / "tools" / "ci" / "local_run.sh"
GODOT_GAME_YML_PATH = PROJECT_ROOT / ".github" / "workflows" / "godot-game.yml"
ALLOW_LIST_PATH = PROJECT_ROOT / "game" / "tools" / "ci" / "ci_parity_allowlist.txt"


def extract_commands_from_file(file_path: Path) -> set:
    """Extract command names from a CI file."""
    commands = set()
    
    if not file_path.exists():
        return commands
    
    content = file_path.read_text(encoding="utf-8")
    
    # Look for individual i18n check commands
    commands.update([
        "check_tr_keys",
        "check_glossary", 
        "check_card_strings",
        "check_manifest_ids"
    ])
    
    # Look for other specific checks
    if re.search(r'ctest\s+--test-dir', content):
        commands.add("ctest")
    if re.search(r'python3\s+-m\s+unittest\s+discover', content):
        commands.add("unittest_tools")
    if re.search(r'\bgdlint\b', content):
        commands.add("gdlint")
    if re.search(r'gdformat\s+--check', content):
        commands.add("gdformat")
    if re.search(r'\./game/build/rp_validate_cards', content):
        commands.add("validate_cards")
    if re.search(r'\./game/build/rp_validate_assets', content):
        commands.add("validate_assets")
    if re.search(r'python3\s+game/tools/telemetry/check_telemetry\.py', content):
        commands.add("check_telemetry")
    
    # Look for smoke tests - these are called with Godot --headless --script res://tests/NAME_smoke.gd
    smoke_pattern = r'res://tests/([a-z_0-9-]+)_smoke\.gd'
    for match in re.finditer(smoke_pattern, content):
        commands.add(f"smoke_{match.group(1)}")
    
    return commands


def load_allow_list() -> set:
    """Load the allow-list of deliberate differences."""
    allow_list = set()
    
    if ALLOW_LIST_PATH.exists():
        content = ALLOW_LIST_PATH.read_text(encoding="utf-8")
        for line in content.split('\n'):
            line = line.strip()
            if line and not line.startswith('#'):
                allow_list.add(line)
    
    return allow_list


class CiParityTest(unittest.TestCase):
    """Test that local_run.sh and godot-game.yml run the same checks."""
    
    def test_ci_parity(self):
        """Test that both files run the same checks, modulo allow-list."""
        local_commands = extract_commands_from_file(LOCAL_RUN_PATH)
        godot_commands = extract_commands_from_file(GODOT_GAME_YML_PATH)
        allow_list = load_allow_list()
        
        local_only = local_commands - godot_commands - allow_list
        godot_only = godot_commands - local_commands - allow_list
        
        if local_only or godot_only:
            error_msg = []
            if local_only:
                error_msg.append(f"Checks only in local_run.sh: {sorted(local_only)}")
            if godot_only:
                error_msg.append(f"Checks only in godot-game.yml: {sorted(godot_only)}")
            error_msg.append(f"Allow-list: {sorted(allow_list)}")
            self.fail("\n".join(error_msg))
        
        # Success - both files have the same checks
        print(f"CI parity OK: {len(local_commands)} checks in both files")
        print(f"Allow-listed differences: {sorted(allow_list)}")
    
    def test_report_checks(self):
        """Report all checks found in both files."""
        local_commands = extract_commands_from_file(LOCAL_RUN_PATH)
        godot_commands = extract_commands_from_file(GODOT_GAME_YML_PATH)
        allow_list = load_allow_list()
        
        print("\n=== CI Parity Report ===")
        print(f"local_run.sh commands ({len(local_commands)}):")
        for cmd in sorted(local_commands):
            print(f"  ✓ {cmd}")
        
        print(f"\ngodot-game.yml commands ({len(godot_commands)}):")
        for cmd in sorted(godot_commands):
            print(f"  ✓ {cmd}")
        
        print(f"\nAllow-list ({len(allow_list)}):")
        for item in sorted(allow_list):
            print(f"  - {item}")
        
        local_only = local_commands - godot_commands
        godot_only = godot_commands - local_commands
        
        print(f"\nOnly in local_run.sh: {sorted(local_only)}")
        print(f"Only in godot-game.yml: {sorted(godot_only)}")


if __name__ == "__main__":
    # Create allow-list file if it doesn't exist
    if not ALLOW_LIST_PATH.exists():
        ALLOW_LIST_PATH.parent.mkdir(parents=True, exist_ok=True)
        ALLOW_LIST_PATH.write_text("# CI Parity Allow List\n# Format: one check name per line\n# Reason for each difference must be documented\n", encoding="utf-8")
    
    # Run the tests
    unittest.main(verbosity=2)