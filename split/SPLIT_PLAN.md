# Workflow Processor Split Plan

## Overview
Split `workflow_processor.py` (6,158 lines) into smaller files (<400 lines each) without changing logic.

## Current Structure Analysis

### Large Methods (>300 lines):
- `_complete_incomplete_selection` (305 lines)
- `_process_validation_step` (348 lines)
- `_process_prompt_execution_step` (771 lines)  ← **NEEDS SPLIT**
- `process_workflow` (981 lines)  ← **NEEDS SPLIT**
- `_get_response_format_schema` (275 lines)

### Medium Methods (100-300 lines):
- `_display_and_select_color_themes` (99 lines)
- `_display_step_summary` (151 lines)
- `_refine_step2_prompts` (129 lines)
- `_call_step2_refinement` (141 lines)
- `_refine_step3_prompts` (160 lines)
- `_call_step3_refinement` (192 lines)
- `_regenerate_step4_paragraphs` (125 lines)
- `_process_file_export_step` (203 lines)
- `_construct_prompt` (106 lines)
- `_construct_video_prompt` (167 lines)

## Split Strategy

### File 1: `workflow_processor_base.py` (~200 lines)
**Lines:** 1-220
**Purpose:** Base class setup, logging, AI provider loading
**Methods:**
- `__init__` (21-35)
- `_setup_logging` (36-69)
- `_load_ai_provider` (70-93)
- `_create_provider_with_config` (94-122)
- `_load_workflow` (123-134)
- `_encode_image_to_base64` (135-162)
- `_hex_to_ansi_swatch` (163-191)
- `_strip_ansi_codes` (192-204)
- `_pad_with_ansi` (205-220)

### File 2: `display_utils.py` (~250 lines)
**Lines:** 221-470
**Purpose:** Display and formatting utilities
**Methods:**
- `_display_and_select_color_themes` (221-319)
- `_display_step_summary` (320-470)

### File 3: `refinement_handlers_step2_3.py` (~390 lines)
**Lines:** 471-942
**Purpose:** Refinement handlers for Step 2 and Step 3
**Methods:**
- `_is_selection_incomplete` (471-512)
- `_refine_step2_prompts` (513-641)
- `_call_step2_refinement` (642-782)
- `_refine_step3_prompts` (783-942)

### File 4: `refinement_handlers_step3_6.py` (~395 lines)
**Lines:** 943-1386
**Purpose:** Refinement handlers for Step 3 (cont.) and Step 6
**Methods:**
- `_call_step3_refinement` (943-1134)
- `_get_multiline_input` (1135-1164)
- `_refine_step6_method` (1165-1187)
- `_reselect_step6_music` (1188-1290)
- `_refine_step6_prompts` (1291-1386)

### File 5: `refinement_handlers_step4_6.py` (~200 lines)
**Lines:** 1387-1583
**Purpose:** Remaining refinement handlers
**Methods:**
- `_call_step6_refinement` (1387-1458)
- `_regenerate_step4_paragraphs` (1459-1583)

### File 6: `step_processors_part1.py` (~395 lines)
**Lines:** 1584-1991
**Purpose:** Step processing methods (incomplete selection, user input)
**Methods:**
- `_complete_incomplete_selection` (1584-1888)  ← Large method (305 lines)
- `_display_options_table` (1889-1897)
- `_get_user_selection` (1898-1916)
- `_process_user_input_step` (1917-1991)

### File 7: `step_processors_part2.py` (~395 lines)
**Lines:** 1992-2308
**Purpose:** File input/export processing
**Methods:**
- `_process_file_input_step` (1992-2068)
- `_sanitize_text` (2069-2105)
- `_process_file_export_step` (2106-2308)  ← Large method (203 lines)

### File 8: `validation_processor.py` (~348 lines)
**Lines:** 2309-2656
**Purpose:** Validation step processing
**Methods:**
- `_process_validation_step` (2309-2656)  ← Large method (348 lines)

### File 9: `prompt_execution_part1.py` (~390 lines)
**Lines:** 2657-3100 (approximately, split the 771-line method)
**Purpose:** First half of prompt execution
**Note:** Will need to split `_process_prompt_execution_step` carefully

### File 10: `prompt_execution_part2.py` (~381 lines)
**Lines:** 3101-3427 + 3428-3468 (end of large method + parse_json_response)
**Purpose:** Second half of prompt execution + JSON parsing
**Methods:**
- End of `_process_prompt_execution_step`
- `_parse_json_response` (3428-3468)

### File 11: `refinement_prompts.py` (~365 lines)
**Lines:** 3469-3833
**Purpose:** Refinement prompt construction and selection
**Methods:**
- `_select_prompts_to_refine` (3469-3515)
- `_refine_prompts` (3516-3578)
- `_select_video_prompt_types` (3579-3608)
- `_refine_video_prompts` (3609-3669)
- `_construct_refinement_prompt` (3670-3723)
- `_construct_refinement_prompt_legacy` (3724-3754)
- `_construct_video_refinement_prompt` (3755-3833)
- `_display_prompts_formatted` (3834-3877)

