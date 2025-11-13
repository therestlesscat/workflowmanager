"""Fix dict indentation for validation_history_entry"""

with open('workflow_processor.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

print("Fixing dict indentation...")

# Lines 3007-3009 should be at 12 spaces (inside the dict literal)
fixes = []

for i in range(3006, 3010):
    if i < len(lines):
        line = lines[i]
        # Skip empty lines
        if not line.strip():
            continue
        # If it starts with 8 spaces (not 12), add 4 more
        if line.startswith('        ') and not line.startswith('            '):
            lines[i] = '    ' + line
            fixes.append(i + 1)
            print(f"[OK] Fixed indentation on line {i + 1}")

with open('workflow_processor.py', 'w', encoding='utf-8') as f:
    f.writelines(lines)

print()
print(f"Fixed {len(fixes)} lines")
