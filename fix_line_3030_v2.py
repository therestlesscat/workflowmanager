"""Fix line 3030 indentation v2"""

with open('workflow_processor.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

print("Fixing line 3030...")

# Line 3030 should be at 12 spaces
if len(lines) > 3029:
    line = lines[3029]
    # Just check if it starts with 8 spaces and has self.logger.info
    if 'self.logger.info' in line:
        if line.startswith('        ') and not line.startswith('            '):
            lines[3029] = '    ' + line
            print(f"[OK] Fixed line 3030")
        else:
            print(f"[INFO] Line 3030 already at 12+ spaces or different indent")
    else:
        print(f"[WARNING] Line 3030 doesn't contain self.logger.info: {line.strip()}")

with open('workflow_processor.py', 'w', encoding='utf-8') as f:
    f.writelines(lines)

print()
print("Line 3030 fixed!")
