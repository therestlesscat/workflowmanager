"""
Script to split workflow_processor.py into smaller files.
Preserves all logic exactly as-is, only reorganizes into separate files.
"""

import re
from pathlib import Path

# Define split plan
splits = [
    {
        'file': 'wp_core.py',
        'desc': 'Core initialization and setup',
        'lines': (1, 220),
        'imports_needed': ['json', 'os', 'logging', 'base64', 'requests']
    },
    {
        'file': 'wp_display.py',
        'desc': 'Display and formatting utilities',
        'lines': (221, 470),
        'imports_needed': []
    },
    {
        'file': 'wp_refine_step2_3.py',
        'desc': 'Refinement for Step 2 and Step 3',
        'lines': (471, 942),
        'imports_needed': ['json', 'datetime']
    },
    {
        'file': 'wp_refine_step3_6a.py',
        'desc': 'Refinement for Step 3 (continued) and Step 6',
        'lines': (943, 1386),
        'imports_needed': ['json', 'datetime']
    },
    {
        'file': 'wp_refine_step4_6b.py',
        'desc': 'Refinement for Step 4 and Step 6 (continued)',
        'lines': (1387, 1583),
        'imports_needed': ['json', 'datetime']
    },
    {
        'file': 'wp_step_proc1.py',
        'desc': 'Step processors - incomplete selection, user input',
        'lines': (1584, 1991),
        'imports_needed': ['json', 'os']
    },
    {
        'file': 'wp_step_proc2.py',
        'desc': 'Step processors - file input/export',
        'lines': (1992, 2308),
        'imports_needed': ['json', 'os', 're']
    },
    {
        'file': 'wp_validation.py',
        'desc': 'Validation step processing',
        'lines': (2309, 2656),
        'imports_needed': ['json', 'os']
    },
    {
        'file': 'wp_prompt_exec1.py',
        'desc': 'Prompt execution - part 1',
        'lines': (2657, 3100),
        'imports_needed': ['json', 'os', 'base64', 'requests']
    },
    {
        'file': 'wp_prompt_exec2.py',
        'desc': 'Prompt execution - part 2',
        'lines': (3101, 3468),
        'imports_needed': ['json']
    },
    {
        'file': 'wp_refinement_utils.py',
        'desc': 'Refinement utilities and prompt construction',
        'lines': (3469, 3877),
        'imports_needed': ['json']
    },
    {
        'file': 'wp_selection.py',
        'desc': 'Selection and display helpers',
        'lines': (3878, 4051),
        'imports_needed': []
    },
    {
        'file': 'wp_state.py',
        'desc': 'State and output management',
        'lines': (4052, 4482),
        'imports_needed': ['json', 'os', 'shutil', 'datetime']
    },
    {
        'file': 'wp_executor1.py',
        'desc': 'Workflow executor - part 1',
        'lines': (4483, 4900),
        'imports_needed': ['json', 'os']
    },
    {
        'file': 'wp_executor2.py',
        'desc': 'Workflow executor - part 2',
        'lines': (4901, 5200),
        'imports_needed': ['json', 'os']
    },
    {
        'file': 'wp_executor3.py',
        'desc': 'Workflow executor - part 3',
        'lines': (5201, 5463),
        'imports_needed': ['json', 'os']
    },
    {
        'file': 'wp_prompt_build1.py',
        'desc': 'Prompt builders - part 1',
        'lines': (5464, 5821),
        'imports_needed': ['json', 're']
    },
    {
        'file': 'wp_prompt_build2.py',
        'desc': 'Prompt builders - part 2 and schema',
        'lines': (5822, 6158),
        'imports_needed': ['json', 're']
    }
]

def main():
    source_file = Path('workflow_processor.py')

    with open(source_file, 'r', encoding='utf-8') as f:
        all_lines = f.readlines()

    print(f"Total lines in source: {len(all_lines)}")
    print(f"Will create {len(splits)} files\n")

    # Create each split file
    for split in splits:
        start_line = split['lines'][0] - 1  # Convert to 0-indexed
        end_line = split['lines'][1]

        lines_to_write = all_lines[start_line:end_line]

        # Create file header
        header = f'''"""
{split['desc']}
Split from workflow_processor.py lines {split['lines'][0]}-{split['lines'][1]}
NO LOGIC CHANGES - exact copy of original code
"""

'''

        # Write file
        output_file = Path(split['file'])
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(header)
            f.writelines(lines_to_write)

        print(f"✓ Created {split['file']} ({len(lines_to_write)} lines)")

    print("\n✓ All files created successfully!")
    print("\nNext steps:")
    print("1. Review each file for method completeness")
    print("2. Add necessary imports to each file")
    print("3. Create new workflow_processor.py that imports from all split files")

if __name__ == '__main__':
    main()
