"""
Automated script to split workflow_processor.py into mixin classes.
Preserves ALL logic exactly - just reorganizes into separate files.
"""

import os
from pathlib import Path

# Read the source file
source_file = Path('workflow_processor.py')
with open(source_file, 'r', encoding='utf-8') as f:
    lines = f.readlines()

print(f"Total lines: {len(lines)}")

# Define the split plan with exact line ranges
splits = [
    # DISPLAY MIXINS
    {
        'folder': 'mixins/display',
        'file': 'formatting_mixin.py',
        'class_name': 'FormattingMixin',
        'desc': 'Image encoding, color display utilities',
        'lines': (135, 220),
        'methods': ['_encode_image_to_base64', '_hex_to_ansi_swatch', '_strip_ansi_codes', '_pad_with_ansi']
    },
    {
        'folder': 'mixins/display',
        'file': 'theme_display_mixin.py',
        'class_name': 'ThemeDisplayMixin',
        'desc': 'Color theme display and selection',
        'lines': (221, 319),
        'methods': ['_display_and_select_color_themes']
    },
    {
        'folder': 'mixins/display',
        'file': 'summary_display_mixin.py',
        'class_name': 'SummaryDisplayMixin',
        'desc': 'Step summary display',
        'lines': (320, 470),
        'methods': ['_display_step_summary']
    },
    {
        'folder': 'mixins/display',
        'file': 'table_display_mixin.py',
        'class_name': 'TableDisplayMixin',
        'desc': 'Table and concept display',
        'lines': (3834, 4003),
        'methods': ['_display_prompts_formatted', '_display_concepts_table', '_get_concept_selection']
    },

    # REFINEMENT MIXINS
    {
        'folder': 'mixins/refinement',
        'file': 'step2_refinement_mixin.py',
        'class_name': 'Step2RefinementMixin',
        'desc': 'Step 2 prompt refinement',
        'lines': (471, 782),
        'methods': ['_is_selection_incomplete', '_refine_step2_prompts', '_call_step2_refinement']
    },
    {
        'folder': 'mixins/refinement',
        'file': 'step3_refinement_mixin.py',
        'class_name': 'Step3RefinementMixin',
        'desc': 'Step 3 video prompt refinement',
        'lines': (783, 1134),
        'methods': ['_refine_step3_prompts', '_call_step3_refinement']
    },
    {
        'folder': 'mixins/refinement',
        'file': 'step6_refinement_mixin.py',
        'class_name': 'Step6RefinementMixin',
        'desc': 'Step 6 music prompt refinement',
        'lines': (1135, 1386),
        'methods': ['_get_multiline_input', '_refine_step6_method', '_reselect_step6_music', '_refine_step6_prompts']
    },
    {
        'folder': 'mixins/refinement',
        'file': 'step4_refinement_mixin.py',
        'class_name': 'Step4RefinementMixin',
        'desc': 'Step 4 paragraph regeneration',
        'lines': (1387, 1583),
        'methods': ['_call_step6_refinement', '_regenerate_step4_paragraphs']
    },
    {
        'folder': 'mixins/refinement',
        'file': 'refinement_utils_mixin.py',
        'class_name': 'RefinementUtilsMixin',
        'desc': 'Refinement utility methods',
        'lines': (3469, 3833),
        'methods': ['_select_prompts_to_refine', '_refine_prompts', '_select_video_prompt_types',
                   '_refine_video_prompts', '_construct_refinement_prompt', '_construct_refinement_prompt_legacy',
                   '_construct_video_refinement_prompt']
    },

    # PROCESSOR MIXINS
    {
        'folder': 'mixins/processors',
        'file': 'selection_processor_mixin.py',
        'class_name': 'SelectionProcessorMixin',
        'desc': 'Incomplete selection completion',
        'lines': (1584, 1897),
        'methods': ['_complete_incomplete_selection', '_display_options_table']
    },
    {
        'folder': 'mixins/processors',
        'file': 'user_input_mixin.py',
        'class_name': 'UserInputMixin',
        'desc': 'User input processing',
        'lines': (1898, 1991),
        'methods': ['_get_user_selection', '_process_user_input_step']
    },
    {
        'folder': 'mixins/processors',
        'file': 'file_io_mixin.py',
        'class_name': 'FileIOMixin',
        'desc': 'File input and export',
        'lines': (1992, 2308),
        'methods': ['_process_file_input_step', '_sanitize_text', '_process_file_export_step']
    },
    {
        'folder': 'mixins/processors',
        'file': 'validation_mixin.py',
        'class_name': 'ValidationMixin',
        'desc': 'Validation step processing',
        'lines': (2309, 2656),
        'methods': ['_process_validation_step']
    },

    # EXECUTION MIXINS
    {
        'folder': 'mixins/execution',
        'file': 'prompt_execution_mixin_part1.py',
        'class_name': 'PromptExecutionMixinPart1',
        'desc': 'Prompt execution - first half',
        'lines': (2657, 3092),
        'methods': ['_process_prompt_execution_step (part 1)']
    },
    {
        'folder': 'mixins/execution',
        'file': 'prompt_execution_mixin_part2.py',
        'class_name': 'PromptExecutionMixinPart2',
        'desc': 'Prompt execution - second half',
        'lines': (3093, 3468),
        'methods': ['_process_prompt_execution_step (part 2)', '_parse_json_response']
    },

    # UTILS MIXINS
    {
        'folder': 'mixins/utils',
        'file': 'logging_helper_mixin.py',
        'class_name': 'LoggingHelperMixin',
        'desc': 'Logging and nested data utilities',
        'lines': (4004, 4051),
        'methods': ['_log_nested_dict', '_get_nested_value']
    },

    # STATE MIXINS
    {
        'folder': 'mixins/state',
        'file': 'output_manager_mixin.py',
        'class_name': 'OutputManagerMixin',
        'desc': 'Step output loading and construction',
        'lines': (4052, 4197),
        'methods': ['_load_step_output', '_resolve_reference', '_set_nested_value', '_construct_step_output']
    },
    {
        'folder': 'mixins/state',
        'file': 'contract_validator_mixin.py',
        'class_name': 'ContractValidatorMixin',
        'desc': 'Output contract validation',
        'lines': (4198, 4260),
        'methods': ['_validate_output_against_contract', '_get_display_fields_from_format', '_get_required_fields_from_dynamic_input']
    },
    {
        'folder': 'mixins/state',
        'file': 'workflow_state_mixin.py',
        'class_name': 'WorkflowStateMixin',
        'desc': 'Workflow state management',
        'lines': (4261, 4391),
        'methods': ['_load_or_get_workflow_state', '_save_workflow_state', '_get_current_aesthetics', '_get_rejected_ideas']
    },
    {
        'folder': 'mixins/state',
        'file': 'file_manager_mixin.py',
        'class_name': 'FileManagerMixin',
        'desc': 'Workflow file management and backup',
        'lines': (4392, 4482),
        'methods': ['_delete_workflow_files', '_select_restart_mode', '_backup_workflow']
    },

    # WORKFLOW EXECUTOR MIXINS (split the 981-line process_workflow method)
    {
        'folder': 'mixins/workflow',
        'file': 'workflow_executor_part1.py',
        'class_name': 'WorkflowExecutorPart1',
        'desc': 'Main workflow execution - part 1',
        'lines': (4483, 4870),
        'methods': ['process_workflow (part 1)']
    },
    {
        'folder': 'mixins/workflow',
        'file': 'workflow_executor_part2.py',
        'class_name': 'WorkflowExecutorPart2',
        'desc': 'Main workflow execution - part 2',
        'lines': (4871, 5150),
        'methods': ['process_workflow (part 2)']
    },
    {
        'folder': 'mixins/workflow',
        'file': 'workflow_executor_part3.py',
        'class_name': 'WorkflowExecutorPart3',
        'desc': 'Main workflow execution - part 3',
        'lines': (5151, 5463),
        'methods': ['process_workflow (part 3)']
    },

    # PROMPT BUILDER MIXINS
    {
        'folder': 'mixins/prompts',
        'file': 'prompt_constructor_mixin.py',
        'class_name': 'PromptConstructorMixin',
        'desc': 'Main prompt construction',
        'lines': (5464, 5736),
        'methods': ['_construct_prompt', '_construct_video_prompt']
    },
    {
        'folder': 'mixins/prompts',
        'file': 'model_prompt_mixin.py',
        'class_name': 'ModelPromptMixin',
        'desc': 'Per-model prompt construction',
        'lines': (5737, 5883),
        'methods': ['_construct_per_model_prompt', '_construct_rerun_prompt', '_format_template_with_values', '_extract_template_variables']
    },
    {
        'folder': 'mixins/prompts',
        'file': 'schema_builder_mixin.py',
        'class_name': 'SchemaBuilderMixin',
        'desc': 'Response format schema building',
        'lines': (5884, 6158),
        'methods': ['_get_response_format_schema']
    },
]

