"""Fix indentation in the shortening block (lines 2897-2980)"""

with open('workflow_processor.py', 'r', encoding='utf-8') as f:
    content = f.read()

print("Fixing shortening block indentation...")

# The problem is that line 2906 and line 2912 have incorrect indentation
# Line 2906 should be at 12 spaces (inside else block), currently at 8
# Line 2912 should be at 16 spaces (inside for loop), currently at 12

# Fix line 2906
old_line_2906 = '''            self.logger.info("✂️  SHORTENING PROMPTS USING GPT-4O-MINI")
        self.logger.info(f"{'='*80}\\n")

            shortened_prompts = {}'''

new_line_2906 = '''            self.logger.info("✂️  SHORTENING PROMPTS USING GPT-4O-MINI")
            self.logger.info(f"{'='*80}\\n")

            shortened_prompts = {}'''

if old_line_2906 in content:
    content = content.replace(old_line_2906, new_line_2906)
    print("[OK] Fixed line 2906 indentation")
else:
    print("[FAILED] Could not find line 2906 pattern")

# Fix line 2912 - it's inside the for loop so needs more indentation
old_line_2912 = '''            for prompt_key, prompt_data in prompts_to_shorten.items():
            self.logger.info(f"Shortening {prompt_key}...")

            # Build the prompt for AI'''

new_line_2912 = '''            for prompt_key, prompt_data in prompts_to_shorten.items():
                self.logger.info(f"Shortening {prompt_key}...")

                # Build the prompt for AI'''

if old_line_2912 in content:
    content = content.replace(old_line_2912, new_line_2912)
    print("[OK] Fixed line 2912 indentation")
else:
    print("[FAILED] Could not find line 2912 pattern")

# Now we need to fix all lines after 2912 that are inside the for loop
# They should all be at 16 spaces minimum (unless they're nested deeper)
# This is complex, so let's do it line by line for the key sections

# Actually, let me use a more systematic approach - read the lines and fix them
lines = content.split('\n')

# Find the line with "for prompt_key, prompt_data in prompts_to_shorten.items():"
for_loop_line = None
for i, line in enumerate(lines):
    if 'for prompt_key, prompt_data in prompts_to_shorten.items():' in line:
        for_loop_line = i
        break

if for_loop_line is not None:
    print(f"[INFO] Found for loop at line {for_loop_line + 1}")

    # Find the end of this for loop (next line with 12 or fewer spaces that's not empty/comment)
    for_loop_end = None
    for i in range(for_loop_line + 1, min(for_loop_line + 200, len(lines))):
        line = lines[i]
        # Skip empty lines and comments
        if not line.strip() or line.strip().startswith('#'):
            continue
        # Check if indentation is back to 12 spaces or less
        if line and not line.startswith('                '):  # Less than 16 spaces
            if line.startswith('            '):  # 12 spaces - back to else block level
                for_loop_end = i
                break
            elif line.startswith('        '):  # 8 spaces - back to function level
                for_loop_end = i
                break

    if for_loop_end:
        print(f"[INFO] For loop ends at line {for_loop_end}")

        # Now indent all lines inside the for loop that start with exactly 12 spaces
        # They should start with 16 spaces
        fixes = 0
        for i in range(for_loop_line + 1, for_loop_end):
            line = lines[i]
            # If line starts with exactly 12 spaces (not more, not less)
            if line.startswith('            ') and not line.startswith('                '):
                # Check it's not just whitespace
                if line.strip():
                    lines[i] = '    ' + line  # Add 4 more spaces
                    fixes += 1

        if fixes > 0:
            print(f"[OK] Fixed {fixes} lines inside for loop")
            content = '\n'.join(lines)

with open('workflow_processor.py', 'w', encoding='utf-8') as f:
    f.write(content)

print()
print("Shortening block indentation fixed!")
