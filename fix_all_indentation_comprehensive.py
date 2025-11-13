"""Fix all indentation errors comprehensively"""

with open('workflow_processor.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

print("Scanning for indentation errors...")

fixes = []

# Look for lines that have exactly 12 spaces followed by self.logger.info
# when they should have 8 spaces (based on context)
# We need to be careful and only fix the ones that are incorrectly indented

# Check specific problematic lines identified
problematic_lines = [806, 1081, 1366, 1739]

for line_num in problematic_lines:
    idx = line_num - 1  # 0-indexed
    if idx < len(lines):
        line = lines[idx]
        # Check if it has 12 spaces and self.logger.info
        if line.startswith('            self.logger.info'):
            # Check the previous line to see if it has 8 spaces (same indentation level expected)
            if idx > 0:
                prev_line = lines[idx - 1]
                # If previous line is indented at 8 spaces or is a closing brace/condition at 8 spaces
                if prev_line.startswith('        ') and not prev_line.startswith('            '):
                    # Fix by removing 4 spaces
                    lines[idx] = line[4:]  # Remove first 4 spaces
                    fixes.append(line_num)
                    print(f"[OK] Fixed indentation at line {line_num}")
                elif '=' * 80 in line:
                    # This is likely a decorator line that should match the line before/after
                    # Check the next line
                    if idx + 1 < len(lines):
                        next_line = lines[idx + 1]
                        if next_line.startswith('        ') and not next_line.startswith('            '):
                            lines[idx] = line[4:]  # Remove first 4 spaces
                            fixes.append(line_num)
                            print(f"[OK] Fixed indentation at line {line_num}")

# Write back
with open('workflow_processor.py', 'w', encoding='utf-8') as f:
    f.writelines(lines)

print()
if fixes:
    print(f"Fixed {len(fixes)} indentation error(s) at lines: {', '.join(map(str, fixes))}")
else:
    print("No indentation errors found")
