import json

# Read workflow
with open('D:/openai/modular_dev/workflows/oms/workflow_v2.json', 'r', encoding='utf-8') as f:
    workflow = json.load(f)

# Find video animation prompts step
for i, step in enumerate(workflow['steps']):
    # Find the prompt template module for video animation
    if step.get('module_id') == 'prompt.template' and \
       'template' in step.get('inputs', {}) and \
       'video_animation_prompts.txt' in str(step['inputs']['template'].get('$ref', '')):
        # Update to use user template
        step['inputs']['template']['$ref'] = 'prompts/video_animation_prompts_user.txt'
        step['outputs_to_state']['rendered'] = 'video_prompts_user_content'
        print(f"Updated video prompts template at step {i}")

        # Find the corresponding api.openai call
        # It should be the next step
        if i+1 < len(workflow['steps']):
            api_step = workflow['steps'][i+1]
            if api_step.get('module_id') == 'api.openai':
                # Add system message
                api_step['inputs']['system'] = {
                    "$ref": "prompts/video_animation_prompts_system.txt",
                    "type": "text"
                }

                # Change input from array to single string
                api_step['inputs']['input'] = "$state.video_prompts_user_content"

                # Enable system message caching
                api_step['inputs']['cache_system_message'] = True

                print(f"Updated video prompts API call at step {i+1} to use system message with caching")
        break

# Write updated workflow
with open('D:/openai/modular_dev/workflows/oms/workflow_v2.json', 'w', encoding='utf-8') as f:
    json.dump(workflow, f, indent=2, ensure_ascii=False)

print("\nWorkflow updated successfully for video animation prompts caching!")