### File 12: `selection_helpers.py` (~218 lines)
**Lines:** 3878-4051 (minus overlap with file 11)
**Purpose:** Selection and display helpers
**Methods:**
- `_display_concepts_table` (3878-3949)
- `_get_concept_selection` (3950-4003)
- `_log_nested_dict` (4004-4019)
- `_get_nested_value` (4020-4051)

### File 13: `state_management.py` (~391 lines)
**Lines:** 4052-4482
**Purpose:** State and output management
**Methods:**
- `_load_step_output` (4052-4073)
- `_resolve_reference` (4074-4133)
- `_set_nested_value` (4134-4147)
- `_construct_step_output` (4148-4197)
- `_validate_output_against_contract` (4198-4212)
- `_get_display_fields_from_format` (4213-4241)
- `_get_required_fields_from_dynamic_input` (4242-4260)
- `_load_or_get_workflow_state` (4261-4328)
- `_save_workflow_state` (4329-4338)
- `_get_current_aesthetics` (4339-4362)
- `_get_rejected_ideas` (4363-4391)
- `_delete_workflow_files` (4392-4416)
- `_select_restart_mode` (4417-4439)
- `_backup_workflow` (4440-4482)

### File 14: `workflow_executor_part1.py` (~330 lines)
**Lines:** 4483-4900 (approximately, first third of 981-line method)
**Purpose:** First part of main workflow execution
**Note:** Will need to split `process_workflow` carefully

### File 15: `workflow_executor_part2.py` (~330 lines)
**Lines:** 4901-5200 (approximately, second third of 981-line method)
**Purpose:** Middle part of main workflow execution

### File 16: `workflow_executor_part3.py` (~263 lines)
**Lines:** 5201-5463 (approximately, last third of 981-line method)
**Purpose:** Final part of main workflow execution

### File 17: `prompt_builders_part1.py` (~380 lines)
**Lines:** 5464-5821 (includes first 3 construct methods)
**Purpose:** Prompt construction methods
**Methods:**
- `_construct_prompt` (5464-5569)
- `_construct_video_prompt` (5570-5736)
- `_construct_per_model_prompt` (5737-5821)

### File 18: `prompt_builders_part2.py` (~303 lines)
**Lines:** 5822-6158 (remaining construct methods)
**Purpose:** Additional prompt construction and schema methods
**Methods:**
- `_construct_rerun_prompt` (5822-5855)
- `_format_template_with_values` (5856-5878)
- `_extract_template_variables` (5879-5883)
- `_get_response_format_schema` (5884-6158)  ← Large method (275 lines)

### File 19: `workflow_processor.py` (NEW - coordination file, ~150 lines)
**Purpose:** Main class that imports all mixins and coordinates
**Content:**
- Imports from all split files
- WorkflowProcessor class definition that inherits from all mixins
- Or uses composition pattern to delegate to split modules

## Implementation Notes

1. **ai_providers.py** (497 lines) is OK - just slightly over 400 but logically cohesive
2. **helpers.py** (40 lines) - already small, no split needed
3. **main.py** (36 lines) - already small, no split needed

## Challenges

### Large Methods That Can't Be Easily Split:
1. `_process_prompt_execution_step` (771 lines) - Complex logic, may need to extract sub-functions
2. `process_workflow` (981 lines) - Main workflow loop, may need to extract step handlers
3. `_complete_incomplete_selection` (305 lines) - Selection completion logic
4. `_process_validation_step` (348 lines) - Validation logic

### Strategy for Large Methods:
- Keep method intact but move to dedicated file
- Or extract internal logic blocks into helper functions (if we're allowed to create helper functions while keeping logic identical)
- Since we want "logic untouched", we'll keep methods intact and just move them to separate files

## Alternative Simpler Strategy

### Option A: Simple Functional Grouping (Recommended)
Keep large methods intact, group by functionality:

1. **workflow_processor_core.py** (~200 lines) - Init, setup, logging
2. **display_formatters.py** (<400 lines) - All display methods
3. **refinement_step2.py** (<400 lines) - Step 2 refinement
4. **refinement_step3.py** (<400 lines) - Step 3 refinement
5. **refinement_step4_6.py** (<400 lines) - Step 4 & 6 refinement
6. **step_processors.py** (~700 lines, split into 2) - Process user input, file input/export
7. **validation_processor.py** (~350 lines) - Validation processing
8. **prompt_execution.py** (~800 lines, split into 2) - Prompt execution
9. **refinement_utils.py** (<400 lines) - Refinement utilities
10. **selection_display.py** (<400 lines) - Selection helpers
11. **state_manager.py** (<400 lines) - State management
12. **workflow_runner.py** (1000 lines, split into 3) - Main process_workflow
13. **prompt_builders.py** (~700 lines, split into 2) - Prompt construction

This gives us approximately **15-17 files**, each under 400 lines.
