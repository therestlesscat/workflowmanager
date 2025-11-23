#!/usr/bin/env python
"""
Extract embedded JSON schemas from workflow_v2.json templates
and convert them to proper JSON Schema format
"""

import json
import re
import sys

def example_to_json_schema(example_obj):
    """
    Convert an example JSON object to a proper JSON Schema

    This is a simplified conversion - handles basic types.
    More complex schemas might need manual adjustment.
    """
    if isinstance(example_obj, dict):
        properties = {}
        required = []
        for key, value in example_obj.items():
            properties[key] = example_to_json_schema(value)
            required.append(key)

        return {
            "type": "object",
            "properties": properties,
            "required": required,
            "additionalProperties": False
        }
    elif isinstance(example_obj, list):
        if len(example_obj) > 0:
            items_schema = example_to_json_schema(example_obj[0])
        else:
            items_schema = {"type": "string"}

        return {
            "type": "array",
            "items": items_schema
        }
    elif isinstance(example_obj, bool):
        return {"type": "boolean"}
    elif isinstance(example_obj, int):
        return {"type": "integer"}
    elif isinstance(example_obj, float):
        return {"type": "number"}
    elif isinstance(example_obj, str):
        return {"type": "string"}
    else:
        return {"type": "string"}


def extract_schema_from_template(template):
    """Extract JSON schema from template text"""
    # Pattern 1: "Please respond with ONLY a JSON" or "Return ONLY a JSON"
    # Look for the instruction line
    patterns = [
        r'Please respond with ONLY a JSON object matching this exact format:\s*',
        r'Return ONLY a JSON object in this exact format:\s*',
        r'Please respond with ONLY a JSON[^{]*:\s*'
    ]

    for pattern in patterns:
        match = re.search(pattern, template, re.IGNORECASE)
        if match:
            # Find the JSON that follows
            json_start = match.end()
            # The JSON should be from the first { to the end of the template
            remaining = template[json_start:].strip()

            if remaining.startswith('{'):
                # Clean up placeholder patterns before parsing
                # Replace "..." string placeholders with actual string
                cleaned = remaining.replace('"..."', '"placeholder"')
                # Remove array continuation markers like "... (5 total)"
                cleaned = re.sub(r',?\s*\.\.\.\s*\([^)]+\)', '', cleaned)
                # Remove standalone "..." in arrays/objects
                cleaned = re.sub(r',?\s*\.\.\.\s*,?', '', cleaned)

                # Parse the JSON (it should go to the end)
                try:
                    example = json.loads(cleaned)
                    # Convert to JSON Schema
                    json_schema = example_to_json_schema(example)
                    # Remove the schema instruction and JSON from template
                    clean_template = template[:match.start()].rstrip()
                    return clean_template, json_schema
                except json.JSONDecodeError as e:
                    print(f"Failed to parse schema: {e}", file=sys.stderr)
                    print(f"JSON text preview: {cleaned[:200]}", file=sys.stderr)
                    return template, None

    # Pattern 2: Generic JSON instruction (no schema provided)
    # These don't have explicit schemas, so we'll just note them
    if re.search(r'(?i)(respond with|return|output).*json', template):
        print("Note: Found generic JSON instruction but no explicit schema", file=sys.stderr)

    return template, None


def main():
    with open('workflows/workflow_v2.json', 'r', encoding='utf-8') as f:
        workflow = json.load(f)

    print("Extracting schemas from workflow templates...")
    print("=" * 80)

    modified_count = 0

    for step_idx, step in enumerate(workflow['steps']):
        step_id = step.get('step_id', f'step_{step_idx}')

        for mod_idx, module in enumerate(step.get('modules', [])):
            if module.get('module_id') == 'prompt.template':
                template = module.get('inputs', {}).get('template', '')

                # Try to extract schema
                clean_template, json_schema = extract_schema_from_template(template)

                if json_schema:
                    print(f"\nStep: {step_id}, Module {mod_idx}")
                    print(f"Extracted schema")
                    print(f"Original template length: {len(template)}")
                    print(f"Clean template length: {len(clean_template)}")

                    # Update the module
                    module['inputs']['template'] = clean_template
                    module['inputs']['output_schema'] = json_schema

                    # Update outputs_to_state to include schema
                    if 'outputs_to_state' not in module:
                        module['outputs_to_state'] = {}

                    # Get the current rendered output name
                    rendered_key = module['outputs_to_state'].get('rendered', 'prompt')
                    schema_key = rendered_key.replace('_prompt', '_schema')
                    module['outputs_to_state']['output_schema'] = schema_key

                    modified_count += 1

    print("\n" + "=" * 80)
    print(f"Modified {modified_count} prompt.template modules")

    # Save the updated workflow
    output_file = 'workflows/workflow_v2_with_schemas.json'
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(workflow, f, indent=2, ensure_ascii=False)

    print(f"Saved updated workflow to: {output_file}")
    print("\nNext step: Update api.openai modules to use the schemas from state")


if __name__ == '__main__':
    main()
