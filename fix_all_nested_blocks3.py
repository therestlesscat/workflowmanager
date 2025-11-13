"""Fix all nested control blocks comprehensively - round 3"""

with open('workflow_processor.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

print("Scanning for all nested indentation issues (round 3)...")

# Scan a very wide range to catch everything
fixes = []

# Start from line 2900 and go to line 3150
for i in range(2900, 3150):
    if i >= len(lines):
        break

    line = lines[i]
    stripped = line.strip()

    # Check if this is a control statement (ends with :)
    if stripped and stripped.endswith(':'):
        if (stripped.startswith('if ') or stripped.startswith('elif ') or
            stripped == 'else:' or stripped.startswith('for ') or
            stripped.startswith('while ') or stripped.startswith('with ') or
            stripped.startswith('try:') or stripped.startswith('def ') or
            stripped.startswith('class ')):

            # This is a control block - next non-empty line should be indented more
            current_indent = len(line) - len(line.lstrip())

            # Look at the next non-empty line
            for j in range(i + 1, min(i + 10, len(lines))):
                next_line = lines[j]
                next_stripped = next_line.strip()

                if next_stripped and not next_stripped.startswith('#'):
                    next_indent = len(next_line) - len(next_line.lstrip())

                    # The next line should be indented AT LEAST 4 more spaces
                    expected_indent = current_indent + 4

                    if next_indent < expected_indent:
                        # Need to add indentation
                        spaces_to_add = expected_indent - next_indent
                        lines[j] = ' ' * spaces_to_add + next_line
                        fixes.append(j + 1)
                        print(f"[OK] Fixed line {j + 1}")

                    break  # Only check the first non-empty line after the control block

if fixes:
    print(f"\nFixed {len(fixes)} lines total")

    with open('workflow_processor.py', 'w', encoding='utf-8') as f:
        f.writelines(lines)
else:
    print("No nested indentation issues found")

print()
print("Nested indentation fix complete (round 3)!")
