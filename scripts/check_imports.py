#!/usr/bin/env python3
"""
Check all Python files for import errors.

This script:
1. Clears __pycache__ directories to ensure fresh compilation
2. Attempts to import all Python modules
3. Reports any import errors (missing imports, syntax errors, etc.)

Usage:
    python scripts/check_imports.py

Exit codes:
    0 - All imports successful
    1 - Import errors found
"""

import sys
import os
import importlib.util
import shutil
import argparse


def clear_pycache(root_dir: str) -> None:
    """Remove all __pycache__ directories."""
    for root, dirs, files in os.walk(root_dir):
        if '__pycache__' in dirs:
            cache_path = os.path.join(root, '__pycache__')
            shutil.rmtree(cache_path)


def find_py_files(root_dir: str, exclude_dirs: set = None) -> list:
    """Find all Python files, excluding specified directories."""
    exclude_dirs = exclude_dirs or {'__pycache__', '.venv', 'node_modules', '.git', 'legacy', 'analysis'}
    py_files = []

    for root, dirs, files in os.walk(root_dir):
        # Skip excluded directories
        dirs[:] = [d for d in dirs if d not in exclude_dirs]

        for f in files:
            if f.endswith('.py'):
                py_files.append(os.path.join(root, f))

    return py_files


def check_import(filepath: str, project_root: str) -> str | None:
    """
    Try to import a Python file and return any error.

    Returns None if successful, error message otherwise.
    """
    # Ensure project root is in path
    if project_root not in sys.path:
        sys.path.insert(0, project_root)

    # Also add backend/server/ to path (matches server.py behavior)
    # This allows imports like 'from api.xxx' and 'from repositories.xxx'
    server_path = os.path.join(project_root, "backend", "server")
    if server_path not in sys.path:
        sys.path.insert(0, server_path)

    # Add ui/ to path for tui imports
    ui_path = os.path.join(project_root, "ui")
    if ui_path not in sys.path:
        sys.path.insert(0, ui_path)

    # Generate module name from path
    rel_path = os.path.relpath(filepath, project_root)
    module_name = rel_path.replace(os.sep, '.').replace('.py', '')

    try:
        spec = importlib.util.spec_from_file_location(module_name, filepath)
        if spec is None or spec.loader is None:
            return f"Could not load spec for {filepath}"

        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return None

    except NameError as e:
        return f"NameError: {e}"
    except ImportError as e:
        return f"ImportError: {e}"
    except SyntaxError as e:
        return f"SyntaxError: {e}"
    except Exception as e:
        return f"{type(e).__name__}: {e}"


def main():
    parser = argparse.ArgumentParser(description="Check Python files for import errors")
    parser.add_argument("--no-clear-cache", action="store_true",
                        help="Don't clear __pycache__ before checking")
    parser.add_argument("--folders", nargs="+", default=["backend", "ui/tui", "contracts"],
                        help="Folders to check (default: backend ui/tui contracts)")
    parser.add_argument("-v", "--verbose", action="store_true",
                        help="Show all files being checked")
    args = parser.parse_args()

    # Determine project root (parent of scripts folder)
    script_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.dirname(script_dir)

    # Clear cache unless disabled
    if not args.no_clear_cache:
        print("Clearing __pycache__ directories...")
        for folder in args.folders:
            folder_path = os.path.join(project_root, folder)
            if os.path.exists(folder_path):
                clear_pycache(folder_path)

    # Check all files
    print(f"Checking Python imports in: {', '.join(args.folders)}")
    errors = []
    checked = 0

    for folder in args.folders:
        folder_path = os.path.join(project_root, folder)
        if not os.path.exists(folder_path):
            print(f"  Warning: {folder} not found, skipping")
            continue

        for filepath in find_py_files(folder_path):
            checked += 1
            rel_path = os.path.relpath(filepath, project_root)

            if args.verbose:
                print(f"  Checking: {rel_path}")

            err = check_import(filepath, project_root)
            if err:
                errors.append((rel_path, err))

    # Report results
    print(f"\nChecked {checked} files")

    if errors:
        print(f"\n❌ Found {len(errors)} files with import errors:\n")
        for filepath, err in errors:
            print(f"  {filepath}")
            print(f"    └─ {err}\n")
        return 1
    else:
        print("✓ All imports successful")
        return 0


if __name__ == "__main__":
    sys.exit(main())
