"""Fix specific indentation on lines 2939 and 2941"""

with open('workflow_processor.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

print("Fixing lines 2939 and 2941...")

# Line 2939 (index 2938) should have 20 spaces, not 16
if len(lines) > 2938:
    line = lines[2938]
    if line.strip().startswith('if isinstance(value, str):'):
        if line.startswith('                ') and not line.startswith('                    '):
            lines[2938] = '    ' + line
            print(f"[OK] Fixed line 2939")
    else:
        print(f"[WARNING] Line 2939 content mismatch: {line.strip()}")

# Line 2941 (index 2940) should have 20 spaces, not 16
if len(lines) > 2940:
    line = lines[2940]
    if line.strip().startswith('elif isinstance(value, dict):'):
        if line.startswith('                ') and not line.startswith('                    '):
            lines[2940] = '    ' + line
            print(f"[OK] Fixed line 2941")
    else:
        print(f"[WARNING] Line 2941 content mismatch: {line.strip()}")

with open('workflow_processor.py', 'w', encoding='utf-8') as f:
    f.writelines(lines)

print()
print("Lines 2939 and 2941 fixed!")
