"""
Improved script to split workflow_processor.py into mixin classes.
Properly handles method boundaries.
"""

import os
import re
from pathlib import Path

# Read the source file
source_file = Path('workflow_processor_ORIGINAL.py')
with open(source_file, 'r', encoding='utf-8') as f:
    lines = f.readlines()

print(f"Total lines: {len(lines)}")

# Find all method definitions
methods = []
for i, line in enumerate(lines):
    if re.match(r'^    def \w+', line):
        method_name = line.strip().split('(')[0].replace('def ', '')
        methods.append({'name': method_name, 'start': i})

# Set end lines for each method
for i in range(len(methods) - 1):
    methods[i]['end'] = methods[i+1]['start'] - 1

# Last method goes to end of file
methods[-1]['end'] = len(lines) - 1

# Print methods with their line numbers
print(f"\nFound {len(methods)} methods:\n")
for m in methods[:10]:
    print(f"  {m['name']:40} lines {m['start']+1:5}-{m['end']+1:5} ({m['end']-m['start']+1:4} lines)")

# Define groupings based on method names
groupings = [
    {
        'folder': 'mixins/core',
        'file': 'workflow_processor_base.py',
        'class_name': 'WorkflowProcessorBase',
        'desc': 'Core initialization and setup',
        'methods': ['__init__', '_setup_logging', '_load_ai_provider', '_create_provider_with_config', '_load_workflow']
    },
    {
        'folder': 'mixins/display',
        'file': 'formatting_mixin.py',
        'class_name': 'FormattingMixin',
        'desc': 'Image encoding, color display utilities',
        'methods': ['_encode_image_to_base64', '_hex_to_ansi_swatch', '_strip_ansi_codes', '_pad_with_ansi']
    },
    {
        'folder': 'mixins/display',
        'file': 'theme_display_mixin.py',
        'class_name': 'ThemeDisplayMixin',
        'desc': 'Color theme display and selection',
        'methods': ['_display_and_select_color_themes']
    },
    {
        'folder': 'mixins/display',
        'file': 'summary_display_mixin.py',
        'class_name': 'SummaryDisplayMixin',
        'desc': 'Step summary display',
        'methods': ['_display_step_summary']
    },
    {
        'folder': 'mixins/display',
        'file': 'table_display_mixin.py',
        'class_name': 'TableDisplayMixin',
        'desc': 'Table and concept display',
        'methods': ['_display_prompts_formatted', '_display_concepts_table', '_get_concept_selection']
    },
    {
        'folder': 'mixins/refinement',
        'file': 'step2_refinement_mixin.py',
        'class_name': 'Step2RefinementMixin',
        'desc': 'Step 2 prompt refinement',
        'methods': ['_is_selection_incomplete', '_refine_step2_prompts', '_call_step2_refinement']
    },
    {
        'folder': 'mixins/refinement',
        'file': 'step3_refinement_mixin.py',
        'class_name': 'Step3RefinementMixin',
        'desc': 'Step 3 video prompt refinement',
        'methods': ['_refine_step3_prompts', '_call_step3_refinement']
    },
    {
        'folder': 'mixins/refinement',
        'file': 'step6_refinement_mixin.py',
        'class_name': 'Step6RefinementMixin',
        'desc': 'Step 6 music prompt refinement',
        'methods': ['_get_multiline_input', '_refine_step6_method', '_reselect_step6_music', '_refine_step6_prompts']
    },
    {
        'folder': 'mixins/refinement',
        'file': 'step4_refinement_mixin.py',
        'class_name': 'Step4RefinementMixin',
        'desc': 'Step 4 and 6 refinement',
        'methods': ['_call_step6_refinement', '_regenerate_step4_paragraphs']
    },
    {
        'folder': 'mixins/refinement',
        'file': 'refinement_utils_mixin.py',
        'class_name': 'RefinementUtilsMixin',
        'desc': 'Refinement utility methods',
        'methods': ['_select_prompts_to_refine', '_refine_prompts', '_select_video_prompt_types',
                   '_refine_video_prompts', '_construct_refinement_prompt', '_construct_refinement_prompt_legacy',
                   '_construct_video_refinement_prompt']
    },
    {
        'folder': 'mixins/processors',
        'file': 'selection_processor_mixin.py',
        'class_name': 'SelectionProcessorMixin',
        'desc': 'Incomplete selection completion',
        'methods': ['_complete_incomplete_selection', '_display_options_table']
    },
    {
        'folder': 'mixins/processors',
        'file': 'user_input_mixin.py',
        'class_name': 'UserInputMixin',
        'desc': 'User input processing',
        'methods': ['_get_user_selection', '_process_user_input_step']
    },
    {
        'folder': 'mixins/processors',
        'file': 'file_io_mixin.py',
        'class_name': 'FileIOMixin',
        'desc': 'File input and export',
        'methods': ['_process_file_input_step', '_sanitize_text', '_process_file_export_step']
    },
    {
        'folder': 'mixins/processors',
        'file': 'validation_mixin.py',
        'class_name': 'ValidationMixin',
        'desc': 'Validation step processing',
        'methods': ['_process_validation_step']
    },
    {
        'folder': 'mixins/execution',
        'file': 'prompt_execution_mixin.py',
        'class_name': 'PromptExecutionMixin',
        'desc': 'Prompt execution',
        'methods': ['_process_prompt_execution_step', '_parse_json_response']
    },
    {
        'folder': 'mixins/utils',
        'file': 'logging_helper_mixin.py',
        'class_name': 'LoggingHelperMixin',
        'desc': 'Logging and nested data utilities',
        'methods': ['_log_nested_dict', '_get_nested_value']
    },
    {
        'folder': 'mixins/state',
        'file': 'output_manager_mixin.py',
        'class_name': 'OutputManagerMixin',
        'desc': 'Step output loading and construction',
        'methods': ['_load_step_output', '_resolve_reference', '_set_nested_value', '_construct_step_output']
    },
    {
        'folder': 'mixins/state',
        'file': 'contract_validator_mixin.py',
        'class_name': 'ContractValidatorMixin',
        'desc': 'Output contract validation',
        'methods': ['_validate_output_against_contract', '_get_display_fields_from_format', '_get_required_fields_from_dynamic_input']
    },
    {
        'folder': 'mixins/state',
        'file': 'workflow_state_mixin.py',
        'class_name': 'WorkflowStateMixin',
        'desc': 'Workflow state management',
        'methods': ['_load_or_get_workflow_state', '_save_workflow_state', '_get_current_aesthetics', '_get_rejected_ideas']
    },
    {
        'folder': 'mixins/state',
        'file': 'file_manager_mixin.py',
        'class_name': 'FileManagerMixin',
        'desc': 'Workflow file management and backup',
        'methods': ['_delete_workflow_files', '_select_restart_mode', '_backup_workflow']
    },
    {
        'folder': 'mixins/workflow',
        'file': 'workflow_executor_mixin.py',
        'class_name': 'WorkflowExecutorMixin',
        'desc': 'Main workflow execution',
        'methods': ['process_workflow']
    },
    {
        'folder': 'mixins/prompts',
        'file': 'prompt_constructor_mixin.py',
        'class_name': 'PromptConstructorMixin',
        'desc': 'Prompt construction',
        'methods': ['_construct_prompt', '_construct_video_prompt', '_construct_per_model_prompt']
    },
    {
        'folder': 'mixins/prompts',
        'file': 'prompt_utils_mixin.py',
        'class_name': 'PromptUtilsMixin',
        'desc': 'Prompt utility methods',
        'methods': ['_construct_rerun_prompt', '_format_template_with_values', '_extract_template_variables']
    },
    {
        'folder': 'mixins/prompts',
        'file': 'schema_builder_mixin.py',
        'class_name': 'SchemaBuilderMixin',
        'desc': 'Response format schema building',
        'methods': ['_get_response_format_schema']
    },
]

