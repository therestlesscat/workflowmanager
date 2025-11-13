"""Comprehensive fix for validation section indentation"""

with open('workflow_processor.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

print("Fixing validation section indentation...")

# The structure should be:
# Line 2897: else: (8 spaces)
# Lines 2899-2979: inside else (12 spaces base)
# Lines 2911-2978: inside for loop (16 spaces base)
# Lines 2980+: outside else (8 spaces)

fixes = []

# First, find the else block (around line 2897)
else_line = None
for i in range(2890, 2900):
    if i < len(lines) and lines[i].strip() == 'else:':
        else_line = i
        break

if else_line:
    print(f"[INFO] Found else block at line {else_line + 1}")

    # Find the for loop inside the else block
    for_line = None
    for i in range(else_line, min(else_line + 30, len(lines))):
        if 'for prompt_key, prompt_data in prompts_to_shorten.items():' in lines[i]:
            for_line = i
            break

    if for_line:
        print(f"[INFO] Found for loop at line {for_line + 1}")

        # Find where the for loop ends - look for a line that goes back to 12 spaces or less
        # and contains actual code (not comment or empty)
        for_end = None
        for i in range(for_line + 1, min(for_line + 100, len(lines))):
            line = lines[i]
            stripped = line.strip()

            # Skip empty and comment lines
            if not stripped or stripped.startswith('#'):
                continue

            # Check indentation
            if line.startswith('        ') and not line.startswith('            '):
                # 8 spaces - outside else block
                for_end = i
                break
            elif line.startswith('            ') and not line.startswith('                '):
                # 12 spaces - inside else but outside for
                # This could be the end of the for loop
                # Check if it makes sense as outside the loop
                if any(keyword in line for keyword in ['# Store shortened', 'self.user_inputs[\'shortened']):
                    for_end = i
                    break

        if for_end:
            print(f"[INFO] For loop ends around line {for_end + 1}")

            # Now fix indentation:
            # 1. Lines between for_line and for_end should be at least 16 spaces (inside for loop)
            for i in range(for_line + 1, for_end):
                line = lines[i]

                # Skip empty lines
                if not line.strip():
                    continue

                # If it starts with exactly 12 spaces (not more), add 4 more
                if line.startswith('            ') and not line.startswith('                '):
                    lines[i] = '    ' + line
                    fixes.append(i + 1)

        # Find where the else block ends - look for line starting with 8 spaces (not 12+)
        else_end = None
        for i in range(else_line + 1, min(else_line + 200, len(lines))):
            line = lines[i]
            stripped = line.strip()

            # Skip empty and comment lines
            if not stripped or stripped.startswith('#'):
                continue

            # Check if this is back to 8 spaces (outside else)
            if line.startswith('        ') and not line.startswith('            '):
                else_end = i
                break

        if else_end:
            print(f"[INFO] Else block ends around line {else_end + 1}")

    # 2. Fix lines that should be outside the else block but have wrong indentation
    # Lines after the else block should be at 8 spaces
    # Look for lines that start with 12 spaces when they should be 8
    if else_end:
        for i in range(else_end, min(else_end + 50, len(lines))):
            line = lines[i]

            # Skip empty lines
            if not line.strip():
                continue

            # If it starts with exactly 12 spaces, reduce to 8
            if line.startswith('            ') and not line.startswith('                '):
                lines[i] = line[4:]  # Remove 4 spaces
                fixes.append(i + 1)

print(f"[OK] Fixed {len(fixes)} lines")
if fixes:
    print(f"Lines fixed: {fixes[:10]}{'...' if len(fixes) > 10 else ''}")

with open('workflow_processor.py', 'w', encoding='utf-8') as f:
    f.writelines(lines)

print()
print("Validation section indentation fixed!")
