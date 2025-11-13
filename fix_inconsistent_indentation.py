"""Fix inconsistent indentation within blocks"""

with open('workflow_processor.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

print("Fixing inconsistent indentation...")

# Specific fix for lines 3029-3030
# They should be at 12 spaces (inside if block at line 3026)
# but they're currently at 8 spaces

fixes = []

# Check line 3029
if len(lines) > 3028:
    line = lines[3028]
    if 'SELECT PROMPTS TO REFINE' in line:
        if line.startswith('        ') and not line.startswith('            '):
            lines[3028] = '    ' + line
            fixes.append(3029)
            print(f"[OK] Fixed line 3029")

# Check line 3030
if len(lines) > 3029:
    line = lines[3029]
    if '=' * 80 in line and line.startswith('        ') and not line.startswith('            '):
        lines[3029] = '    ' + line
        fixes.append(3030)
        print(f"[OK] Fixed line 3030")

if fixes:
    with open('workflow_processor.py', 'w', encoding='utf-8') as f:
        f.writelines(lines)
    print(f"\nFixed {len(fixes)} lines")
else:
    print("No fixes needed")

print()
print("Inconsistent indentation fix complete!")
