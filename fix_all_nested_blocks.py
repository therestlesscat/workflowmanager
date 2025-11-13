"""Fix all nested if/else blocks in the for loop comprehensively"""

with open('workflow_processor.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

print("Scanning for all nested indentation issues...")

# We need to scan through the for loop (starting around line 2911)
# and fix any if/elif/else blocks where the body isn't properly indented

fixes = []

# Start from line 2911 and go to around line 2980
for i in range(2910, 2985):
    if i >= len(lines):
        break

    line = lines[i]
    stripped = line.strip()

    # Check if this is an if/elif/else statement (ends with :)
    if stripped and (stripped.startswith('if ') or stripped.startswith('elif ') or stripped == 'else:'):
        if stripped.endswith(':'):
            # This is a control block - next non-empty line should be indented more
            current_indent = len(line) - len(line.lstrip())

            # Look at the next non-empty line
            for j in range(i + 1, min(i + 5, len(lines))):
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
    print(f"\nFixed {len(fixes)} lines")

    with open('workflow_processor.py', 'w', encoding='utf-8') as f:
        f.writelines(lines)
else:
    print("No nested indentation issues found")

print()
print("Nested indentation fix complete!")
