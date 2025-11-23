#!/usr/bin/env python
"""
Verify that the optional direction input feature has been added correctly
"""
import json
import os

print("=" * 70)
print("DIRECTION INPUT FEATURE VERIFICATION")
print("=" * 70)

def verify_workflow(workflow_path, workflow_name):
    """Verify workflow has direction input added"""
    print(f"\n{workflow_name}:")
    print("-" * 70)

    with open(workflow_path, 'r', encoding='utf-8') as f:
        workflow = json.load(f)

    # Find user_input step
    for step in workflow['steps']:
        if step['step_id'] == 'user_input':
            # Check for direction input module
            direction_input_found = False
            aesthetic_var_found = False
            scene_var_found = False

            for i, module in enumerate(step['modules']):
                # Check for user.text_input with user_direction output
                if (module.get('module_id') == 'user.text_input' and
                    module.get('outputs_to_state', {}).get('value') == 'user_direction'):
                    direction_input_found = True
                    prompt = module['inputs'].get('prompt', '')
                    allow_empty = module['inputs'].get('allow_empty', False)
                    print(f"  OK Direction Input Module Found")
                    print(f"     Prompt: {prompt[:60]}...")
                    print(f"     Allow Empty: {allow_empty}")

                # Check aesthetic concepts template has user_direction variable
                if (module.get('module_id') == 'prompt.template' and
                    module.get('name') == 'aesthetic_concepts_prompt_template'):
                    variables = module.get('inputs', {}).get('variables', {})
                    if 'user_direction' in variables:
                        aesthetic_var_found = True
                        print(f"  OK Aesthetic Template has user_direction variable")

                # Check scene expansion template has user_direction variable
                if module.get('module_id') == 'prompt.template':
                    template_ref = module.get('inputs', {}).get('template', {}).get('$ref', '')
                    if 'scene_expansion' in template_ref:
                        variables = module.get('inputs', {}).get('variables', {})
                        if 'user_direction' in variables:
                            scene_var_found = True
                            print(f"  OK Scene Expansion Template has user_direction variable")

            # Overall status
            if direction_input_found and aesthetic_var_found and scene_var_found:
                print(f"  Status: ALL CHECKS PASSED")
                return True
            else:
                print(f"  Status: INCOMPLETE")
                if not direction_input_found:
                    print(f"    - Direction input module not found")
                if not aesthetic_var_found:
                    print(f"    - Aesthetic template missing user_direction variable")
                if not scene_var_found:
                    print(f"    - Scene expansion template missing user_direction variable")
                return False

    return False

def verify_template(template_path, template_name):
    """Verify template file includes user_direction"""
    print(f"\n{template_name}:")
    print("-" * 70)

    if not os.path.exists(template_path):
        print(f"  ERROR: File not found")
        return False

    with open(template_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # Check for user_direction conditional block
    has_user_direction = '{{#user_direction}}' in content or '{{user_direction}}' in content
    has_critical_marker = 'CRITICAL' in content and 'user-provided direction' in content.lower()

    if has_user_direction:
        print(f"  OK Contains user_direction template variable")
    else:
        print(f"  ERROR: Missing user_direction template variable")

    if has_critical_marker:
        print(f"  OK Contains CRITICAL marker for user direction")
    else:
        print(f"  WARNING: Missing CRITICAL emphasis marker")

    if has_user_direction:
        print(f"  Status: PASSED")
        return True
    else:
        print(f"  Status: FAILED")
        return False

# Verify workflows
modular_ok = verify_workflow(
    'D:/openai/modular/workflows/oms/workflow_v2.json',
    'Modular Workflow'
)

modular_dev_ok = verify_workflow(
    'D:/openai/modular_dev/workflows/oms/workflow_v2.json',
    'Modular_Dev Workflow'
)

# Verify templates
aesthetic_modular_ok = verify_template(
    'D:/openai/modular/workflows/oms/prompts/aesthetic_concepts_generation.txt',
    'Modular - Aesthetic Concepts Template'
)

aesthetic_dev_ok = verify_template(
    'D:/openai/modular_dev/workflows/oms/prompts/aesthetic_concepts_generation.txt',
    'Modular_Dev - Aesthetic Concepts Template'
)

scene_modular_ok = verify_template(
    'D:/openai/modular/workflows/oms/prompts/scene_expansion.txt',
    'Modular - Scene Expansion Template'
)

scene_dev_ok = verify_template(
    'D:/openai/modular_dev/workflows/oms/prompts/scene_expansion_user.txt',
    'Modular_Dev - Scene Expansion User Template'
)

# Summary
print("\n" + "=" * 70)
all_ok = (modular_ok and modular_dev_ok and aesthetic_modular_ok and
          aesthetic_dev_ok and scene_modular_ok and scene_dev_ok)

if all_ok:
    print("RESULT: All verifications PASSED")
    print("\nThe optional direction input feature is ready to use!")
    print("\nHow it works:")
    print("1. After selecting Motion Strength, user sees an optional input prompt")
    print("2. User can enter specific direction/guidance or press Enter to skip")
    print("3. If provided, direction is passed to aesthetic generation with CRITICAL priority")
    print("4. Direction is also included in scene expansion with CRITICAL consideration")
else:
    print("RESULT: Some verifications FAILED - see details above")
print("=" * 70)
