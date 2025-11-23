#!/usr/bin/env python
"""
Add optional direction/guidance input after motion strength selection in step 1
This applies to both modular and modular_dev workflows
"""
import json

def add_direction_input(workflow_path):
    """Add direction input module after motion strength selection"""

    # Load workflow
    with open(workflow_path, 'r', encoding='utf-8') as f:
        workflow = json.load(f)

    # Find step 1 (user_input)
    for step in workflow['steps']:
        if step['step_id'] == 'user_input':
            modules = step['modules']

            # Find the motion_strength status header module
            insert_index = None
            for i, module in enumerate(modules):
                if (module.get('module_id') == 'display.status_header' and
                    module.get('inputs', {}).get('action') == 'set_motion_strength'):
                    insert_index = i + 1
                    break

            if insert_index is None:
                print(f"ERROR: Could not find motion_strength status header in {workflow_path}")
                return False

            # Create the new modules to insert
            new_modules = [
                # Separator
                {
                    "module_id": "display.print_separator",
                    "inputs": {
                        "char": "-",
                        "length": 60
                    }
                },
                # Direction input
                {
                    "module_id": "user.text_input",
                    "inputs": {
                        "prompt": "Optional: Enter any specific direction or guidance for aesthetic/idea generation (press Enter to skip)",
                        "allow_empty": True
                    },
                    "outputs_to_state": {
                        "value": "user_direction"
                    }
                }
            ]

            # Insert the new modules
            for j, new_module in enumerate(new_modules):
                modules.insert(insert_index + j, new_module)

            print(f"Added direction input after motion strength in {workflow_path}")

            # Now update the aesthetic_concepts_prompt template to include user_direction
            for module in modules:
                if (module.get('module_id') == 'prompt.template' and
                    module.get('name') == 'aesthetic_concepts_prompt_template'):

                    # Add user_direction to variables
                    if 'variables' not in module['inputs']:
                        module['inputs']['variables'] = {}
                    module['inputs']['variables']['user_direction'] = "$state.user_direction"
                    print(f"  - Added user_direction variable to aesthetic concepts prompt template")

            # Update scene_expansion prompt template to include user_direction
            for module in modules:
                if module.get('module_id') == 'prompt.template':
                    template_ref = module.get('inputs', {}).get('template', {}).get('$ref')
                    if template_ref and 'scene_expansion' in template_ref:
                        # Add user_direction to variables
                        if 'variables' not in module['inputs']:
                            module['inputs']['variables'] = {}
                        module['inputs']['variables']['user_direction'] = "$state.user_direction"
                        print(f"  - Added user_direction variable to scene expansion prompt template")

            break

    # Save workflow
    with open(workflow_path, 'w', encoding='utf-8') as f:
        json.dump(workflow, f, indent=2)

    return True

# Update both workflows
print("=" * 70)
print("Adding optional direction input to workflows")
print("=" * 70)

print("\n1. Updating modular workflow...")
success1 = add_direction_input('D:/openai/modular/workflows/oms/workflow_v2.json')

print("\n2. Updating modular_dev workflow...")
success2 = add_direction_input('D:/openai/modular_dev/workflows/oms/workflow_v2.json')

if success1 and success2:
    print("\n" + "=" * 70)
    print("SUCCESS: Both workflows updated")
    print("=" * 70)
    print("\nNext steps:")
    print("1. Update aesthetic_concepts_generation.txt to use {{user_direction}}")
    print("2. Update scene_expansion.txt to use {{user_direction}}")
else:
    print("\nERROR: Some updates failed")
