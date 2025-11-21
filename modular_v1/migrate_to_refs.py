#!/usr/bin/env python
"""
Migrate workflow JSON to use file references for templates and schemas

This script:
1. Extracts templates (>2 lines) to separate .txt files
2. Extracts output_schema to separate .json files
3. Replaces inline values with {"$ref": "path", "type": "text|json"}
4. Saves updated workflow and creates backup
"""

import json
import os
import sys
import re


def sanitize_filename(name):
    """Convert a name to a safe filename"""
    # Remove or replace special characters
    name = re.sub(r'[^\w\s-]', '', name)
    # Replace spaces with underscores
    name = re.sub(r'\s+', '_', name)
    # Convert to lowercase
    name = name.lower()
    return name


def extract_templates_and_schemas(workflow_path, output_dir=None):
    """
    Extract templates and schemas from workflow JSON

    Args:
        workflow_path: Path to workflow JSON file
        output_dir: Directory to save extracted files (defaults to workflow directory)

    Returns:
        dict: Statistics about extraction
    """
    # Load workflow
    with open(workflow_path, 'r', encoding='utf-8') as f:
        workflow = json.load(f)

    # Determine output directory
    if output_dir is None:
        output_dir = os.path.dirname(os.path.abspath(workflow_path))

    prompts_dir = os.path.join(output_dir, 'prompts')
    schemas_dir = os.path.join(output_dir, 'schemas')

    # Create directories
    os.makedirs(prompts_dir, exist_ok=True)
    os.makedirs(schemas_dir, exist_ok=True)

    stats = {
        'templates_extracted': 0,
        'schemas_extracted': 0,
        'templates_skipped': 0,
        'schemas_skipped': 0
    }

    # Track used filenames to avoid collisions
    used_filenames = set()

    print("Extracting templates and schemas...")
    print("=" * 80)

    # Process each step
    for step_idx, step in enumerate(workflow['steps']):
        step_id = step.get('step_id', f'step_{step_idx}')

        # Process each module
        for mod_idx, module in enumerate(step.get('modules', [])):
            if module.get('module_id') != 'prompt.template':
                continue

            inputs = module.get('inputs', {})
            template = inputs.get('template')
            output_schema = inputs.get('output_schema')

            # Skip if already using file reference
            if isinstance(template, dict) and '$ref' in template:
                stats['templates_skipped'] += 1
                print(f"  Skipped (already ref): {step_id}, module {mod_idx} template")
                continue

            # Extract template if it's long enough (>2 lines)
            if isinstance(template, str):
                line_count = template.count('\n') + 1

                if line_count > 2:
                    # Generate filename
                    module_name = module.get('name', f'{step_id}_module{mod_idx}')
                    base_name = sanitize_filename(module_name)

                    # Handle name collisions
                    filename = f'{base_name}.txt'
                    counter = 1
                    while filename in used_filenames:
                        filename = f'{base_name}_{counter}.txt'
                        counter += 1
                    used_filenames.add(filename)

                    # Save template file
                    template_path = os.path.join(prompts_dir, filename)
                    with open(template_path, 'w', encoding='utf-8') as f:
                        f.write(template)

                    # Update workflow to use reference
                    inputs['template'] = {
                        '$ref': f'prompts/{filename}',
                        'type': 'text'
                    }

                    stats['templates_extracted'] += 1
                    print(f"  Extracted: {step_id}, module {mod_idx} -> prompts/{filename}")
                    print(f"    Length: {len(template)} chars, {line_count} lines")
                else:
                    stats['templates_skipped'] += 1
                    print(f"  Skipped (too short): {step_id}, module {mod_idx} ({line_count} lines)")

            # Extract schema if present
            if isinstance(output_schema, dict) and '$ref' not in output_schema:
                # Generate filename based on outputs_to_state key
                outputs_to_state = module.get('outputs_to_state', {})
                schema_key = outputs_to_state.get('output_schema', f'{step_id}_schema')

                base_name = sanitize_filename(schema_key)

                # Handle name collisions
                filename = f'{base_name}.json'
                counter = 1
                while filename in used_filenames:
                    filename = f'{base_name}_{counter}.json'
                    counter += 1
                used_filenames.add(filename)

                # Save schema file
                schema_path = os.path.join(schemas_dir, filename)
                with open(schema_path, 'w', encoding='utf-8') as f:
                    json.dump(output_schema, f, indent=2, ensure_ascii=False)

                # Update workflow to use reference
                inputs['output_schema'] = {
                    '$ref': f'schemas/{filename}',
                    'type': 'json'
                }

                stats['schemas_extracted'] += 1
                print(f"  Extracted: {step_id}, module {mod_idx} schema -> schemas/{filename}")
            elif isinstance(output_schema, dict) and '$ref' in output_schema:
                stats['schemas_skipped'] += 1
                print(f"  Skipped (already ref): {step_id}, module {mod_idx} schema")

    print()
    print("=" * 80)
    print("Extraction Summary:")
    print(f"  Templates extracted: {stats['templates_extracted']}")
    print(f"  Templates skipped: {stats['templates_skipped']}")
    print(f"  Schemas extracted: {stats['schemas_extracted']}")
    print(f"  Schemas skipped: {stats['schemas_skipped']}")

    # Create backup
    backup_path = workflow_path.replace('.json', '_before_migration.json')
    if not os.path.exists(backup_path):
        with open(backup_path, 'w', encoding='utf-8') as f:
            # Reload original to ensure we backup the original
            with open(workflow_path, 'r', encoding='utf-8') as orig:
                original_workflow = json.load(orig)
            json.dump(original_workflow, f, indent=2, ensure_ascii=False)
        print(f"\nBackup saved: {backup_path}")
    else:
        print(f"\nBackup already exists: {backup_path}")

    # Save updated workflow
    with open(workflow_path, 'w', encoding='utf-8') as f:
        json.dump(workflow, f, indent=2, ensure_ascii=False)

    print(f"Updated workflow saved: {workflow_path}")

    return stats


def main():
    if len(sys.argv) < 2:
        print("Usage: python migrate_to_refs.py <workflow.json> [output_dir]")
        print()
        print("Examples:")
        print("  python migrate_to_refs.py workflows/workflow_v2.json")
        print("  python migrate_to_refs.py workflows/workflow_v2.json workflows/")
        sys.exit(1)

    workflow_path = sys.argv[1]
    output_dir = sys.argv[2] if len(sys.argv) > 2 else None

    if not os.path.exists(workflow_path):
        print(f"Error: Workflow file not found: {workflow_path}")
        sys.exit(1)

    stats = extract_templates_and_schemas(workflow_path, output_dir)

    print()
    print("Migration complete!")
    print(f"Total items processed: {stats['templates_extracted'] + stats['schemas_extracted']}")


if __name__ == '__main__':
    main()
