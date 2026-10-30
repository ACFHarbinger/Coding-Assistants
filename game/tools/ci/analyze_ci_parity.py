#!/usr/bin/env python3
"""Analyze differences between local_run.sh and godot-game.yml for RP-26G."""

import re
from pathlib import Path

# Project root is three parents up from this file (this file is in game/tools/ci/)
PROJECT_ROOT = Path(__file__).resolve().parents[3]

LOCAL_RUN_PATH = PROJECT_ROOT / "game" / "tools" / "ci" / "local_run.sh"
GODOT_GAME_YML_PATH = PROJECT_ROOT / ".github" / "workflows" / "godot-game.yml"

def extract_commands_from_local_run():
    """Extract command names from local_run.sh."""
    commands = set()
    
    if not LOCAL_RUN_PATH.exists():
        return commands
    
    content = LOCAL_RUN_PATH.read_text(encoding="utf-8")
    
    # Look for specific command patterns
    patterns = {
        'check_tr_keys': r'python3\s+game/tools/i18n/check_tr_keys\.py',
        'check_glossary': r'python3\s+game/tools/i18n/check_glossary\.py',
        'check_card_strings': r'python3\s+game/tools/i18n/check_card_strings\.py',
        'check_manifest_ids': r'python3\s+game/tools/assets/check_manifest_ids\.py',
        'ctest': r'ctest\s+--test-dir',
        'unittest_tools': r'python3\s+-m\s+unittest\s+discover\s+-s\s+game/tests/tools',
        'gdlint': r'\bgdlint\b',
        'gdformat': r'gdformat\s+--check',
        'validate_cards': r'./game/build/rp_validate_cards',
        'validate_assets': r'./game/build/rp_validate_assets',
        'check_telemetry': r'python3\s+game/tools/telemetry/check_telemetry\.py',
    }
    
    for name, pattern in patterns.items():
        if re.search(pattern, content):
            commands.add(name)
    
    # Look for smoke tests - match both res://tests/NAME_smoke.gd pattern
    smoke_pattern = r'res://tests/([a-z_0-9-]+)_smoke\.gd'
    for match in re.finditer(smoke_pattern, content):
        commands.add(f"smoke_{match.group(1)}")
    
    return commands

def extract_commands_from_godot_game_yml():
    """Extract command names from godot-game.yml."""
    commands = set()
    
    if not GODOT_GAME_YML_PATH.exists():
        return commands
    
    content = GODOT_GAME_YML_PATH.read_text(encoding="utf-8")
    
    # Look for specific command patterns
    patterns = {
        'check_tr_keys': r'python3\s+game/tools/i18n/check_tr_keys\.py',
        'check_glossary': r'python3\s+game/tools/i18n/check_glossary\.py',
        'check_card_strings': r'python3\s+game/tools/i18n/check_card_strings\.py',
        'check_manifest_ids': r'python3\s+game/tools/assets/check_manifest_ids\.py',
        'ctest': r'ctest\s+--test-dir',
        'unittest_tools': r'python3\s+-m\s+unittest\s+discover\s+-s\s+game/tests/tools',
        'gdlint': r'\bgdlint\b',
        'gdformat': r'gdformat\s+--check',
        'validate_cards': r'\./game/build/rp_validate_cards',
        'validate_assets': r'\./game/build/rp_validate_assets',
        'check_telemetry': r'python3\s+game/tools/telemetry/check_telemetry\.py',
    }
    
    for name, pattern in patterns.items():
        if re.search(pattern, content):
            commands.add(name)
    
    # Look for smoke tests - match both res://tests/NAME_smoke.gd pattern
    smoke_pattern = r'res://tests/([a-z_0-9-]+)_smoke\.gd'
    for match in re.finditer(smoke_pattern, content):
        commands.add(f"smoke_{match.group(1)}")
    
    return commands

def main():
    print("=== CI Parity Analysis ===")
    
    local_commands = extract_commands_from_local_run()
    godot_commands = extract_commands_from_godot_game_yml()
    
    print(f"\nCommands in local_run.sh ({len(local_commands)}):")
    for cmd in sorted(local_commands):
        print(f"  ✓ {cmd}")
    
    print(f"\nCommands in godot-game.yml ({len(godot_commands)}):")
    for cmd in sorted(godot_commands):
        print(f"  ✓ {cmd}")
    
    # Find differences
    local_only = local_commands - godot_commands
    godot_only = godot_commands - local_commands
    
    print(f"\n❌ Only in local_run.sh ({len(local_only)}):")
    for cmd in sorted(local_only):
        print(f"  - {cmd}")
    
    print(f"\n❌ Only in godot-game.yml ({len(godot_only)}):")
    for cmd in sorted(godot_only):
        print(f"  - {cmd}")
    
    if not local_only and not godot_only:
        print("\n✅ Perfect parity! Both files run the same checks.")
    else:
        print(f"\n⚠️  Differences found: {len(local_only)} local-only, {len(godot_only)} godot-only")

if __name__ == "__main__":
    main()