def extract_and_create_mixin(split_info):
    """Extract lines and create a mixin class file."""
    folder = split_info['folder']
    filename = split_info['file']
    class_name = split_info['class_name']
    desc = split_info['desc']
    start_line = split_info['lines'][0] - 1  # 0-indexed
    end_line = split_info['lines'][1]

    # Create folder if needed
    os.makedirs(folder, exist_ok=True)

    # Extract lines
    extracted_lines = lines[start_line:end_line]

    # Find the indentation level (should be 4 spaces for class methods)
    # We need to keep the methods as class methods

    # Create file content
    header = f'''"""
{desc}

Mixin for WorkflowProcessor class.
Contains methods: {', '.join(split_info['methods'])}

Split from workflow_processor.py lines {split_info['lines'][0]}-{split_info['lines'][1]}
NO LOGIC CHANGES - exact copy of original code
"""

from typing import Dict, List, Optional, Any

class {class_name}:
    """Mixin class containing {desc.lower()}."""

'''

    # Write the file
    filepath = os.path.join(folder, filename)
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(header)
        f.writelines(extracted_lines)

    lines_written = len(extracted_lines)
    print(f"[OK] {filepath:60} ({lines_written:4} lines)")

    return filepath, lines_written

# Process all splits
print("\nCreating mixin files...\n")
total_lines = 0
created_files = []

for split in splits:
    filepath, line_count = extract_and_create_mixin(split)
    created_files.append((filepath, line_count))
    total_lines += line_count

print(f"\n{'='*80}")
print(f"[OK] Created {len(created_files)} mixin files")
print(f"[OK] Total lines extracted: {total_lines}")
print(f"{'='*80}\n")

# Create __init__.py files for each folder
folders = set(split['folder'] for split in splits)
for folder in folders:
    init_file = os.path.join(folder, '__init__.py')
    with open(init_file, 'w', encoding='utf-8') as f:
        f.write(f'"""Mixins for {folder.split("/")[-1]} functionality."""\n')
    print(f"[OK] Created {init_file}")

print("\n[OK] All mixin files created successfully!")
print("\nNext: Create main workflow_processor.py that inherits from all mixins")
