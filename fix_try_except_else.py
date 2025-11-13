"""Fix the try/except/else block at lines 3010-3018"""

with open('workflow_processor.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

print("Fixing try/except/else block...")

# Line 3015 (index 3014) - except should be at 12 spaces (same as try at line 3011)
if len(lines) > 3014:
    line = lines[3014]
    if line.strip() == 'except:':
        if line.startswith('        ') and not line.startswith('            '):
            lines[3014] = '    ' + line
            print(f"[OK] Fixed line 3015 (except)")
        else:
            print(f"[INFO] Line 3015 already has correct indentation or wrong content")
    else:
        print(f"[WARNING] Line 3015 content mismatch: {line.strip()}")

with open('workflow_processor.py', 'w', encoding='utf-8') as f:
    f.writelines(lines)

print()
print("Try/except/else block fixed!")
