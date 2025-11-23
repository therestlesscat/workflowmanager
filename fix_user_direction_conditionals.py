#!/usr/bin/env python
"""
Fix user_direction to use conditional formatting instead of Mustache conditionals
"""
import json

def add_direction_formatter(workflow_path):
    """Add transform module to format user_direction section conditionally"""

    with open(workflow_path, 'r', encoding='utf-8') as f:
        workflow = json.load(f)

    for step in workflow['steps']:
        if step['step_id'] == 'user_input':
            modules = step['modules']

            # Find the user.text_input for direction
            direction_input_index = None
            for i, module in enumerate(modules):
                if (module.get('module_id') == 'user.text_input' and
                    module.get('outputs_to_state', {}).get('value') == 'user_direction'):
                    direction_input_index = i
                    break

            if direction_input_index is None:
                print(f"ERROR: Could not find user_direction input in {workflow_path}")
                continue

            # Add transform module right after the direction input
            formatter_module = {
                "module_id": "transform.conditional_text",
                "inputs": {
                    "condition_value": "$state.user_direction",
                    "text_if_not_empty": "- User Direction: $state.condition_value\n  ⚠️ CRITICAL: This user-provided direction MUST be treated as a top priority consideration when generating aesthetics and ideas. Ensure all concepts strongly align with this guidance while still respecting the tone, theme, and clarifiers above.",
                    "text_if_empty": ""
                },
                "outputs_to_state": {
                    "result": "user_direction_section"
                }
            }

            modules.insert(direction_input_index + 1, formatter_module)
            print(f"Added conditional formatter for user_direction in {workflow_path}")

            # Update aesthetic_concepts_prompt template to use user_direction_section
            for module in modules:
                if (module.get('module_id') == 'prompt.template' and
                    module.get('name') == 'aesthetic_concepts_prompt_template'):
                    # Remove user_direction, add user_direction_section
                    variables = module.get('inputs', {}).get('variables', {})
                    if 'user_direction' in variables:
                        del variables['user_direction']
                    variables['user_direction_section'] = "$state.user_direction_section"
                    print(f"  - Updated aesthetic template to use user_direction_section")

            # Add similar formatter for scene expansion
            # Find aesthetic concepts response module, add formatter after it
            for i, module in enumerate(modules):
                if (module.get('module_id') == 'user.select_from_list' and
                    'Select an idea' in module.get('inputs', {}).get('prompt', '')):

                    # Add scene expansion direction formatter
                    scene_formatter = {
                        "module_id": "transform.conditional_text",
                        "inputs": {
                            "condition_value": "$state.user_direction",
                            "text_if_not_empty": "- User Direction: $state.condition_value\n  ⚠️ CRITICAL: This user-provided direction MUST be considered as you expand the scene. Ensure the expansion aligns with this guidance while still preserving the original idea's integrity.",
                            "text_if_empty": ""
                        },
                        "outputs_to_state": {
                            "result": "user_direction_section_scene"
                        }
                    }

                    modules.insert(i + 1, scene_formatter)
                    print(f"  - Added conditional formatter for scene expansion")
                    break

            # Update scene expansion template to use user_direction_section_scene
            for module in modules:
                if module.get('module_id') == 'prompt.template':
                    template_ref = module.get('inputs', {}).get('template', {}).get('$ref', '')
                    if 'scene_expansion' in template_ref:
                        variables = module.get('inputs', {}).get('variables', {})
                        if 'user_direction' in variables:
                            del variables['user_direction']
                        variables['user_direction_section'] = "$state.user_direction_section_scene"
                        print(f"  - Updated scene expansion template to use user_direction_section")

            break

    # Save workflow
    with open(workflow_path, 'w', encoding='utf-8') as f:
        json.dump(workflow, f, indent=2)

    return True

print("=" * 70)
print("Fixing user_direction conditional formatting")
print("=" * 70)

print("\n1. Updating modular workflow...")
add_direction_formatter('D:/openai/modular/workflows/oms/workflow_v2.json')

print("\n2. Updating modular_dev workflow...")
add_direction_formatter('D:/openai/modular_dev/workflows/oms/workflow_v2.json')

print("\n" + "=" * 70)
print("Workflows updated - now need to update templates")
print("=" * 70)
