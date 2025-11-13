"""Fix incorrectly indented first lines of functions"""

with open('workflow_processor.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

print("Fixing first lines of functions that are over-indented...")

fixes = []

# Find all function definitions and check their first line
for i in range(len(lines) - 1):
    line = lines[i]
    stripped = line.strip()

    # Check if this is a function definition
    if stripped.startswith('def ') and stripped.endswith(':'):
        # Get the indentation of the def line
        def_indent = len(line) - len(line.lstrip())

        # Look for the first non-empty, non-comment line after the def
        for j in range(i + 1, min(i + 10, len(lines))):
            next_line = lines[j]
            next_stripped = next_line.strip()

            # Skip docstrings (lines with """)
            if '"""' in next_stripped or "'''" in next_stripped:
                continue

            # Skip empty and comment lines
            if not next_stripped or next_stripped.startswith('#'):
                continue

            # This is the first actual code line
            next_indent = len(next_line) - len(next_line.lstrip())
            expected_indent = def_indent + 4

            # If it's indented MORE than expected, it might be wrong
            # But we need to be careful - it could be intentionally more (e.g., inside an if)
            # For now, just look for the specific case where it's 12 when def is at 4
            if def_indent == 4 and next_indent == 12:
                # This is suspicious - likely over-indented
                # Check if it's one of the patterns we know was wrongly indented
                if 'prompt_structure = execution.get' in next_line:
                    # Fix it
                    lines[j] = next_line[4:]  # Remove 4 spaces
                    fixes.append(j + 1)
                    print(f"[OK] Fixed line {j + 1} in function starting at line {i + 1}")

            break

if fixes:
    print(f"\nFixed {len(fixes)} function first lines")

    with open('workflow_processor.py', 'w', encoding='utf-8') as f:
        f.writelines(lines)
else:
    print("No function first lines needed fixing")

print()
print("Function first lines fix complete!")
