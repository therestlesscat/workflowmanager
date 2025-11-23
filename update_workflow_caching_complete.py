#!/usr/bin/env python
"""
Update workflow JSON to use split prompts with caching for all applicable steps
"""
import json

# Load workflow
with open('D:/openai/modular_dev/workflows/oms/workflow_v2.json', 'r', encoding='utf-8') as f:
    workflow = json.load(f)

# Function to update video animation prompts step
def update_video_prompts_step(workflow):
    """Update the video prompts generation step to use split templates with caching"""
    for step in workflow['steps']:
        if step['step_id'] == 'video_prompt_generation':
            for i, module in enumerate(step['modules']):
                # Find the prompt.template module for video prompts
                if module.get('module_id') == 'prompt.template':
                    template_ref = module['inputs'].get('template', {}).get('$ref')
                    if template_ref == 'prompts/video_animation_prompts.txt':
                        # Update to use user template (dynamic context)
                        module['inputs']['template']['$ref'] = 'prompts/video_animation_prompts_user.txt'
                        module['outputs_to_state']['rendered'] = 'video_prompts_user_content'
                        print("Updated video prompts template module to use _user.txt")

                # Find the api.openai module and update it
                if module.get('module_id') == 'api.openai' and module.get('name') == 'generate_video_prompts_api':
                    # Change from single user message to system + user messages
                    module['inputs']['system'] = {
                        "$ref": "prompts/video_animation_prompts_system.txt",
                        "type": "text"
                    }
                    module['inputs']['input'] = "$state.video_prompts_user_content"
                    module['inputs']['cache_system_message'] = True
                    print("Updated video prompts API call to use system message with caching")
                    break
            break

# Function to update scene expansion step
def update_scene_expansion_step(workflow):
    """Update the scene expansion step to use split templates with caching"""
    for step in workflow['steps']:
        if step['step_id'] == 'user_input':
            for i, module in enumerate(step['modules']):
                # Find the prompt.template module for scene expansion
                if module.get('module_id') == 'prompt.template':
                    template_ref = module['inputs'].get('template', {}).get('$ref')
                    if template_ref == 'prompts/scene_expansion.txt':
                        # Update to use user template (dynamic context)
                        module['inputs']['template']['$ref'] = 'prompts/scene_expansion_user.txt'
                        module['outputs_to_state']['rendered'] = 'scene_expansion_user_content'
                        print("Updated scene expansion template module to use _user.txt")

                # Find the api.openai module and update it
                if module.get('module_id') == 'api.openai' and module.get('name') == 'expand_scene_api':
                    # Change from single user message to system + user messages
                    module['inputs']['system'] = {
                        "$ref": "prompts/scene_expansion_system.txt",
                        "type": "text"
                    }
                    module['inputs']['input'] = "$state.scene_expansion_user_content"
                    module['inputs']['cache_system_message'] = True
                    print("Updated scene expansion API call to use system message with caching")
                    break
            break

# Update all steps
print("Updating video animation prompts step...")
update_video_prompts_step(workflow)

print("\nUpdating scene expansion step...")
update_scene_expansion_step(workflow)

# Save workflow
with open('D:/openai/modular_dev/workflows/oms/workflow_v2.json', 'w', encoding='utf-8') as f:
    json.dump(workflow, f, indent=2)

print("\nAll workflow updates completed successfully!")
print("\nSummary:")
print("- Image prompts: Using split templates with system message caching")
print("- Video prompts: Using split templates with system message caching")
print("- Scene expansion: Using split templates with system message caching")
