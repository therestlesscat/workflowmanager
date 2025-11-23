#!/usr/bin/env python
"""
Update workflow JSON to use split prompts with caching enabled
"""
import json

# Load workflow
with open('D:/openai/modular_dev/workflows/oms/workflow_v2.json', 'r', encoding='utf-8') as f:
    workflow = json.load(f)

# Function to find and update prompt generation step
def update_image_prompts_step(workflow):
    """Update the image prompts generation step to use split templates with caching"""
    for step in workflow['steps']:
        if step['step_id'] == 'prompt_generation':
            for i, module in enumerate(step['modules']):
                # Find the prompt.template module for image prompts
                if module.get('module_id') == 'prompt.template':
                    template_ref = module['inputs'].get('template', {}).get('$ref')
                    if template_ref == 'prompts/image_prompts_generation.txt':
                        # Update to use user template (dynamic context)
                        module['inputs']['template']['$ref'] = 'prompts/image_prompts_generation_user.txt'
                        module['outputs_to_state']['rendered'] = 'image_prompts_user_content'
                        print("Updated image prompts template module to use _user.txt")

                # Find the api.openai module and update it
                if module.get('module_id') == 'api.openai' and module.get('name') == 'generate_prompts_api':
                    # Change from single user message to system + user messages
                    module['inputs']['system'] = {
                        "$ref": "prompts/image_prompts_generation_system.txt",
                        "type": "text"
                    }
                    module['inputs']['input'] = "$state.image_prompts_user_content"
                    module['inputs']['cache_system_message'] = True
                    print("Updated image prompts API call to use system message with caching")
                    break
            break

# Update steps
update_image_prompts_step(workflow)

# Save workflow
with open('D:/openai/modular_dev/workflows/oms/workflow_v2.json', 'w', encoding='utf-8') as f:
    json.dump(workflow, f, indent=2)

print("\nWorkflow updated successfully for image prompts caching!")