def create_mixin_from_methods(grouping, methods_map):
    """Create a mixin file from specified methods."""
    folder = grouping['folder']
    filename = grouping['file']
    class_name = grouping['class_name']
    desc = grouping['desc']
    method_names = grouping['methods']

    # Create folder
    os.makedirs(folder, exist_ok=True)

    # Find methods in map
    method_objs = []
    for method_name in method_names:
        method = next((m for m in methods_map if m['name'] == method_name), None)
        if method:
            method_objs.append(method)
        else:
            print(f"WARNING: Method {method_name} not found!")

    if not method_objs:
        print(f"ERROR: No methods found for {filename}")
        return None, 0

    # Create header with imports
    if class_name == 'WorkflowProcessorBase':
        header = '''"""
Core initialization and setup for WorkflowProcessor.

Contains: __init__, _setup_logging, _load_ai_provider, _create_provider_with_config, _load_workflow
NO LOGIC CHANGES - exact copy of original code
"""

import argparse
import json
import os
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime
import sys
import re
from pathlib import Path
import base64
import shutil

# Import from split files
from helpers import ValidationRerunRequested, ConditionalFormatter, timer_worker
from ai_providers import AIProvider, OpenAIProvider, ClaudeProvider

class WorkflowProcessorBase:
    """Base class with core initialization."""

'''
    else:
        header = f'''"""
{desc}

Mixin for WorkflowProcessor class.
Contains methods: {', '.join(method_names)}
NO LOGIC CHANGES - exact copy of original code
"""

from typing import Dict, List, Optional, Any

class {class_name}:
    """Mixin class containing {desc.lower()}."""

'''

    # Extract method lines
    extracted_lines = []
    for method in method_objs:
        extracted_lines.extend(lines[method['start']:method['end']+1])
        extracted_lines.append('\n')  # Add blank line between methods

    # Write file
    filepath = os.path.join(folder, filename)
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(header)
        f.writelines(extracted_lines)

    line_count = len(extracted_lines)
    print(f"[OK] {filepath:60} ({line_count:4} lines, {len(method_objs)} methods)")

    return filepath, line_count

# Create method name to object map
methods_map = methods.copy()

# Process all groupings
print("\nCreating mixin files...\n")
total_lines = 0
created_files = []

for grouping in groupings:
    filepath, line_count = create_mixin_from_methods(grouping, methods_map)
    if filepath:
        created_files.append((filepath, line_count))
        total_lines += line_count

print(f"\n{'='*80}")
print(f"[OK] Created {len(created_files)} mixin files")
print(f"[OK] Total lines extracted: {total_lines}")
print(f"{'='*80}\n")

# Create __init__.py files
folders = set(g['folder'] for g in groupings)
for folder in folders:
    init_file = os.path.join(folder, '__init__.py')
    with open(init_file, 'w', encoding='utf-8') as f:
        f.write(f'"""Mixins for {folder.split("/")[-1]} functionality."""\n')
    print(f"[OK] Created {init_file}")

print("\n[OK] All mixin files created successfully!")
