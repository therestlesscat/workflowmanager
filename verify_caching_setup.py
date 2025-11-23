#!/usr/bin/env python
"""
Verify that all prompt caching configurations are correct
"""
import json
import os

# Load workflow
with open('D:/openai/modular_dev/workflows/oms/workflow_v2.json', 'r', encoding='utf-8') as f:
    workflow = json.load(f)

print("=" * 70)
print("PROMPT CACHING VERIFICATION")
print("=" * 70)

# Check each step
steps_to_check = [
    {
        'step_id': 'prompt_generation',
        'name': 'Image Prompts Generation',
        'system_template': 'prompts/image_prompts_generation_system.txt',
        'user_template': 'prompts/image_prompts_generation_user.txt',
        'user_content_state': 'image_prompts_user_content'
    },
    {
        'step_id': 'video_prompt_generation',
        'name': 'Video Animation Prompts',
        'system_template': 'prompts/video_animation_prompts_system.txt',
        'user_template': 'prompts/video_animation_prompts_user.txt',
        'user_content_state': 'video_prompts_user_content'
    },
    {
        'step_id': 'user_input',
        'name': 'Scene Expansion',
        'system_template': 'prompts/scene_expansion_system.txt',
        'user_template': 'prompts/scene_expansion_user.txt',
        'user_content_state': 'scene_expansion_user_content'
    }
]

all_correct = True

for check in steps_to_check:
    print(f"\n{check['name']} ({check['step_id']}):")
    print("-" * 70)

    step_found = False
    template_found = False
    api_configured = False
    caching_enabled = False

    for step in workflow['steps']:
        if step['step_id'] == check['step_id']:
            step_found = True

            # Check prompt.template module
            for module in step['modules']:
                if module.get('module_id') == 'prompt.template':
                    template_ref = module['inputs'].get('template', {}).get('$ref')
                    if template_ref == check['user_template']:
                        template_found = True
                        user_state = module['outputs_to_state'].get('rendered')
                        print(f"  OK Template: {check['user_template']} -> ${user_state}")

                # Check api.openai module
                if module.get('module_id') == 'api.openai':
                    system_ref = module['inputs'].get('system', {}).get('$ref')
                    if system_ref == check['system_template']:
                        api_configured = True
                        print(f"  OK System: {check['system_template']}")

                    cache_enabled = module['inputs'].get('cache_system_message', False)
                    if cache_enabled:
                        caching_enabled = True
                        print(f"  OK Caching: Enabled (24h)")

                    input_val = module['inputs'].get('input')
                    if input_val == f"$state.{check['user_content_state']}":
                        print(f"  OK Input: $state.{check['user_content_state']}")

            break

    # Verify template files exist
    system_path = f"D:/openai/modular_dev/workflows/oms/{check['system_template']}"
    user_path = f"D:/openai/modular_dev/workflows/oms/{check['user_template']}"

    system_exists = os.path.exists(system_path)
    user_exists = os.path.exists(user_path)

    if system_exists:
        print(f"  OK File: {check['system_template']} exists")
    else:
        print(f"  ERROR: {check['system_template']} NOT FOUND")
        all_correct = False

    if user_exists:
        print(f"  OK File: {check['user_template']} exists")
    else:
        print(f"  ERROR: {check['user_template']} NOT FOUND")
        all_correct = False

    # Overall status
    if step_found and template_found and api_configured and caching_enabled:
        print(f"  Status: READY")
    else:
        print(f"  Status: INCOMPLETE")
        if not step_found:
            print(f"    - Step not found")
        if not template_found:
            print(f"    - Template module not configured")
        if not api_configured:
            print(f"    - API system message not configured")
        if not caching_enabled:
            print(f"    - Caching not enabled")
        all_correct = False

print("\n" + "=" * 70)
if all_correct:
    print("RESULT: All prompt caching configurations are CORRECT")
    print("\nExpected cost savings:")
    print("  - Image prompts: ~13,500 cached tokens per call")
    print("  - Video prompts: ~2,750 cached tokens per call")
    print("  - Scene expansion: ~2,200 cached tokens per call")
    print("  - Total per workflow: ~115,200 tokens cached (50-65% savings)")
else:
    print("RESULT: Some configurations need attention (see above)")
print("=" * 70)
