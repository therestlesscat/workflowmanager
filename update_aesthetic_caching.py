"""
Update aesthetic_concepts_generation to use split prompts with caching
"""
import json

with open('D:/openai/modular_dev/workflows/oms/workflow_v2.json', 'r', encoding='utf-8') as f:
    workflow = json.load(f)

# Find the aesthetic_concepts_prompt_template module
for i, step in enumerate(workflow['steps']):
    for j, module in enumerate(step.get('modules', [])):
        if module.get('name') == 'aesthetic_concepts_prompt_template':
            print(f"Found aesthetic_concepts_prompt_template at step {i}, module {j}")

            # Update to use user template
            module['inputs']['template']['$ref'] = 'prompts/aesthetic_concepts_generation_user.txt'
            module['outputs_to_state']['rendered'] = 'aesthetic_concepts_user_content'
            print("Updated prompt template to use _user.txt")

            # Find the next module (should be aesthetic_concepts_api)
            if j + 1 < len(step['modules']):
                api_module = step['modules'][j + 1]
                if api_module.get('name') == 'aesthetic_concepts_api':
                    print(f"Found aesthetic_concepts_api at step {i}, module {j+1}")

                    # Add system message
                    api_module['inputs']['system'] = {
                        "$ref": "prompts/aesthetic_concepts_generation_system.txt",
                        "type": "text"
                    }
                    print("Added system message reference")

                    # Change input from array to single string
                    api_module['inputs']['input'] = "$state.aesthetic_concepts_user_content"
                    print("Changed input to reference user content")

                    # Enable system message caching
                    api_module['inputs']['cache_system_message'] = True
                    print("Enabled cache_system_message")

            break
    else:
        continue
    break

# Write updated workflow
with open('D:/openai/modular_dev/workflows/oms/workflow_v2.json', 'w', encoding='utf-8') as f:
    json.dump(workflow, f, indent=2, ensure_ascii=False)

print("\nWorkflow updated successfully for aesthetic_concepts caching!")
