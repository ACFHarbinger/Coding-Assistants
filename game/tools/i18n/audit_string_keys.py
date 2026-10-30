#!/usr/bin/env python3
"""RP-26H String Key Audit Tool.

Audits the string keys in strings.csv to find:
1. Unused keys (not referenced by any tr() call)
2. Keys built dynamically that checkers cannot see
3. Places that show raw keys when translation is missing

Usage:
    python3 game/tools/i18n/audit_string_keys.py
"""

import csv
import re
import sys
from pathlib import Path
from collections import defaultdict

# Project root
PROJECT_ROOT = Path(__file__).resolve().parents[3]

# Files to scan
SCENES_DIR = PROJECT_ROOT / "game" / "scenes"
SCRIPTS_DIR = PROJECT_ROOT / "game" / "scripts"
TESTS_DIR = PROJECT_ROOT / "game" / "tests"
STRINGS_CSV = PROJECT_ROOT / "game" / "i18n" / "strings.csv"


def load_keys_from_csv() -> dict:
    """Load all keys from strings.csv."""
    keys = {}
    
    if not STRINGS_CSV.exists():
        print(f"Error: {STRINGS_CSV} not found")
        return keys
    
    with open(STRINGS_CSV, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            if 'keys' in row and row['keys']:
                key = row['keys']
                english = row.get('en', '')
                keys[key] = english
    
    return keys


def find_used_keys_in_gd_files() -> set:
    """Find all keys used in GDScript files via tr() calls."""
    used_keys = set()
    
    dirs_to_scan = [SCRIPTS_DIR, TESTS_DIR]
    if SCENES_DIR.exists():
        dirs_to_scan.append(SCENES_DIR)
    
    for base_dir in dirs_to_scan:
        if not base_dir.exists():
            continue
        
        for gd_file in base_dir.rglob('*.gd'):
            find_keys_in_gd_file(gd_file, used_keys)
        
        # Also scan .tscn files
        for tscn_file in base_dir.rglob('*.tscn'):
            find_keys_in_tscn_file(tscn_file, used_keys)
    
    return used_keys


def find_keys_in_gd_file(file_path: Path, used_keys: set):
    """Find tr() calls in a GDScript file."""
    try:
        content = file_path.read_text(encoding='utf-8')
    except (OSError, UnicodeError):
        return
    
    # Look for tr("key") or tr('key') or translate("key") patterns
    patterns = [
        r'tr\("([^"]+)"\)',
        r"tr\('([^']+)'\)",
        r'translate\("([^"]+)"\)',
        r"translate\('([^']+)'\)",
        r'tr\s*\(\s*"([^"]+)"\s*\)',
    ]
    
    for pattern in patterns:
        for match in re.finditer(pattern, content):
            key = match.group(1)
            # Handle keys that might have variables concatenated
            if '.' in key and not key.startswith('card.'):  # card. keys are special
                used_keys.add(key)


def find_keys_in_tscn_file(file_path: Path, used_keys: set):
    """Find tr() calls in a Godot scene file."""
    try:
        content = file_path.read_text(encoding='utf-8')
    except (OSError, UnicodeError):
        return
    
    # Scene files might have text = tr("key") patterns
    patterns = [
        r'text\s*=\s*tr\("([^"]+)"\)',
        r'text\s*=\s*translate\("([^"]+)"\)',
        r'tr\("([^"]+)"\)',
    ]
    
    for pattern in patterns:
        for match in re.finditer(pattern, content):
            key = match.group(1)
            if '.' in key:
                used_keys.add(key)


def find_dynamic_keys() -> list:
    """Find keys that are built dynamically that checkers cannot see."""
    dynamic_keys = []
    
    # Look for patterns like tr("card." + variable) or tr(variable)
    patterns = [
        r'tr\("([^"]+)"\s*\+',  # tr("prefix" + ...
        r'tr\(\s*"([^"]+)"\s*\+',
        r'tr\([^"\']+[^"\']+[^"\')]',  # tr(something_without_quotes)
        r'tr\(\s*[A-Za-z_][A-Za-z0-9_]*\s*\)',  # tr(variable)
    ]
    
    dirs_to_scan = [SCRIPTS_DIR, TESTS_DIR]
    if SCENES_DIR.exists():
        dirs_to_scan.append(SCENES_DIR)
    
    for base_dir in dirs_to_scan:
        if not base_dir.exists():
            continue
        
        for gd_file in base_dir.rglob('*.gd'):
            try:
                content = gd_file.read_text(encoding='utf-8')
                for line_num, line in enumerate(content.split('\n'), 1):
                    for pattern in patterns[:2]:  # Only check string + pattern for now
                        if re.search(pattern, line):
                            dynamic_keys.append(f"{gd_file}:{line_num}")
                            
                    # Look for tr(variable) without quotes
                    if re.search(r'tr\([^"\']+[^"\')]', line):
                        dynamic_keys.append(f"{gd_file}:{line_num}")
            except (OSError, UnicodeError):
                continue
    
    return dynamic_keys


def find_raw_key_display() -> list:
    """Find places that might show raw keys when translation is missing."""
    raw_displays = []
    
    # Look for patterns where a key might be displayed directly
    # This is tricky - we need to look for cases where the key itself might be shown
    # For example: some_label.text = some_key (instead of tr(some_key))
    
    patterns = [
        r'\.text\s*=\s*[A-Za-z_][A-Za-z0-9_.]*\s*(?!tr\()',  # .text = key without tr()
        r'print\(\s*[A-Za-z_][A-Za-z0-9_.]*\s*\)',  # print(key) might show raw key
    ]
    
    dirs_to_scan = [SCRIPTS_DIR, TESTS_DIR]
    
    for base_dir in dirs_to_scan:
        if not base_dir.exists():
            continue
        
        for gd_file in base_dir.rglob('*.gd'):
            try:
                content = gd_file.read_text(encoding='utf-8')
                for line_num, line in enumerate(content.split('\n'), 1):
                    # Skip lines that use tr()
                    if 'tr(' in line or 'translate(' in line:
                        continue
                    
                    for pattern in patterns:
                        if re.search(pattern, line):
                            # Check if this looks like it could be a key
                            if '.' in line and ('ui.' in line or 'battle.' in line or 'card.' in line):
                                raw_displays.append(f"{gd_file}:{line_num}: {line.strip()}")
            except (OSError, UnicodeError):
                continue
    
    return raw_displays


def main():
    print("=== RP-26H String Key Audit ===\n")
    
    # Load all keys from CSV
    all_keys = load_keys_from_csv()
    print(f"Total keys in {STRINGS_CSV.name}: {len(all_keys)}")
    
    # Find used keys
    used_keys = find_used_keys_in_gd_files()
    print(f"Keys used in GDScript/TS Files: {len(used_keys)}")
    
    # Find unused keys
    unused_keys = set(all_keys.keys()) - used_keys
    print(f"\n🔍 Unused keys: {len(unused_keys)}")
    
    if unused_keys:
        print("Unused keys:")
        for key in sorted(unused_keys):
            print(f"  ❌ {key} = '{all_keys[key]}'")
    
    # Find dynamic keys
    dynamic_keys = find_dynamic_keys()
    print(f"\n🔧 Dynamic keys (checkers can't see): {len(dynamic_keys)}")
    
    if dynamic_keys:
        print("Dynamic key patterns:")
        for item in dynamic_keys:
            print(f"  ⚠️  {item}")
    
    # Find raw key displays
    raw_displays = find_raw_key_display()
    print(f"\n📝 Raw key display candidates: {len(raw_displays)}")
    
    if raw_displays:
        print("Potential raw key displays:")
        for item in raw_displays:
            print(f"  ⚠️  {item}")
    
    # Summary
    print(f"\n=== Summary ===")
    print(f"Total keys: {len(all_keys)}")
    print(f"Used keys: {len(used_keys)}")
    print(f"Unused keys: {len(unused_keys)}")
    print(f"Dynamic key patterns: {len(dynamic_keys)}")
    print(f"Raw key display candidates: {len(raw_displays)}")
    
    if not unused_keys and not dynamic_keys and not raw_displays:
        print("✅ No issues found!")
    else:
        print("⚠️  Issues found - see above for details")


if __name__ == "__main__":
    main()