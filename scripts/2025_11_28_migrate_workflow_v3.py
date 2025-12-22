#!/usr/bin/env python3
"""
Workflow V3 Migration Script

Splits monolithic workflow_v2.json into modular step files:
- Creates workflow_v3.json with step references
- Creates steps/{N}_{step_id}/ folders with step.json, prompts/, schemas/
- Copies shared prompts into each step that uses them

Usage:
    python scripts/migrate_workflow_v3.py
"""

import json
import os
import re
import shutil
from typing import Dict, Any, List, Set


def find_refs_in_object(obj: Any, refs: Set[str] = None) -> Set[str]:
    """Recursively find all $ref paths in an object"""
    if refs is None:
        refs = set()

    if isinstance(obj, dict):
        if '$ref' in obj:
            refs.add(obj['$ref'])
        for v in obj.values():
            find_refs_in_object(v, refs)
    elif isinstance(obj, list):
        for item in obj:
            find_refs_in_object(item, refs)

    return refs


def update_refs_in_object(obj: Any, path_map: Dict[str, str]) -> Any:
    """Recursively update $ref paths using a mapping"""
    if isinstance(obj, dict):
        result = {}
        for k, v in obj.items():
            if k == '$ref' and v in path_map:
                result[k] = path_map[v]
            else:
                result[k] = update_refs_in_object(v, path_map)
        return result
    elif isinstance(obj, list):
        return [update_refs_in_object(item, path_map) for item in obj]
    return obj


def migrate_workflow(workflow_dir: str):
    """
    Migrate workflow_v2.json to workflow_v3.json with modular step files.

    Args:
        workflow_dir: Path to workflow directory (e.g., server/workflows/oms)
    """
    workflow_v2_path = os.path.join(workflow_dir, 'workflow_v2.json')
    workflow_v3_path = os.path.join(workflow_dir, 'workflow_v3.json')
    steps_dir = os.path.join(workflow_dir, 'steps')

    # Load workflow_v2
    print(f"Loading {workflow_v2_path}...")
    with open(workflow_v2_path, 'r', encoding='utf-8') as f:
        workflow = json.load(f)

    # Create steps directory
    os.makedirs(steps_dir, exist_ok=True)

    # Process each step
    steps = workflow.get('steps', [])
    step_refs = []

    for step_index, step in enumerate(steps, 1):
        step_id = step.get('step_id', f'step_{step_index}')
        step_folder_name = f"{step_index}_{step_id}"
        step_folder = os.path.join(steps_dir, step_folder_name)

        print(f"\nProcessing step {step_index}: {step_id}")

        # Create step folders
        os.makedirs(step_folder, exist_ok=True)
        os.makedirs(os.path.join(step_folder, 'prompts'), exist_ok=True)
        os.makedirs(os.path.join(step_folder, 'schemas'), exist_ok=True)

        # Find all $ref paths in this step
        refs = find_refs_in_object(step)
        print(f"  Found {len(refs)} file references")

        # Copy files and build path mapping
        path_map = {}
        for ref_path in refs:
            # Determine target path based on file type
            if ref_path.startswith('prompts/'):
                # Extract filename (handle nested paths like prompts/_shared/foo.txt)
                filename = os.path.basename(ref_path)
                target_rel = f"prompts/{filename}"
            elif ref_path.startswith('schemas/'):
                filename = os.path.basename(ref_path)
                target_rel = f"schemas/{filename}"
            else:
                # Unknown path type, keep as-is
                continue

            # Source and target paths
            source_path = os.path.join(workflow_dir, ref_path)
            target_path = os.path.join(step_folder, target_rel)

            # Copy file if it exists
            if os.path.exists(source_path):
                shutil.copy2(source_path, target_path)
                path_map[ref_path] = target_rel
                print(f"    Copied: {ref_path} -> {target_rel}")
            else:
                print(f"    WARNING: Source not found: {source_path}")

        # Update step with new relative paths
        updated_step = update_refs_in_object(step, path_map)

        # Write step.json
        step_json_path = os.path.join(step_folder, 'step.json')
        with open(step_json_path, 'w', encoding='utf-8') as f:
            json.dump(updated_step, f, indent=2, ensure_ascii=False)
        print(f"  Created: {step_json_path}")

        # Add step reference for workflow_v3
        step_refs.append({
            "$ref": f"steps/{step_folder_name}/step.json",
            "type": "json"
        })

    # Create workflow_v3.json
    workflow_v3 = {
        "workflow_run_id": workflow.get("workflow_run_id", "unknown"),
        "name": workflow.get("name", "Unknown Workflow"),
        "description": workflow.get("description", ""),
        "version": "3.0",
        "initial_state": workflow.get("initial_state", {}),
        "compatibility_categories": workflow.get("compatibility_categories", {}),
        "config": workflow.get("config", {}),
        "steps": step_refs
    }

    with open(workflow_v3_path, 'w', encoding='utf-8') as f:
        json.dump(workflow_v3, f, indent=2, ensure_ascii=False)
    print(f"\n\nCreated: {workflow_v3_path}")

    # Summary
    print(f"\n{'='*60}")
    print("Migration Complete!")
    print(f"{'='*60}")
    print(f"  - Created {len(step_refs)} step folders in {steps_dir}")
    print(f"  - Created {workflow_v3_path}")
    print(f"  - Original workflow_v2.json preserved as backup")
    print(f"\nTo use the new workflow:")
    print(f"  python run.py {workflow_v3_path}")


if __name__ == '__main__':
    # Default to OMS workflow
    script_dir = os.path.dirname(os.path.abspath(__file__))
    server_dir = os.path.dirname(script_dir)
    workflow_dir = os.path.join(server_dir, 'workflows', 'oms')

    if not os.path.exists(os.path.join(workflow_dir, 'workflow_v2.json')):
        print(f"Error: workflow_v2.json not found in {workflow_dir}")
        exit(1)

    migrate_workflow(workflow_dir)
