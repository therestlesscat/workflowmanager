#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Pre-commit check to verify no hardcoded workflow-specific values in engine/ or modules/

Usage:
    python check_generic_design.py

This script scans for common hardcoded workflow-specific patterns and fails if found.
"""

import os
import re
import sys
import io
from pathlib import Path

# Ensure UTF-8 encoding for output
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# Workflow-specific terms that should NEVER appear in engine/ or modules/
FORBIDDEN_TERMS = [
    'aesthetic_concepts',
    'aesthetic_title',
    'aesthetic_description',
    'aesthetic_emotional_summary',
    'sora',
    'leonardo',
    'midjourney',
    'video_prompts',
    'motion_2_0',
    'midjourney_animate',
    'SORA_1_A',
    'SORA_2_A',
    'PHOENIX_1_0_A',
    'LEONARDO_ANIME_XL_A',
    'MIDJOURNEY_A',
    'MIDJOURNEY_B',
]

# Directories to check
CHECK_DIRS = ['engine', 'modules']

# Files to exclude from check
EXCLUDE_FILES = [
    '__init__.py',
    '__pycache__',
    '.pyc',
    'check_generic_design.py',  # This file itself
]

def should_check_file(file_path: str) -> bool:
    """Determine if file should be checked"""
    if any(excl in file_path for excl in EXCLUDE_FILES):
        return False
    return file_path.endswith('.py')

def check_file(file_path: Path) -> list:
    """Check a single file for forbidden terms"""
    violations = []

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
            lines = content.split('\n')

        in_docstring = False
        docstring_delimiter = None

        for line_num, line in enumerate(lines, 1):
            stripped = line.strip()

            # Track docstring state
            if '"""' in stripped:
                if in_docstring and docstring_delimiter == '"""':
                    in_docstring = False
                    docstring_delimiter = None
                else:
                    in_docstring = True
                    docstring_delimiter = '"""'
                continue
            elif "'''" in stripped:
                if in_docstring and docstring_delimiter == "'''":
                    in_docstring = False
                    docstring_delimiter = None
                else:
                    in_docstring = True
                    docstring_delimiter = "'''"
                continue

            # Skip if in docstring
            if in_docstring:
                continue

            # Skip comments
            if stripped.startswith('#'):
                continue

            # Skip examples in descriptions (e.g., 'example')
            if 'e.g.,' in line or '(e.g.' in line:
                continue

            # Check for forbidden terms in code
            for term in FORBIDDEN_TERMS:
                # Look for the term as a string literal
                if f"'{term}'" in line or f'"{term}"' in line:
                    violations.append({
                        'file': str(file_path),
                        'line': line_num,
                        'term': term,
                        'content': line.strip()
                    })

    except Exception as e:
        print(f"Error reading {file_path}: {e}")

    return violations

def main():
    """Main check function"""
    print("Checking for hardcoded workflow-specific values...")
    print(f"Scanning: {', '.join(CHECK_DIRS)}")
    print()

    all_violations = []
    checked_files = 0

    # Get the modular directory path
    script_dir = Path(__file__).parent

    for check_dir in CHECK_DIRS:
        dir_path = script_dir / check_dir

        if not dir_path.exists():
            print(f"WARNING: Directory not found: {dir_path}")
            continue

        # Walk through directory
        for root, dirs, files in os.walk(dir_path):
            for file in files:
                file_path = Path(root) / file

                if should_check_file(str(file_path)):
                    checked_files += 1
                    violations = check_file(file_path)
                    all_violations.extend(violations)

    # Report results
    print(f"Checked {checked_files} files")
    print()

    if all_violations:
        print("VIOLATIONS FOUND:")
        print("=" * 80)
        print()

        # Group by file
        by_file = {}
        for v in all_violations:
            file = v['file']
            if file not in by_file:
                by_file[file] = []
            by_file[file].append(v)

        for file, violations in sorted(by_file.items()):
            print(f"File: {file}")
            for v in violations:
                print(f"   Line {v['line']}: Found hardcoded '{v['term']}'")
                print(f"   > {v['content']}")
                print()

        print("=" * 80)
        print()
        print("🚨 CRITICAL: Hardcoded workflow-specific values found!")
        print()
        print("These values should be:")
        print("  1. Moved to workflow JSON configuration")
        print("  2. Made configurable via module inputs")
        print("  3. Retrieved dynamically from state")
        print()
        print("See DESIGN_PRINCIPLES.md for guidelines.")
        print()

        sys.exit(1)
    else:
        print("✅ No hardcoded workflow-specific values found!")
        print("✅ Generic design principles verified!")
        print()
        sys.exit(0)

if __name__ == '__main__':
    main()
