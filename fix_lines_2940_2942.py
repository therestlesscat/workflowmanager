"""Fix indentation on lines 2940 and 2942"""

with open('workflow_processor.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

print("Fixing lines 2940 and 2942...")

# Line 2940 (index 2939) should have 24 spaces (inside if block)
if len(lines) > 2939:
    line = lines[2939]
    if 'properties[key] = {"type": value}' in line:
        if line.startswith('                    ') and not line.startswith('                        '):
            lines[2939] = '    ' + line
            print(f"[OK] Fixed line 2940")
    else:
        print(f"[WARNING] Line 2940 content mismatch: {line.strip()}")

# Line 2942 (index 2941) should have 24 spaces (inside elif block)
if len(lines) > 2941:
    line = lines[2941]
    if 'properties[key] = value' in line:
        if line.startswith('                    ') and not line.startswith('                        '):
            lines[2941] = '    ' + line
            print(f"[OK] Fixed line 2942")
    else:
        print(f"[WARNING] Line 2942 content mismatch: {line.strip()}")

with open('workflow_processor.py', 'w', encoding='utf-8') as f:
    f.writelines(lines)

print()
print("Lines 2940 and 2942 fixed!")
