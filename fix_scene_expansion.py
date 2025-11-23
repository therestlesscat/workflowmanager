#!/usr/bin/env python
"""
Fix scene expansion step to properly use split templates with caching
"""
import json

# Load workflow
with open('D:/openai/modular_dev/workflows/oms/workflow_v2.json', 'r', encoding='utf-8') as f:
    workflow = json.load(f)

# Find and update scene expansion step
for step in workflow['steps']:
    if step['step_id'] == 'user_input':
        for i, module in enumerate(step['modules']):
            # Find the api.openai module (should be after prompt.template)
            if module.get('module_id') == 'api.openai':
                # Check if this is the scene expansion API call
                if 'input' in module['inputs']:
                    input_val = module['inputs']['input']
                    if isinstance(input_val, list) and len(input_val) > 0:
                        if isinstance(input_val[0], dict) and input_val[0].get('content') == '$state.scene_expansion_prompt':
                            print("Found scene expansion API module")

                            # Add system message with static instructions
                            module['inputs']['system'] = {
                                "$ref": "prompts/scene_expansion_system.txt",
                                "type": "text"
                            }

                            # Change input to use the user content from template rendering
                            module['inputs']['input'] = "$state.scene_expansion_user_content"

                            # Enable caching for system message
                            module['inputs']['cache_system_message'] = True

                            print("Updated scene expansion API call:")
                            print("  - Added system message from scene_expansion_system.txt")
                            print("  - Changed input to use scene_expansion_user_content")
                            print("  - Enabled cache_system_message")
                            break
        break

# Save workflow
with open('D:/openai/modular_dev/workflows/oms/workflow_v2.json', 'w', encoding='utf-8') as f:
    json.dump(workflow, f, indent=2)

print("\nScene expansion step updated successfully!")
