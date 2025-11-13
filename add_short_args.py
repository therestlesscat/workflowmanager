"""Add shortened argument versions (-v and -afr) to argument parsers"""

# Fix original workflow_processor.py
with open('workflow_processor.py', 'r', encoding='utf-8') as f:
    content = f.read()

print("Adding shortened arguments to workflow_processor.py...")

# Replace --verbose with -v, --verbose
old_verbose = '    parser.add_argument("--verbose", action="store_true", help="Enable verbose logging")'
new_verbose = '    parser.add_argument("-v", "--verbose", action="store_true", help="Enable verbose logging")'

if old_verbose in content:
    content = content.replace(old_verbose, new_verbose)
    print("[OK] Added -v shortcut for --verbose")
else:
    print("[FAILED] Could not find --verbose argument")

# Replace --ask-for-refinement with -afr, --ask-for-refinement
old_afr = '    parser.add_argument("--ask-for-refinement", action="store_true", help="Enable prompt refinement option for step 2")'
new_afr = '    parser.add_argument("-afr", "--ask-for-refinement", action="store_true", help="Enable prompt refinement option for step 2")'

if old_afr in content:
    content = content.replace(old_afr, new_afr)
    print("[OK] Added -afr shortcut for --ask-for-refinement")
else:
    print("[FAILED] Could not find --ask-for-refinement argument")

with open('workflow_processor.py', 'w', encoding='utf-8') as f:
    f.write(content)

print()
print("=" * 70)

# Fix refactored main.py
with open('refactor/main.py', 'r', encoding='utf-8') as f:
    content = f.read()

print("Adding shortened arguments to refactor/main.py...")

# Replace --verbose with -v, --verbose (multi-line format)
old_verbose_refactor = '''    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose logging"
    )'''

new_verbose_refactor = '''    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose logging"
    )'''

if old_verbose_refactor in content:
    content = content.replace(old_verbose_refactor, new_verbose_refactor)
    print("[OK] Added -v shortcut for --verbose")
else:
    print("[FAILED] Could not find --verbose argument")

# Replace --ask-for-refinement with -afr, --ask-for-refinement (multi-line format)
old_afr_refactor = '''    parser.add_argument(
        "--ask-for-refinement",
        action="store_true",
        help="Enable prompt refinement option for steps 2, 3, and 6"
    )'''

new_afr_refactor = '''    parser.add_argument(
        "-afr", "--ask-for-refinement",
        action="store_true",
        help="Enable prompt refinement option for steps 2, 3, and 6"
    )'''

if old_afr_refactor in content:
    content = content.replace(old_afr_refactor, new_afr_refactor)
    print("[OK] Added -afr shortcut for --ask-for-refinement")
else:
    print("[FAILED] Could not find --ask-for-refinement argument")

with open('refactor/main.py', 'w', encoding='utf-8') as f:
    f.write(content)

print()
print("=" * 70)
print("SHORTENED ARGUMENTS ADDED")
print("=" * 70)
print()
print("You can now use:")
print("  -v           instead of --verbose")
print("  -afr         instead of --ask-for-refinement")
print()
