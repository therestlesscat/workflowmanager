#!/usr/bin/env python
"""
Update api.openai modules to use output_schema from state
"""

import json
import sys

def main():
    with open('workflows/workflow_v2_with_schemas.json', 'r', encoding='utf-8') as f:
        workflow = json.load(f)

    print("Updating api.openai modules to use output_schema...")
    print("=" * 80)

    modified_count = 0

    for step_idx, step in enumerate(workflow['steps']):
        step_id = step.get('step_id', f'step_{step_idx}')
        modules = step.get('modules', [])

        for mod_idx in range(len(modules)):
            module = modules[mod_idx]

            # Look for api.openai modules
            if module.get('module_id') == 'api.openai':
                # Check if there's a prompt.template module before this one
                # that has output_schema
                for prev_idx in range(mod_idx - 1, -1, -1):
                    prev_module = modules[prev_idx]

                    if prev_module.get('module_id') == 'prompt.template':
                        # Check if this template has output_schema
                        outputs = prev_module.get('outputs_to_state', {})
                        schema_key = outputs.get('output_schema')

                        if schema_key:
                            # Update the api.openai module to use this schema
                            if 'inputs' not in module:
                                module['inputs'] = {}

                            module['inputs']['output_schema'] = f"$state.{schema_key}"

                            print(f"\nStep: {step_id}, Module {mod_idx}")
                            print(f"  Linked to schema: $state.{schema_key}")
                            modified_count += 1

                        break  # Only check the most recent prompt.template

    print("\n" + "=" * 80)
    print(f"Modified {modified_count} api.openai modules")

    # Save the updated workflow
    output_file = 'workflows/workflow_v2_updated.json'
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(workflow, f, indent=2, ensure_ascii=False)

    print(f"Saved updated workflow to: {output_file}")


if __name__ == '__main__':
    main()
