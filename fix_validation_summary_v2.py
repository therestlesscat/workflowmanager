"""Fix validation summary - comprehensive fix"""

with open('workflow_processor.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

print("Fixing validation summary...")

# First, fix the for loop indentation (lines 2991-2999)
# Line 2993 onwards should be indented at 12 spaces (inside for loop)
fixes = []

for i in range(2992, 3000):
    if i < len(lines):
        line = lines[i]
        # Skip empty lines
        if not line.strip():
            continue
        # If it starts with 8 spaces (not 12), add 4 more
        if line.startswith('        ') and not line.startswith('            '):
            if 'shortened = shortened_prompts' in line or 'self.logger.info' in line:
                lines[i] = '    ' + line
                fixes.append(i + 1)
                print(f"[OK] Fixed indentation on line {i + 1}")

# Fix line 3003 indentation (inside validation_history_entry dict)
if len(lines) > 3002:
    line = lines[3002]
    if "'timestamp'" in line:
        if line.startswith('        ') and not line.startswith('            '):
            lines[3002] = '    ' + line
            fixes.append(3003)
            print(f"[OK] Fixed indentation on line 3003")

print(f"\nFixed {len(fixes)} lines")

# Now wrap the comparison summary in a conditional
# Find the start of the comparison summary section
summary_start = None
for i in range(2985, 2995):
    if i < len(lines) and '# Display comparison summary' in lines[i]:
        summary_start = i
        break

if summary_start:
    print(f"[INFO] Found summary section at line {summary_start + 1}")

    # Insert the conditional check before the logger.info calls
    # Find the first self.logger.info line after the comment
    for i in range(summary_start, summary_start + 10):
        if i < len(lines) and 'self.logger.info(f"{\'=\'*80}")' in lines[i]:
            # Insert the if check before this line
            indent = '        '  # 8 spaces (same level as current code)
            if_line = f'{indent}# Only show comparison if we actually shortened prompts\\n{indent}if \'original_motion_2_0\' in self.user_inputs:\\n'
            lines[i] = if_line + '    ' + lines[i]  # Add 4 spaces to existing line
            print(f"[OK] Added conditional check at line {i + 1}")

            # Now we need to indent all lines until the validation_history_entry
            # They should all be indented 4 more spaces
            for j in range(i + 1, min(i + 20, len(lines))):
                line = lines[j]
                # Stop when we hit the validation_history_entry or a line that's already at function level
                if '# Store validation in history' in line:
                    break
                # Skip empty lines
                if not line.strip():
                    continue
                # Add 4 spaces of indentation
                if line.startswith('        '):
                    lines[j] = '    ' + line
                    fixes.append(j + 1)

            print(f"[OK] Indented comparison summary block")
            break

# Fix the validation_history_entry to use .get() with fallback
for i in range(3000, 3010):
    if i < len(lines):
        if "'original_prompts': self.user_inputs['original_motion_2_0'].copy()" in lines[i]:
            # Replace with .get() version
            lines[i] = lines[i].replace(
                "self.user_inputs['original_motion_2_0'].copy()",
                "self.user_inputs.get('original_motion_2_0', motion_2_0_prompts).copy()"
            )
            print(f"[OK] Fixed validation_history_entry original_prompts at line {i + 1}")
            fixes.append(i + 1)

        if "'length_savings':" in lines[i] and "self.user_inputs['original_motion_2_0']" in lines[i]:
            # Replace with .get() version
            lines[i] = lines[i].replace(
                "self.user_inputs['original_motion_2_0']",
                "self.user_inputs.get('original_motion_2_0', motion_2_0_prompts)"
            )
            print(f"[OK] Fixed validation_history_entry length_savings at line {i + 1}")
            fixes.append(i + 1)

with open('workflow_processor.py', 'w', encoding='utf-8') as f:
    f.writelines(lines)

print()
print(f"Validation summary fix complete! Total fixes: {len(set(fixes))}")
