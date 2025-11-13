"""Fix all indentation errors caused by the fix_original_script.py"""

with open('workflow_processor.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

print("Fixing indentation errors...")

fixes = []

# Fix line 1366 (0-indexed: 1365)
if len(lines) > 1365:
    if '            self.logger.info(f"{\'=\'*80}")' in lines[1365]:
        lines[1365] = lines[1365].replace('            self.logger.info', '        self.logger.info', 1)
        fixes.append(1366)
        print(f"[OK] Fixed indentation at line 1366")

# Check for similar patterns around line 806
if len(lines) > 805:
    if '            self.logger.info(f"{\'=\'*80}")' in lines[805]:
        lines[805] = lines[805].replace('            self.logger.info', '        self.logger.info', 1)
        fixes.append(806)
        print(f"[OK] Fixed indentation at line 806")

# Write back
with open('workflow_processor.py', 'w', encoding='utf-8') as f:
    f.writelines(lines)

print()
if fixes:
    print(f"Fixed {len(fixes)} indentation error(s) at lines: {', '.join(map(str, fixes))}")
else:
    print("No indentation errors found")
