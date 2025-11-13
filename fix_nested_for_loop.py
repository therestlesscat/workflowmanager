"""Fix indentation for nested for loop at line 2938"""

with open('workflow_processor.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

print("Fixing nested for loop indentation...")

# Find the for loop at line 2938
for_line_idx = 2937  # 0-indexed

if 'for key, value in output_format.items():' in lines[for_line_idx]:
    print(f"[INFO] Found nested for loop at line {for_line_idx + 1}")

    # Find the end of this for loop
    # It should end when we get back to 16 spaces or less
    for_end = None
    for i in range(for_line_idx + 1, min(for_line_idx + 20, len(lines))):
        line = lines[i]
        if line.strip() and not line.strip().startswith('#'):
            # Count leading spaces
            spaces = len(line) - len(line.lstrip())
            # If it's 16 spaces or less and not more indented
            if spaces <= 16 and spaces > 0:
                # Check if this makes sense as the end
                if not line.strip().startswith('elif') and not line.strip().startswith('else') and 'properties[key]' not in line:
                    for_end = i
                    break

    if for_end:
        print(f"[INFO] Nested for loop ends around line {for_end + 1}")
    else:
        for_end = for_line_idx + 7  # Default to a few lines

    # Indent lines inside this for loop from 16 to 20 spaces
    fixes = []
    for i in range(for_line_idx + 1, for_end):
        line = lines[i]
        if line.strip():
            spaces = len(line) - len(line.lstrip())
            if spaces == 16:
                # Add 4 more spaces
                lines[i] = '    ' + line
                fixes.append(i + 1)
            elif spaces == 20:
                # Already correct (might be elif/else inside the if)
                pass

    print(f"[OK] Fixed {len(fixes)} lines: {fixes}")

with open('workflow_processor.py', 'w', encoding='utf-8') as f:
    f.writelines(lines)

print()
print("Nested for loop indentation fixed!")
