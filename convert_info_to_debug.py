"""
Convert logger.info calls with debug content to logger.debug
Remove [DEBUG] prefixes as debug logs automatically add them
"""
import re
import os

files_to_process = [
    # modular_dev
    ('D:/openai/modular_dev/modules/api/openai_call.py', [
        # Lines 557-562: Token usage info
        (
            r'context\.logger\.info\(\s*f"Token usage - Prompt:',
            'context.logger.debug(f"Token usage - Prompt:'
        ),
        # Lines 563-567: Total usage this session
        (
            r'context\.logger\.info\(\s*f"Total usage this session - Prompt:',
            'context.logger.debug(f"Total usage this session - Prompt:'
        ),
    ]),
    ('D:/openai/modular_dev/engine/status_display.py', [
        # Remove [DEBUG] prefix from _safe_print calls
        (
            r'_safe_print\(f"\[DEBUG\] ',
            '_safe_print(f"'
        ),
    ]),
    ('D:/openai/status_dev/status_client.py', [
        # Already using debug_log, just remove [DEBUG] prefix if exists
        # These are already debug logs, no conversion needed
    ]),
    ('D:/openai/status_dev/status_server_textual.py', [
        # Remove [DEBUG] prefix from debug_log.write calls
        (
            r'self\.debug_log\.write\(f"\[DEBUG\] ',
            'self.debug_log.write(f"'
        ),
    ]),
]

# Also check modular (not just modular_dev)
files_to_process.extend([
    ('D:/openai/modular/modules/api/openai_call.py', [
        (
            r'context\.logger\.info\(\s*f"Token usage - Prompt:',
            'context.logger.debug(f"Token usage - Prompt:'
        ),
        (
            r'context\.logger\.info\(\s*f"Total usage this session - Prompt:',
            'context.logger.debug(f"Total usage this session - Prompt:'
        ),
    ]),
    ('D:/openai/modular/engine/status_display.py', [
        (
            r'_safe_print\(f"\[DEBUG\] ',
            '_safe_print(f"'
        ),
    ]),
    ('D:/openai/status/status_client.py', [
        # Already debug logs, no conversion needed
    ]),
    ('D:/openai/status/status_server_textual.py', [
        (
            r'self\.debug_log\.write\(f"\[DEBUG\] ',
            'self.debug_log.write(f"'
        ),
    ]),
])

modified_files = []

for filepath, replacements in files_to_process:
    if not os.path.exists(filepath):
        print(f"SKIP - File not found: {filepath}")
        continue

    if not replacements:
        print(f"SKIP - No replacements defined: {filepath}")
        continue

    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()

    original_content = content
    changes_made = []

    for pattern, replacement in replacements:
        matches = re.findall(pattern, content, re.MULTILINE)
        if matches:
            content = re.sub(pattern, replacement, content, flags=re.MULTILINE)
            changes_made.append(f"  - Replaced {len(matches)} occurrence(s) of: {pattern[:50]}...")

    if content != original_content:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        modified_files.append(filepath)
        print(f"OK - Modified: {filepath}")
        for change in changes_made:
            print(change)
    else:
        print(f"SKIP - No changes needed: {filepath}")

print(f"\n{'='*80}")
print(f"Summary: Modified {len(modified_files)} files")
for f in modified_files:
    print(f"  - {f}")
