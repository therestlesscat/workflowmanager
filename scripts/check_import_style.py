#!/usr/bin/env python3
"""
Check Python import style rules.

Rules enforced:
1. Relative imports only for siblings (same directory): from .module import X
2. Parent imports must be absolute: from package.subpackage import X (not from .. import)

This ensures:
- Cross-directory dependencies are explicit and visible
- Refactoring breaks loudly rather than silently picking wrong modules

Usage:
    python scripts/check_import_style.py
    python scripts/check_import_style.py --folders backend ui/tui
    python scripts/check_import_style.py --fix  # Show what absolute import should be

Exit codes:
    0 - All imports follow style rules
    1 - Style violations found
"""

import sys
import os
import re
import argparse
from pathlib import Path
from typing import List, Tuple, Optional


# Regex patterns for import detection
PARENT_RELATIVE_IMPORT = re.compile(
    r'^from\s+\.\.+\s+import\s+',  # from .. import X or from ... import X
    re.MULTILINE
)
PARENT_RELATIVE_MODULE = re.compile(
    r'^from\s+(\.\.+\w*)\s+import\s+(.+)$',  # from ..module import X
    re.MULTILINE
)


def find_py_files(root_dir: str, exclude_dirs: set = None) -> List[Path]:
    """Find all Python files, excluding specified directories."""
    exclude_dirs = exclude_dirs or {
        '__pycache__', '.venv', 'node_modules', '.git',
        'legacy', 'analysis', 'venv', '.tox', 'dist', 'build'
    }

    root_path = Path(root_dir)
    py_files = []

    for path in root_path.rglob('*.py'):
        # Skip excluded directories
        if any(excluded in path.parts for excluded in exclude_dirs):
            continue
        py_files.append(path)

    return sorted(py_files)


def get_package_path(filepath: Path, project_root: Path) -> str:
    """
    Convert a file path to its package path.

    Example: /project/backend/db/repos/content.py -> backend.db.repos.content
    """
    rel_path = filepath.relative_to(project_root)
    # Remove .py extension and convert to dot notation
    parts = list(rel_path.parts)
    if parts[-1].endswith('.py'):
        parts[-1] = parts[-1][:-3]
    return '.'.join(parts)


def resolve_relative_import(
    dots: str,
    module: str,
    current_package: str
) -> str:
    """
    Resolve a relative import to an absolute path.

    Args:
        dots: The dots from the import (e.g., ".." or "...")
        module: The module being imported (e.g., "base" or "")
        current_package: The package of the current file (e.g., "backend.db.repos.content")

    Returns:
        The absolute import path
    """
    num_dots = len(dots)
    parts = current_package.split('.')

    # Go up directories based on number of dots
    # from . = same package (sibling)
    # from .. = parent package
    # from ... = grandparent package
    if num_dots > len(parts):
        return f"<invalid: too many dots for {current_package}>"

    # Remove 'num_dots' parts from the end (the last one is the module name itself)
    base_parts = parts[:-(num_dots)]

    if module:
        # Clean up module - might have submodules like "..utils" -> "utils"
        module = module.lstrip('.')
        return '.'.join(base_parts + [module])
    else:
        return '.'.join(base_parts)


def check_file(filepath: Path, project_root: Path) -> List[Tuple[int, str, str]]:
    """
    Check a single file for import style violations.

    Returns list of (line_number, violation_line, suggested_fix)
    """
    violations = []

    try:
        content = filepath.read_text(encoding='utf-8')
    except Exception as e:
        return [(0, f"Could not read file: {e}", "")]

    current_package = get_package_path(filepath, project_root)
    lines = content.split('\n')

    for line_num, line in enumerate(lines, start=1):
        stripped = line.strip()

        # Skip comments and empty lines
        if not stripped or stripped.startswith('#'):
            continue

        # Check for parent-relative imports: from .. import or from ..module import
        match = PARENT_RELATIVE_MODULE.match(stripped)
        if match:
            relative_part = match.group(1)  # e.g., ".." or "..module"
            imported = match.group(2)  # e.g., "X, Y" or "something"

            # Count dots and extract module name
            dots = ''
            module = ''
            for char in relative_part:
                if char == '.':
                    dots += char
                else:
                    module = relative_part[len(dots):]
                    break

            if len(dots) >= 2:  # from .. or more
                absolute_path = resolve_relative_import(dots, module, current_package)
                suggested = f"from {absolute_path} import {imported}"
                violations.append((line_num, stripped, suggested))

    return violations


def main():
    parser = argparse.ArgumentParser(
        description="Check Python import style rules",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Rules:
  - Relative imports only for siblings: from .module import X
  - Parent imports must be absolute: from package.sub import X (not from ..)

Examples:
  ✓ from .base import BaseRepository       (sibling - OK)
  ✓ from backend.db import Database        (absolute - OK)
  ✗ from .. import Database                (parent relative - BAD)
  ✗ from ..utils import uuid7_str          (parent relative - BAD)
"""
    )
    parser.add_argument(
        "--folders",
        nargs="+",
        default=["backend", "ui/tui", "contracts"],
        help="Folders to check (default: backend ui/tui contracts)"
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Show all files being checked"
    )
    parser.add_argument(
        "--fix",
        action="store_true",
        help="Show suggested fixes for violations"
    )
    args = parser.parse_args()

    # Determine project root
    script_dir = Path(__file__).parent.absolute()
    project_root = script_dir.parent

    print(f"Checking import style in: {', '.join(args.folders)}")

    all_violations = []
    checked = 0

    for folder in args.folders:
        folder_path = project_root / folder
        if not folder_path.exists():
            print(f"  Warning: {folder} not found, skipping")
            continue

        for filepath in find_py_files(folder_path):
            checked += 1
            rel_path = filepath.relative_to(project_root)

            if args.verbose:
                print(f"  Checking: {rel_path}")

            violations = check_file(filepath, project_root)
            if violations:
                all_violations.append((rel_path, violations))

    print(f"\nChecked {checked} files")

    if all_violations:
        total = sum(len(v) for _, v in all_violations)
        print(f"\n❌ Found {total} import style violations:\n")

        for filepath, violations in all_violations:
            print(f"  {filepath}")
            for line_num, violation, suggested in violations:
                print(f"    Line {line_num}: {violation}")
                if args.fix and suggested:
                    print(f"         Fix: {suggested}")
            print()

        print("Rule: Use absolute imports for parent packages (no 'from ..' imports)")
        print("      Relative imports allowed only for siblings (from .module import X)")
        return 1
    else:
        print("✓ All imports follow style rules")
        return 0


if __name__ == "__main__":
    sys.exit(main())
