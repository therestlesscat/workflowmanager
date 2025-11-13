"""Fix indentation error at line 1081"""

with open('workflow_processor.py', 'r', encoding='utf-8') as f:
    content = f.read()

print("Fixing indentation error at line 1081...")

# Fix the indentation error - line 1081 has extra indentation
old_code = '''        # Display selected prompts
        self.logger.info(f"\\n{'='*80}")
        self.logger.info("SELECTED PROMPTS TO REFINE:")
            self.logger.info(f"{'='*80}")'''

new_code = '''        # Display selected prompts
        self.logger.info(f"\\n{'='*80}")
        self.logger.info("SELECTED PROMPTS TO REFINE:")
        self.logger.info(f"{'='*80}")'''

if old_code in content:
    content = content.replace(old_code, new_code)
    print("[OK] Fixed indentation at line 1081")
else:
    print("[FAILED] Could not find the exact pattern")
    # Try alternate approach - just fix any line with the specific pattern
    lines = content.split('\n')
    for i, line in enumerate(lines):
        # Look for the problematic line with extra indentation
        if '            self.logger.info(f"{\'=\'*80}")' in line:
            # Remove 4 spaces to fix indentation
            lines[i] = line.replace('            self.logger.info', '        self.logger.info', 1)
            print(f"[OK] Fixed indentation at line {i+1}")
            break
    content = '\n'.join(lines)

with open('workflow_processor.py', 'w', encoding='utf-8') as f:
    f.write(content)

print()
print("Indentation error fixed!")
