"""
Reset Workflow to Step/Module Script

Interactive script to reset a workflow to a specific point or cleanup orphan data.

Modes:
1. Step mode (default): Reset to a specific step
2. Module mode: Reset to a specific module within a step
3. Orphan mode: Detect and cleanup orphan events/branches

Usage:
    python scripts/2025_12_20_reset_workflow_to_step.py <db_name> [--list] [--project-name <name>] [--mode step|module|orphan]

Examples:
    # List mode (recommended) - show recent workflows and pick one
    python scripts/2025_12_20_reset_workflow_to_step.py workflow_db --list

    # By project name - find workflow by project_name field
    python scripts/2025_12_20_reset_workflow_to_step.py workflow_db --project-name "D:\\openai\\test\\test53"

    # Module mode - reset to a specific module within a step
    python scripts/2025_12_20_reset_workflow_to_step.py workflow_db --list --mode module

    # Orphan mode - detect and cleanup orphan events/branches
    python scripts/2025_12_20_reset_workflow_to_step.py workflow_db --list --mode orphan

The script will show a visual hierarchy like:
    Branch A (root):
        a1: user_input ........... [4 events]
        a2: prompt_generation .... [12 events]
        a3: image_analysis ....... [8 events]
            └─> Branch B (split at a3)
        a4: video_prompt ......... [6 events]

    Branch B (from a3):
        b4: video_prompt ......... [6 events]
        b5: text_overlays ........ [10 events]

In step mode: Enter a reset point like "a3" or "b5" to reset from that step.
In module mode: First select a step, then select a module within it to reset from.
In orphan mode: Shows categorized orphan items and lets you selectively delete them.

Orphan categories detected:
- Extra step_started events (duplicates from buggy resume cycles)
- Stale interactions (requests without responses)
- Orphan module_started (modules that never completed)
- Events after cutoff (events after last valid module_completed)
- Orphan branches (branches with missing parent)
- Unknown step events (events referencing non-existent steps)
"""

import sys
import os
import json
import argparse
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pymongo import MongoClient, ASCENDING, DESCENDING


def load_workflow_steps_from_db(db, version_id: str) -> Tuple[List[str], List[str], List[Dict[str, Any]]]:
    """
    Load step IDs, short names, and step data from workflow version in database.

    Args:
        db: Database connection
        version_id: The workflow_version_id to load

    Returns:
        Tuple of (step_ids, step_short_names, step_data_list)
    """
    version = db.workflow_versions.find_one({"workflow_version_id": version_id})
    if not version:
        print(f"Warning: Workflow version not found: {version_id}")
        return [], [], []

    resolved_workflow = version.get("resolved_workflow", {})
    if not resolved_workflow:
        print(f"Warning: No resolved_workflow in version: {version_id}")
        return [], [], []

    steps = resolved_workflow.get("steps", [])
    step_ids = []
    step_short_names = []
    step_data_list = []

    for step in steps:
        if isinstance(step, dict) and "step_id" in step:
            step_id = step["step_id"]
            step_ids.append(step_id)
            short_name = step_id.replace("_", " ")[:15]
            step_short_names.append(short_name)
            step_data_list.append(step)

    return step_ids, step_short_names, step_data_list


def load_workflow_steps(workflow_path: str) -> Tuple[List[str], List[str], List[str]]:
    """
    Load step IDs, short names, and step file paths from workflow JSON file.

    DEPRECATED: Use load_workflow_steps_from_db instead.

    Returns:
        Tuple of (step_ids, step_short_names, step_paths)
    """
    if not workflow_path or not os.path.exists(workflow_path):
        print(f"Warning: Workflow path not found: {workflow_path}")
        return [], [], []

    try:
        with open(workflow_path, 'r', encoding='utf-8') as f:
            workflow_data = json.load(f)
    except Exception as e:
        print(f"Warning: Failed to load workflow JSON: {e}")
        return [], [], []

    steps = workflow_data.get("steps", [])
    step_ids = []
    step_short_names = []
    step_paths = []

    for step_ref in steps:
        # Steps can be references like {"$ref": "steps/1_user_input/step.json", "type": "json"}
        if isinstance(step_ref, dict) and "$ref" in step_ref:
            ref_path = step_ref["$ref"]
            # Load the referenced step JSON
            step_full_path = os.path.join(os.path.dirname(workflow_path), ref_path)
            try:
                with open(step_full_path, 'r', encoding='utf-8') as f:
                    step_data = json.load(f)
                step_id = step_data.get("step_id", "")
                if step_id:
                    step_ids.append(step_id)
                    # Create short name from step_id
                    short_name = step_id.replace("_", " ")[:15]
                    step_short_names.append(short_name)
                    step_paths.append(step_full_path)
            except Exception as e:
                print(f"Warning: Failed to load step {ref_path}: {e}")
        elif isinstance(step_ref, dict) and "step_id" in step_ref:
            # Inline step definition
            step_id = step_ref["step_id"]
            step_ids.append(step_id)
            short_name = step_id.replace("_", " ")[:15]
            step_short_names.append(short_name)
            step_paths.append(None)  # No path for inline steps

    return step_ids, step_short_names, step_paths


def load_modules_from_step_data(step_data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Load module list from step data (from database).

    Returns:
        List of module dicts with 'name', 'module_id', 'index'
    """
    if not step_data:
        return []

    modules = step_data.get("modules", [])
    result = []

    for i, module in enumerate(modules):
        module_id = module.get("module_id", "")
        module_name = module.get("name", module_id)
        result.append({
            "index": i,
            "name": module_name,
            "module_id": module_id
        })

    return result


def load_modules_from_step(step_path: str) -> List[Dict[str, Any]]:
    """
    Load module list from a step JSON file.

    Returns:
        List of module dicts with 'name', 'module_id', 'index'
    """
    if not step_path or not os.path.exists(step_path):
        return []

    try:
        with open(step_path, 'r', encoding='utf-8') as f:
            step_data = json.load(f)
    except Exception as e:
        print(f"Warning: Failed to load step JSON: {e}")
        return []

    modules = step_data.get("modules", [])
    result = []

    for i, module in enumerate(modules):
        module_id = module.get("module_id", "")
        module_name = module.get("name", module_id)
        result.append({
            "index": i,
            "name": module_name,
            "module_id": module_id
        })

    return result


def get_step_number(step_id: str, step_order: List[str]) -> int:
    """Convert step_id to step number (1-N). Returns 0 if not found."""
    try:
        return step_order.index(step_id) + 1
    except ValueError:
        return 0


def find_workflow_by_folder(db, project_folder: str) -> Optional[Dict[str, Any]]:
    """Find workflow by project folder path (any status, most recent first)."""
    normalized = os.path.normpath(os.path.abspath(project_folder))
    normalized_forward = normalized.replace("\\", "/")

    # Try different path formats - get most recently updated workflow
    for path in [normalized, normalized_forward]:
        workflow = db.workflow_runs.find_one(
            {"project_path": path},
            sort=[("updated_at", DESCENDING)]
        )
        if workflow:
            return workflow

    # Try partial match on all workflows
    all_workflows = list(db.workflow_runs.find().sort("updated_at", DESCENDING))
    for wf in all_workflows:
        wf_path = wf.get("project_path", "")
        wf_normalized = os.path.normpath(wf_path) if wf_path else ""
        if wf_normalized == normalized or wf_path == normalized_forward:
            return wf

    return None


def get_branch_tree(db, workflow_run_id: str, step_order: List[str], step_short_names: List[str]) -> Dict[str, Any]:
    """
    Build a tree structure of branches with their steps and events.
    """
    # Get all branches
    branches = list(db.branches.find({"workflow_run_id": workflow_run_id}))

    # Debug: Show branch count
    if not branches:
        # Check if there are events without branch_id
        total_events = db.events.count_documents({"workflow_run_id": workflow_run_id})
        events_with_branch = db.events.count_documents({"workflow_run_id": workflow_run_id, "branch_id": {"$exists": True, "$ne": None}})
        print(f"\nDebug: No branches found in branches collection")
        print(f"Debug: Total events: {total_events}, Events with branch_id: {events_with_branch}")

    # Get current branch
    workflow = db.workflow_runs.find_one({"workflow_run_id": workflow_run_id})
    current_branch_id = workflow.get("current_branch_id") if workflow else None

    # Sort branches by creation order (using branch_id which is UUID7-based, so time-sortable)
    branches.sort(key=lambda b: b.get("branch_id", ""))

    # Assign letters to branches
    letter_map = {}
    letter_index = 0

    # First, find the root branch (no parent or first in lineage)
    root_branch = None
    for branch in branches:
        lineage = branch.get("lineage", [])
        if len(lineage) == 1:  # Root has only itself in lineage
            root_branch = branch
            break

    if root_branch:
        letter_map[root_branch["branch_id"]] = chr(ord('a') + letter_index)
        letter_index += 1

    # Assign letters to other branches in order
    for branch in branches:
        if branch["branch_id"] not in letter_map:
            letter_map[branch["branch_id"]] = chr(ord('a') + letter_index)
            letter_index += 1

    # Build branch info with steps
    result = {"branches": [], "letter_map": letter_map}

    for branch in branches:
        branch_id = branch["branch_id"]
        letter = letter_map[branch_id]

        # Find parent info from lineage
        lineage = branch.get("lineage", [])
        parent_letter = None
        parent_step = None

        if len(lineage) > 1:
            # Parent is the second-to-last in lineage
            parent_entry = lineage[-2]
            parent_branch_id = parent_entry.get("branch_id")
            cutoff_event_id = parent_entry.get("cutoff_event_id")

            parent_letter = letter_map.get(parent_branch_id)

            # Find the step of the cutoff event
            if cutoff_event_id:
                cutoff_event = db.events.find_one({"event_id": cutoff_event_id})
                if cutoff_event:
                    parent_step = get_step_number(cutoff_event.get("step_id", ""), step_order)

        # Get steps in this branch
        branch_events = list(db.events.find(
            {"workflow_run_id": workflow_run_id, "branch_id": branch_id}
        ).sort("event_id", ASCENDING))

        # Group events by step
        steps_data = {}
        for event in branch_events:
            step_id = event.get("step_id")
            if not step_id:
                continue
            step_num = get_step_number(step_id, step_order)
            if step_num == 0:
                continue

            if step_num not in steps_data:
                steps_data[step_num] = {
                    "step_num": step_num,
                    "step_id": step_id,
                    "event_count": 0,
                    "first_event_id": event.get("event_id")
                }
            steps_data[step_num]["event_count"] += 1

        # Find child branches (splits from this branch)
        child_splits = []
        for other_branch in branches:
            if other_branch["branch_id"] == branch_id:
                continue
            other_lineage = other_branch.get("lineage", [])
            for entry in other_lineage:
                if entry.get("branch_id") == branch_id and entry.get("cutoff_event_id"):
                    # Find the step where split occurred
                    cutoff_event = db.events.find_one({"event_id": entry["cutoff_event_id"]})
                    if cutoff_event:
                        split_step = get_step_number(cutoff_event.get("step_id", ""), step_order)
                        child_letter = letter_map.get(other_branch["branch_id"])
                        child_splits.append({
                            "step_num": split_step,
                            "child_letter": child_letter,
                            "child_branch_id": other_branch["branch_id"]
                        })
                    break

        result["branches"].append({
            "branch_id": branch_id,
            "letter": letter,
            "parent_letter": parent_letter,
            "parent_step": parent_step,
            "steps": sorted(steps_data.values(), key=lambda s: s["step_num"]),
            "child_splits": sorted(child_splits, key=lambda s: s["step_num"]),
            "is_current": branch_id == current_branch_id
        })

    return result


def print_branch_tree(tree: Dict[str, Any], step_short_names: List[str]):
    """Print the branch tree in a visual format."""
    print("\n" + "=" * 70)
    print("WORKFLOW BRANCH HIERARCHY")
    print("=" * 70)

    if not tree["branches"]:
        print("\n  (No branches found - workflow may need migration)")
        print("  Run the migration script to add branch_id to events:")
        print("  py scripts/2025_12_20_migrate_workflow_files_branch.py")
        print("\n" + "-" * 70)
        return

    for branch in tree["branches"]:
        letter = branch["letter"]
        is_current = branch["is_current"]
        current_marker = " (CURRENT)" if is_current else ""

        # Print branch header
        if branch["parent_letter"]:
            print(f"\nBranch {letter.upper()} (from {branch['parent_letter']}{branch['parent_step']}){current_marker}:")
        else:
            print(f"\nBranch {letter.upper()} (root){current_marker}:")

        # Print steps
        child_splits = {s["step_num"]: s["child_letter"] for s in branch["child_splits"]}

        if not branch["steps"]:
            print("        (no events with branch_id - run migration script)")

        for step in branch["steps"]:
            step_num = step["step_num"]
            step_name = step_short_names[step_num - 1] if step_num <= len(step_short_names) else step["step_id"]
            event_count = step["event_count"]

            # Format: a1: user_input ........... [4 events]
            code = f"{letter}{step_num}"
            step_display = f"{step_name}".ljust(18)
            dots = "." * (20 - len(step_display))
            print(f"    {code}: {step_display}{dots} [{event_count} events]")

            # Show split if there's a child branch from this step
            if step_num in child_splits:
                child = child_splits[step_num]
                print(f"        └─> Branch {child.upper()} splits here")

    print("\n" + "-" * 70)
    print("Enter reset point (e.g., 'a3' or 'b5') or 'q' to quit:")


def parse_reset_point(point: str, tree: Dict[str, Any]) -> Optional[Tuple[str, int, str]]:
    """
    Parse a reset point like 'a3' into (branch_id, step_num, branch_letter).

    Returns None if invalid.
    """
    if len(point) < 2:
        return None

    letter = point[0].lower()
    try:
        step_num = int(point[1:])
    except ValueError:
        return None

    # Find branch by letter
    for branch in tree["branches"]:
        if branch["letter"] == letter:
            return (branch["branch_id"], step_num, letter)

    return None


def get_affected_items(
    db,
    workflow_run_id: str,
    reset_branch_id: str,
    reset_step_num: int,
    tree: Dict[str, Any],
    step_order: List[str]
) -> Dict[str, Any]:
    """
    Calculate what will be deleted if we reset from a specific point.
    """
    letter_map = tree["letter_map"]
    reset_letter = letter_map.get(reset_branch_id, "?")

    # Steps to delete in the reset branch (from reset_step_num onwards)
    if reset_step_num > len(step_order):
        return {"error": f"Invalid step number: {reset_step_num}"}

    steps_to_delete = step_order[reset_step_num - 1:]  # This step and all after

    # Events to delete in reset branch
    events_in_reset_branch = db.events.count_documents({
        "workflow_run_id": workflow_run_id,
        "branch_id": reset_branch_id,
        "step_id": {"$in": steps_to_delete}
    })

    # Find all descendant branches
    def get_descendants(branch_id: str) -> List[str]:
        descendants = []
        for branch in tree["branches"]:
            if branch["branch_id"] == branch_id:
                continue
            lineage = [e.get("branch_id") for e in branch.get("lineage", [])]
            if branch_id in lineage:
                # Check if the cutoff is at or after our reset point
                for entry in branch.get("lineage", []):
                    if entry.get("branch_id") == branch_id:
                        cutoff_event_id = entry.get("cutoff_event_id")
                        if cutoff_event_id:
                            cutoff_event = db.events.find_one({"event_id": cutoff_event_id})
                            if cutoff_event:
                                cutoff_step = get_step_number(cutoff_event.get("step_id", ""), step_order)
                                if cutoff_step >= reset_step_num:
                                    descendants.append(branch["branch_id"])
                                    # Recursively get descendants of this branch
                                    descendants.extend(get_descendants(branch["branch_id"]))
                        break
        return descendants

    descendant_branches = get_descendants(reset_branch_id)

    # Count events in descendant branches
    descendant_events = 0
    for desc_id in descendant_branches:
        descendant_events += db.events.count_documents({
            "workflow_run_id": workflow_run_id,
            "branch_id": desc_id
        })

    # Token records
    tokens_in_reset = db.tokens.count_documents({
        "workflow_run_id": workflow_run_id,
        "step_id": {"$in": steps_to_delete}
    })

    return {
        "reset_point": f"{reset_letter}{reset_step_num}",
        "reset_branch_id": reset_branch_id,
        "steps_to_delete": steps_to_delete,
        "events_in_reset_branch": events_in_reset_branch,
        "descendant_branches": descendant_branches,
        "descendant_branch_letters": [letter_map.get(b, "?") for b in descendant_branches],
        "descendant_events": descendant_events,
        "total_events": events_in_reset_branch + descendant_events,
        "tokens_to_delete": tokens_in_reset
    }


def cleanup_dangling_data(db, workflow_run_id: str) -> Dict[str, int]:
    """
    Clean up any dangling data after a reset.

    Returns counts of cleaned up items.
    """
    cleaned = {}

    # Get all valid branch IDs for this workflow
    valid_branches = set()
    for branch in db.branches.find({"workflow_run_id": workflow_run_id}):
        valid_branches.add(branch["branch_id"])

    # 1. Find events with invalid branch IDs
    orphan_events = db.events.count_documents({
        "workflow_run_id": workflow_run_id,
        "branch_id": {"$nin": list(valid_branches)}
    })
    if orphan_events > 0:
        result = db.events.delete_many({
            "workflow_run_id": workflow_run_id,
            "branch_id": {"$nin": list(valid_branches)}
        })
        cleaned["orphan_events"] = result.deleted_count

    # 2. Find branches with invalid lineage references
    all_branches = list(db.branches.find({"workflow_run_id": workflow_run_id}))
    invalid_branches = []
    for branch in all_branches:
        lineage = branch.get("lineage", [])
        for entry in lineage[:-1]:  # Check all except self (last entry)
            ref_branch_id = entry.get("branch_id")
            if ref_branch_id and ref_branch_id not in valid_branches:
                invalid_branches.append(branch["branch_id"])
                break

    if invalid_branches:
        # Delete these branches and their events
        for branch_id in invalid_branches:
            db.events.delete_many({"workflow_run_id": workflow_run_id, "branch_id": branch_id})
            db.branches.delete_one({"branch_id": branch_id})
        cleaned["invalid_branches"] = len(invalid_branches)

    # 3. Find token records for non-existent steps
    # Get all valid step IDs from events
    valid_steps = set()
    for event in db.events.find({"workflow_run_id": workflow_run_id}, {"step_id": 1}):
        step_id = event.get("step_id")
        if step_id:
            valid_steps.add(step_id)

    if valid_steps:
        orphan_tokens = db.tokens.delete_many({
            "workflow_run_id": workflow_run_id,
            "step_id": {"$nin": list(valid_steps)}
        })
        if orphan_tokens.deleted_count > 0:
            cleaned["orphan_tokens"] = orphan_tokens.deleted_count

    return cleaned


def execute_reset(
    db,
    workflow_run_id: str,
    affected: Dict[str, Any],
    step_order: List[str],
    step_short_names: List[str]
) -> Dict[str, Any]:
    """Execute the reset operation."""
    steps_to_delete = affected["steps_to_delete"]
    reset_branch_id = affected["reset_branch_id"]
    descendant_branches = affected["descendant_branches"]

    print("\n" + "=" * 70)
    print("EXECUTING RESET")
    print("=" * 70)

    total_events_deleted = 0
    total_tokens_deleted = 0

    # 1. Delete events in reset branch for target steps
    for step_id in steps_to_delete:
        result = db.events.delete_many({
            "workflow_run_id": workflow_run_id,
            "branch_id": reset_branch_id,
            "step_id": step_id
        })
        if result.deleted_count > 0:
            print(f"  Deleted {result.deleted_count} events from {step_id}")
            total_events_deleted += result.deleted_count

    # 2. Delete all events in descendant branches
    for desc_id in descendant_branches:
        result = db.events.delete_many({
            "workflow_run_id": workflow_run_id,
            "branch_id": desc_id
        })
        if result.deleted_count > 0:
            print(f"  Deleted {result.deleted_count} events from descendant branch")
            total_events_deleted += result.deleted_count

    # 3. Delete descendant branches
    for desc_id in descendant_branches:
        db.branches.delete_one({"branch_id": desc_id})
        print(f"  Deleted branch {desc_id}")

    # 4. Delete token records for deleted steps
    for step_id in steps_to_delete:
        result = db.tokens.delete_many({
            "workflow_run_id": workflow_run_id,
            "step_id": step_id
        })
        total_tokens_deleted += result.deleted_count

    if total_tokens_deleted > 0:
        print(f"  Deleted {total_tokens_deleted} token records")

    # 5. Update workflow status - set to the step BEFORE the reset point
    reset_step_num = get_step_number(steps_to_delete[0], step_order)
    if reset_step_num > 1:
        previous_step_num = reset_step_num - 1
        previous_step_id = step_order[previous_step_num - 1]
        previous_step_name = step_short_names[previous_step_num - 1] if previous_step_num <= len(step_short_names) else previous_step_id
        db.workflow_runs.update_one(
            {"workflow_run_id": workflow_run_id},
            {
                "$set": {
                    "status": "running",
                    "current_step": previous_step_id,
                    "current_step_name": f"Step {previous_step_num}: {previous_step_name.replace('_', ' ').title()}",
                    "current_module": None,
                    "updated_at": datetime.utcnow()
                },
                "$unset": {
                    "completed_at": ""  # Clear completed timestamp if it was set
                }
            }
        )
        print(f"  Set current step to {previous_step_num}: {previous_step_id}")
        print("  Set status to 'running'")
    else:
        # Resetting from step 1 - workflow goes back to created state
        db.workflow_runs.update_one(
            {"workflow_run_id": workflow_run_id},
            {
                "$set": {
                    "status": "created",
                    "current_step": None,
                    "current_step_name": None,
                    "current_module": None,
                    "updated_at": datetime.utcnow()
                },
                "$unset": {
                    "completed_at": ""  # Clear completed timestamp if it was set
                }
            }
        )
        print("  Reset workflow to initial 'created' state")

    # 6. Ensure current branch is set correctly
    workflow = db.workflow_runs.find_one({"workflow_run_id": workflow_run_id})
    current_branch = workflow.get("current_branch_id")
    if current_branch in descendant_branches:
        # Switch to reset branch
        db.workflow_runs.update_one(
            {"workflow_run_id": workflow_run_id},
            {"$set": {"current_branch_id": reset_branch_id}}
        )
        print(f"  Switched current branch to {reset_branch_id}")

    # 7. Clean up any dangling data
    dangling_cleaned = cleanup_dangling_data(db, workflow_run_id)
    if dangling_cleaned:
        print(f"  Cleaned up dangling data: {dangling_cleaned}")

    print("\n" + "=" * 70)
    print(f"RESET COMPLETE - Deleted {total_events_deleted} events, {len(descendant_branches)} branches")
    print("=" * 70)

    return {
        "events_deleted": total_events_deleted,
        "branches_deleted": len(descendant_branches),
        "tokens_deleted": total_tokens_deleted
    }


def print_step_selection(tree: Dict[str, Any], step_short_names: List[str]):
    """Print steps for module mode selection."""
    print("\n" + "=" * 70)
    print("SELECT A STEP (Module Mode)")
    print("=" * 70)

    for branch in tree["branches"]:
        letter = branch["letter"]
        is_current = branch["is_current"]
        current_marker = " (CURRENT)" if is_current else ""

        # Print branch header
        if branch["parent_letter"]:
            print(f"\nBranch {letter.upper()} (from {branch['parent_letter']}{branch['parent_step']}){current_marker}:")
        else:
            print(f"\nBranch {letter.upper()} (root){current_marker}:")

        for step in branch["steps"]:
            step_num = step["step_num"]
            step_name = step_short_names[step_num - 1] if step_num <= len(step_short_names) else step["step_id"]
            event_count = step["event_count"]

            code = f"{letter}{step_num}"
            step_display = f"{step_name}".ljust(18)
            dots = "." * (20 - len(step_display))
            print(f"    {code}: {step_display}{dots} [{event_count} events]")

    print("\n" + "-" * 70)
    print("Enter step (e.g., 'a1' or 'b3') to see modules, or 'q' to quit:")


def print_modules(modules: List[Dict[str, Any]], step_code: str, step_name: str):
    """Print modules in a step for selection."""
    print("\n" + "=" * 70)
    print(f"MODULES IN STEP {step_code.upper()}: {step_name}")
    print("=" * 70)

    for i, mod in enumerate(modules):
        idx = i + 1  # 1-indexed for user display
        name = mod["name"]
        module_id = mod["module_id"]

        # Show name and module_id if different
        if name != module_id:
            print(f"    {idx:2d}. {name} ({module_id})")
        else:
            print(f"    {idx:2d}. {name}")

    print("\n" + "-" * 70)
    print("Enter module number to reset from, 'b' to go back, or 'q' to quit:")


def get_affected_items_module(
    db,
    workflow_run_id: str,
    reset_branch_id: str,
    reset_step_num: int,
    reset_module_index: int,
    reset_module_name: str,
    modules: List[Dict[str, Any]],
    tree: Dict[str, Any],
    step_order: List[str]
) -> Dict[str, Any]:
    """
    Calculate what will be deleted if we reset from a specific module.
    """
    letter_map = tree["letter_map"]
    reset_letter = letter_map.get(reset_branch_id, "?")

    reset_step_id = step_order[reset_step_num - 1]

    # Steps after the reset step (all modules deleted)
    steps_after = step_order[reset_step_num:]  # Steps after current

    # Modules to delete in current step (from reset_module_index onwards)
    modules_to_delete = [m["name"] for m in modules[reset_module_index:]]

    # Count events in reset step for modules to delete
    events_in_reset_step = 0
    for module_name in modules_to_delete:
        count = db.events.count_documents({
            "workflow_run_id": workflow_run_id,
            "branch_id": reset_branch_id,
            "step_id": reset_step_id,
            "module_name": module_name
        })
        events_in_reset_step += count

    # Count events in steps after reset step
    events_in_later_steps = 0
    if steps_after:
        events_in_later_steps = db.events.count_documents({
            "workflow_run_id": workflow_run_id,
            "branch_id": reset_branch_id,
            "step_id": {"$in": steps_after}
        })

    # Find all descendant branches (same logic as step mode)
    def get_descendants(branch_id: str) -> List[str]:
        descendants = []
        for branch in tree["branches"]:
            if branch["branch_id"] == branch_id:
                continue
            lineage = [e.get("branch_id") for e in branch.get("lineage", [])]
            if branch_id in lineage:
                for entry in branch.get("lineage", []):
                    if entry.get("branch_id") == branch_id:
                        cutoff_event_id = entry.get("cutoff_event_id")
                        if cutoff_event_id:
                            cutoff_event = db.events.find_one({"event_id": cutoff_event_id})
                            if cutoff_event:
                                cutoff_step = get_step_number(cutoff_event.get("step_id", ""), step_order)
                                if cutoff_step >= reset_step_num:
                                    descendants.append(branch["branch_id"])
                                    descendants.extend(get_descendants(branch["branch_id"]))
                        break
        return descendants

    descendant_branches = get_descendants(reset_branch_id)

    # Count events in descendant branches
    descendant_events = 0
    for desc_id in descendant_branches:
        descendant_events += db.events.count_documents({
            "workflow_run_id": workflow_run_id,
            "branch_id": desc_id
        })

    # Token records for reset step and later steps
    tokens_to_delete = db.tokens.count_documents({
        "workflow_run_id": workflow_run_id,
        "step_id": {"$in": [reset_step_id] + steps_after}
    })

    return {
        "reset_point": f"{reset_letter}{reset_step_num}.{reset_module_index + 1}",
        "reset_branch_id": reset_branch_id,
        "reset_step_id": reset_step_id,
        "reset_step_num": reset_step_num,
        "reset_module_index": reset_module_index,
        "reset_module_name": reset_module_name,
        "modules_to_delete": modules_to_delete,
        "steps_after": steps_after,
        "events_in_reset_step": events_in_reset_step,
        "events_in_later_steps": events_in_later_steps,
        "descendant_branches": descendant_branches,
        "descendant_branch_letters": [letter_map.get(b, "?") for b in descendant_branches],
        "descendant_events": descendant_events,
        "total_events": events_in_reset_step + events_in_later_steps + descendant_events,
        "tokens_to_delete": tokens_to_delete
    }


def execute_reset_module(
    db,
    workflow_run_id: str,
    affected: Dict[str, Any],
    step_order: List[str],
    step_short_names: List[str],
    modules: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """Execute the module-level reset operation."""
    reset_branch_id = affected["reset_branch_id"]
    reset_step_id = affected["reset_step_id"]
    reset_step_num = affected["reset_step_num"]
    reset_module_index = affected["reset_module_index"]
    modules_to_delete = affected["modules_to_delete"]
    steps_after = affected["steps_after"]
    descendant_branches = affected["descendant_branches"]

    print("\n" + "=" * 70)
    print("EXECUTING MODULE RESET")
    print("=" * 70)

    total_events_deleted = 0
    total_tokens_deleted = 0

    # 1. Delete events for modules to delete in reset step
    for module_name in modules_to_delete:
        result = db.events.delete_many({
            "workflow_run_id": workflow_run_id,
            "branch_id": reset_branch_id,
            "step_id": reset_step_id,
            "module_name": module_name
        })
        if result.deleted_count > 0:
            print(f"  Deleted {result.deleted_count} events from module {module_name}")
            total_events_deleted += result.deleted_count

    # 2. Delete all events in steps after reset step
    for step_id in steps_after:
        result = db.events.delete_many({
            "workflow_run_id": workflow_run_id,
            "branch_id": reset_branch_id,
            "step_id": step_id
        })
        if result.deleted_count > 0:
            print(f"  Deleted {result.deleted_count} events from step {step_id}")
            total_events_deleted += result.deleted_count

    # 3. Delete all events in descendant branches
    for desc_id in descendant_branches:
        result = db.events.delete_many({
            "workflow_run_id": workflow_run_id,
            "branch_id": desc_id
        })
        if result.deleted_count > 0:
            print(f"  Deleted {result.deleted_count} events from descendant branch")
            total_events_deleted += result.deleted_count

    # 4. Delete descendant branches
    for desc_id in descendant_branches:
        db.branches.delete_one({"branch_id": desc_id})
        print(f"  Deleted branch {desc_id}")

    # 5. Delete token records
    result = db.tokens.delete_many({
        "workflow_run_id": workflow_run_id,
        "step_id": {"$in": [reset_step_id] + steps_after}
    })
    total_tokens_deleted = result.deleted_count
    if total_tokens_deleted > 0:
        print(f"  Deleted {total_tokens_deleted} token records")

    # 5.5 Clean up orphan events (extra step_started, stale interactions from buggy resumes)
    # Find the last valid module_completed event for the module before reset point
    if reset_module_index > 0:
        previous_module_name = modules[reset_module_index - 1]["name"]
        last_valid_event = db.events.find_one(
            {
                "workflow_run_id": workflow_run_id,
                "branch_id": reset_branch_id,
                "step_id": reset_step_id,
                "module_name": previous_module_name,
                "event_type": "module_completed"
            },
            sort=[("event_id", -1)]
        )
        if last_valid_event:
            cutoff_event_id = last_valid_event["event_id"]
            # Delete all events after this cutoff
            result = db.events.delete_many({
                "workflow_run_id": workflow_run_id,
                "branch_id": reset_branch_id,
                "event_id": {"$gt": cutoff_event_id}
            })
            if result.deleted_count > 0:
                print(f"  Deleted {result.deleted_count} orphan events (stale step_started/interactions)")
                total_events_deleted += result.deleted_count

    # 6. Update workflow status - set to the module BEFORE the reset point
    step_name = step_short_names[reset_step_num - 1] if reset_step_num <= len(step_short_names) else reset_step_id

    if reset_module_index > 0:
        # Set to previous module in same step
        previous_module = modules[reset_module_index - 1]
        db.workflow_runs.update_one(
            {"workflow_run_id": workflow_run_id},
            {
                "$set": {
                    "status": "running",
                    "current_step": reset_step_id,
                    "current_step_name": f"Step {reset_step_num}: {step_name.replace('_', ' ').title()}",
                    "current_module": previous_module["name"],
                    "updated_at": datetime.utcnow()
                },
                "$unset": {
                    "completed_at": ""
                }
            }
        )
        print(f"  Set current step to {reset_step_num}: {reset_step_id}")
        print(f"  Set current module to: {previous_module['name']}")
    elif reset_step_num > 1:
        # First module in step - go back to previous step's last completed state
        previous_step_num = reset_step_num - 1
        previous_step_id = step_order[previous_step_num - 1]
        previous_step_name = step_short_names[previous_step_num - 1] if previous_step_num <= len(step_short_names) else previous_step_id
        db.workflow_runs.update_one(
            {"workflow_run_id": workflow_run_id},
            {
                "$set": {
                    "status": "running",
                    "current_step": previous_step_id,
                    "current_step_name": f"Step {previous_step_num}: {previous_step_name.replace('_', ' ').title()}",
                    "current_module": None,
                    "updated_at": datetime.utcnow()
                },
                "$unset": {
                    "completed_at": ""
                }
            }
        )
        print(f"  Set current step to {previous_step_num}: {previous_step_id}")
    else:
        # First module in first step - reset to created state
        db.workflow_runs.update_one(
            {"workflow_run_id": workflow_run_id},
            {
                "$set": {
                    "status": "created",
                    "current_step": None,
                    "current_step_name": None,
                    "current_module": None,
                    "updated_at": datetime.utcnow()
                },
                "$unset": {
                    "completed_at": ""
                }
            }
        )
        print("  Reset workflow to initial 'created' state")

    print("  Set status to 'running'")

    # 7. Ensure current branch is set correctly
    workflow = db.workflow_runs.find_one({"workflow_run_id": workflow_run_id})
    current_branch = workflow.get("current_branch_id")
    if current_branch in descendant_branches:
        db.workflow_runs.update_one(
            {"workflow_run_id": workflow_run_id},
            {"$set": {"current_branch_id": reset_branch_id}}
        )
        print(f"  Switched current branch to {reset_branch_id}")

    # 8. Clean up dangling data
    dangling_cleaned = cleanup_dangling_data(db, workflow_run_id)
    if dangling_cleaned:
        print(f"  Cleaned up dangling data: {dangling_cleaned}")

    print("\n" + "=" * 70)
    print(f"RESET COMPLETE - Deleted {total_events_deleted} events, {len(descendant_branches)} branches")
    print("=" * 70)

    return {
        "events_deleted": total_events_deleted,
        "branches_deleted": len(descendant_branches),
        "tokens_deleted": total_tokens_deleted
    }


# =============================================================================
# ORPHAN DETECTION AND CLEANUP
# =============================================================================

def detect_orphans(db, workflow_run_id: str, step_order: List[str]) -> Dict[str, Any]:
    """
    Detect all orphan items in a workflow.

    Returns dict with categorized orphans:
    - extra_step_started: step_started events beyond the first per step
    - stale_interactions: interaction_requested without matching response
    - orphan_module_started: module_started without module_completed (not current)
    - events_after_cutoff: events after the last valid module_completed
    - orphan_branches: branches with invalid parent references
    - unknown_step_events: events with step_id not in workflow definition
    """
    orphans = {
        "extra_step_started": [],
        "stale_interactions": [],
        "orphan_module_started": [],
        "events_after_cutoff": [],
        "orphan_branches": [],
        "unknown_step_events": []
    }

    # Get all events sorted
    events = list(db.events.find({"workflow_run_id": workflow_run_id}).sort("event_id", ASCENDING))

    if not events:
        return orphans

    # Get all branches
    branches = list(db.branches.find({"workflow_run_id": workflow_run_id}))
    branch_ids = {b["branch_id"] for b in branches}

    # 1. Detect extra step_started events (more than one per step per branch)
    step_started_by_step_branch = {}
    for e in events:
        if e.get("event_type") == "step_started":
            key = (e.get("step_id"), e.get("branch_id"))
            if key not in step_started_by_step_branch:
                step_started_by_step_branch[key] = []
            step_started_by_step_branch[key].append(e)

    for key, step_events in step_started_by_step_branch.items():
        if len(step_events) > 1:
            # First one is valid, rest are orphans
            for extra in step_events[1:]:
                orphans["extra_step_started"].append({
                    "event_id": extra["event_id"],
                    "step_id": extra.get("step_id"),
                    "branch_id": extra.get("branch_id"),
                    "event_type": "step_started"
                })

    # 2. Detect stale interactions (interaction_requested without response after it)
    # Build interaction pairs
    last_interaction_req = None
    for e in events:
        if e.get("event_type") == "interaction_requested":
            if last_interaction_req:
                # Previous request never got a response
                orphans["stale_interactions"].append({
                    "event_id": last_interaction_req["event_id"],
                    "module_name": last_interaction_req.get("module_name"),
                    "step_id": last_interaction_req.get("step_id"),
                    "event_type": "interaction_requested (no response)"
                })
            last_interaction_req = e
        elif e.get("event_type") == "interaction_response":
            last_interaction_req = None  # Matched

    # Check if last request is still pending (might be valid current state)
    # We'll mark it but note it might be valid
    if last_interaction_req:
        orphans["stale_interactions"].append({
            "event_id": last_interaction_req["event_id"],
            "module_name": last_interaction_req.get("module_name"),
            "step_id": last_interaction_req.get("step_id"),
            "event_type": "interaction_requested (pending - may be valid)"
        })

    # 3. Detect orphan module_started (started but never completed)
    module_started_map = {}  # key: (step_id, module_name, branch_id) -> event
    for e in events:
        if e.get("event_type") == "module_started":
            key = (e.get("step_id"), e.get("module_name"), e.get("branch_id"))
            module_started_map[key] = e
        elif e.get("event_type") in ["module_completed", "module_error"]:
            key = (e.get("step_id"), e.get("module_name"), e.get("branch_id"))
            if key in module_started_map:
                del module_started_map[key]

    # Remaining are orphans (except possibly the very last one which is current)
    for key, e in module_started_map.items():
        orphans["orphan_module_started"].append({
            "event_id": e["event_id"],
            "module_name": e.get("module_name"),
            "step_id": e.get("step_id"),
            "branch_id": e.get("branch_id"),
            "event_type": "module_started (never completed)"
        })

    # 4. Detect events after the last valid module_completed
    last_module_completed = None
    for e in reversed(events):
        if e.get("event_type") == "module_completed":
            last_module_completed = e
            break

    if last_module_completed:
        cutoff_id = last_module_completed["event_id"]
        for e in events:
            if e.get("event_id", "") > cutoff_id:
                # Skip workflow_completed which is valid
                if e.get("event_type") not in ["workflow_completed", "step_completed"]:
                    orphans["events_after_cutoff"].append({
                        "event_id": e["event_id"],
                        "event_type": e.get("event_type"),
                        "module_name": e.get("module_name"),
                        "step_id": e.get("step_id")
                    })

    # 5. Detect orphan branches (parent doesn't exist)
    for b in branches:
        parent_id = b.get("parent_branch_id")
        if parent_id and parent_id not in branch_ids:
            orphans["orphan_branches"].append({
                "branch_id": b["branch_id"],
                "parent_branch_id": parent_id,
                "reason": "parent branch does not exist"
            })

    # 6. Detect events with unknown step_id
    step_set = set(step_order)
    for e in events:
        step_id = e.get("step_id")
        if step_id and step_id not in step_set:
            orphans["unknown_step_events"].append({
                "event_id": e["event_id"],
                "event_type": e.get("event_type"),
                "step_id": step_id,
                "module_name": e.get("module_name")
            })

    return orphans


def display_orphans(orphans: Dict[str, Any]) -> None:
    """Display orphans in a categorized format."""

    print("\n" + "=" * 70)
    print("ORPHAN ANALYSIS")
    print("=" * 70)

    total = sum(len(v) for v in orphans.values())
    if total == 0:
        print("\n  No orphans detected. Workflow is clean.")
        return

    print(f"\n  Total orphan items found: {total}")

    # Category 1: Extra step_started
    items = orphans["extra_step_started"]
    print(f"\n[1] EXTRA STEP_STARTED EVENTS ({len(items)})")
    print("    These are duplicate step_started events for the same step.")
    print("    Usually caused by buggy resume cycles.")
    if items:
        for item in items[:10]:  # Show first 10
            print(f"      - {item['event_id'][:30]}...  step={item['step_id']}")
        if len(items) > 10:
            print(f"      ... and {len(items) - 10} more")
    else:
        print("      (none)")

    # Category 2: Stale interactions
    items = orphans["stale_interactions"]
    print(f"\n[2] STALE INTERACTION EVENTS ({len(items)})")
    print("    Interaction requests without matching responses.")
    print("    Last one might be valid (current pending interaction).")
    if items:
        for item in items[:10]:
            print(f"      - {item['event_id'][:30]}...  module={item.get('module_name', 'N/A')}")
        if len(items) > 10:
            print(f"      ... and {len(items) - 10} more")
    else:
        print("      (none)")

    # Category 3: Orphan module_started
    items = orphans["orphan_module_started"]
    print(f"\n[3] ORPHAN MODULE_STARTED ({len(items)})")
    print("    Modules that started but never completed or errored.")
    print("    Last one might be valid (current in-progress module).")
    if items:
        for item in items[:10]:
            print(f"      - {item['event_id'][:30]}...  module={item.get('module_name', 'N/A')}")
        if len(items) > 10:
            print(f"      ... and {len(items) - 10} more")
    else:
        print("      (none)")

    # Category 4: Events after cutoff
    items = orphans["events_after_cutoff"]
    print(f"\n[4] EVENTS AFTER LAST MODULE_COMPLETED ({len(items)})")
    print("    Events that occurred after the last successful module completion.")
    print("    These are typically from interrupted/buggy runs.")
    if items:
        for item in items[:10]:
            print(f"      - {item['event_id'][:30]}...  type={item['event_type']}  module={item.get('module_name', 'N/A')}")
        if len(items) > 10:
            print(f"      ... and {len(items) - 10} more")
    else:
        print("      (none)")

    # Category 5: Orphan branches
    items = orphans["orphan_branches"]
    print(f"\n[5] ORPHAN BRANCHES ({len(items)})")
    print("    Branches whose parent branch no longer exists.")
    if items:
        for item in items[:10]:
            print(f"      - {item['branch_id'][:30]}...  parent={item['parent_branch_id'][:20]}...")
        if len(items) > 10:
            print(f"      ... and {len(items) - 10} more")
    else:
        print("      (none)")

    # Category 6: Unknown step events
    items = orphans["unknown_step_events"]
    print(f"\n[6] EVENTS WITH UNKNOWN STEP_ID ({len(items)})")
    print("    Events referencing steps not in current workflow definition.")
    print("    May be from old workflow versions.")
    if items:
        for item in items[:10]:
            print(f"      - {item['event_id'][:30]}...  step={item['step_id']}  type={item['event_type']}")
        if len(items) > 10:
            print(f"      ... and {len(items) - 10} more")
    else:
        print("      (none)")

    print("\n" + "-" * 70)


def delete_orphan_category(db, workflow_run_id: str, orphans: Dict[str, Any], category: str) -> int:
    """Delete orphans of a specific category. Returns count deleted."""

    items = orphans.get(category, [])
    if not items:
        return 0

    deleted = 0

    if category == "orphan_branches":
        # Delete branches
        for item in items:
            result = db.branches.delete_one({"branch_id": item["branch_id"]})
            deleted += result.deleted_count
            # Also delete events on this branch
            db.events.delete_many({
                "workflow_run_id": workflow_run_id,
                "branch_id": item["branch_id"]
            })
    else:
        # Delete events by event_id
        event_ids = [item["event_id"] for item in items]
        result = db.events.delete_many({
            "workflow_run_id": workflow_run_id,
            "event_id": {"$in": event_ids}
        })
        deleted = result.deleted_count

    return deleted


def display_category_items(items: List[Dict[str, Any]], category: str, is_branch: bool = False) -> None:
    """Display all items in a category with numbered indices."""
    print(f"\n{'=' * 70}")
    print(f"CATEGORY: {category.upper()}")
    print(f"{'=' * 70}")
    print(f"\nTotal items: {len(items)}\n")

    for i, item in enumerate(items, 1):
        if is_branch:
            # Orphan branch
            print(f"  [{i:3d}] Branch: {item['branch_id']}")
            print(f"        Parent: {item.get('parent_branch_id', 'N/A')}")
            print(f"        Reason: {item.get('reason', 'unknown')}")
        else:
            # Event
            print(f"  [{i:3d}] {item['event_id']}")
            print(f"        Type: {item.get('event_type', 'N/A')}")
            if item.get('step_id'):
                print(f"        Step: {item['step_id']}")
            if item.get('module_name'):
                print(f"        Module: {item['module_name']}")
            if item.get('branch_id'):
                print(f"        Branch: {item['branch_id'][:30]}...")
        print()


def parse_selection(selection: str, max_val: int) -> List[int]:
    """
    Parse user selection into list of indices.
    Supports: "1", "1,3,5", "1-5", "1,3-5,7", "all"
    Returns 1-based indices.
    """
    if selection.lower() == 'all':
        return list(range(1, max_val + 1))

    indices = []
    parts = selection.replace(' ', '').split(',')

    for part in parts:
        if '-' in part:
            # Range like "1-5"
            try:
                start, end = part.split('-')
                start, end = int(start), int(end)
                if 1 <= start <= end <= max_val:
                    indices.extend(range(start, end + 1))
            except ValueError:
                pass
        else:
            # Single number
            try:
                num = int(part)
                if 1 <= num <= max_val:
                    indices.append(num)
            except ValueError:
                pass

    return sorted(set(indices))


def delete_selected_items(db, workflow_run_id: str, items: List[Dict[str, Any]], indices: List[int], is_branch: bool = False) -> int:
    """Delete specific items by their indices (1-based). Returns count deleted."""
    deleted = 0

    for idx in indices:
        if idx < 1 or idx > len(items):
            continue

        item = items[idx - 1]

        if is_branch:
            result = db.branches.delete_one({"branch_id": item["branch_id"]})
            deleted += result.deleted_count
            # Also delete events on this branch
            db.events.delete_many({
                "workflow_run_id": workflow_run_id,
                "branch_id": item["branch_id"]
            })
        else:
            result = db.events.delete_one({
                "workflow_run_id": workflow_run_id,
                "event_id": item["event_id"]
            })
            deleted += result.deleted_count

    return deleted


def run_orphan_mode(db, workflow_run_id: str, step_order: List[str]) -> None:
    """Run the interactive orphan detection and cleanup mode."""

    category_map = {
        "1": "extra_step_started",
        "2": "stale_interactions",
        "3": "orphan_module_started",
        "4": "events_after_cutoff",
        "5": "orphan_branches",
        "6": "unknown_step_events"
    }

    category_names = {
        "extra_step_started": "Extra step_started events",
        "stale_interactions": "Stale interaction events",
        "orphan_module_started": "Orphan module_started events",
        "events_after_cutoff": "Events after last module_completed",
        "orphan_branches": "Orphan branches",
        "unknown_step_events": "Events with unknown step_id"
    }

    while True:
        # Detect orphans fresh each loop
        orphans = detect_orphans(db, workflow_run_id, step_order)
        display_orphans(orphans)

        total = sum(len(v) for v in orphans.values())
        if total == 0:
            print("\nNo orphans to clean up.")
            break

        print("\nOptions:")
        print("  1-6: View and manage specific category")
        print("  a  : Delete ALL orphans")
        print("  r  : Refresh/rescan")
        print("  q  : Quit")

        try:
            choice = input("\n> ").strip().lower()
        except (KeyboardInterrupt, EOFError):
            print("\nExiting...")
            break

        if choice == 'q':
            print("Exiting...")
            break
        elif choice == 'r':
            continue
        elif choice == 'a':
            # Confirm before deleting all
            confirm = input(f"\nDelete ALL {total} orphan items? Type 'yes' to confirm: ").strip().lower()
            if confirm == 'yes':
                total_deleted = 0
                for cat_key in category_map.values():
                    count = delete_orphan_category(db, workflow_run_id, orphans, cat_key)
                    if count > 0:
                        print(f"  Deleted {count} items from {category_names[cat_key]}")
                        total_deleted += count
                print(f"\nTotal deleted: {total_deleted}")
            else:
                print("Cancelled.")
        elif choice in category_map:
            cat_key = category_map[choice]
            items = orphans.get(cat_key, [])
            if not items:
                print(f"\nNo items in category {choice}.")
                continue

            # Enter category sub-menu
            is_branch = (cat_key == "orphan_branches")

            while True:
                display_category_items(items, category_names[cat_key], is_branch)

                print("Options:")
                print("  <numbers> : Select items to delete (e.g., '1', '1,3,5', '1-5', 'all')")
                print("  b         : Back to main menu")
                print("  q         : Quit")

                try:
                    sub_choice = input("\n> ").strip().lower()
                except (KeyboardInterrupt, EOFError):
                    print("\nExiting...")
                    return

                if sub_choice == 'q':
                    print("Exiting...")
                    return
                elif sub_choice == 'b':
                    break
                else:
                    # Parse selection
                    indices = parse_selection(sub_choice, len(items))
                    if not indices:
                        print("Invalid selection. Use numbers like '1', '1,3,5', '1-5', or 'all'.")
                        continue

                    # Show what will be deleted
                    print(f"\nSelected {len(indices)} item(s) to delete:")
                    for idx in indices[:10]:  # Show first 10
                        item = items[idx - 1]
                        if is_branch:
                            print(f"  [{idx}] Branch: {item['branch_id'][:40]}...")
                        else:
                            print(f"  [{idx}] {item['event_id'][:40]}... ({item.get('event_type', 'N/A')})")
                    if len(indices) > 10:
                        print(f"  ... and {len(indices) - 10} more")

                    confirm = input(f"\nDelete these {len(indices)} item(s)? Type 'yes' to confirm: ").strip().lower()
                    if confirm == 'yes':
                        count = delete_selected_items(db, workflow_run_id, items, indices, is_branch)
                        print(f"Deleted {count} item(s).")
                        # Refresh items for this category
                        orphans = detect_orphans(db, workflow_run_id, step_order)
                        items = orphans.get(cat_key, [])
                        if not items:
                            print("\nCategory is now empty.")
                            break
                    else:
                        print("Cancelled.")
        else:
            print("Invalid option. Enter 1-6, 'a', 'r', or 'q'.")


def list_and_select_workflow(db, limit: int = 10) -> Optional[Dict[str, Any]]:
    """
    Show list of recent workflows and let user select one.

    Returns selected workflow or None if cancelled.
    """
    print("\n" + "=" * 80)
    print("RECENT WORKFLOWS")
    print("=" * 80)

    workflows = list(db.workflow_runs.find().sort("updated_at", DESCENDING).limit(limit))

    if not workflows:
        print("\nNo workflows found in database.")
        return None

    # Display workflows with index
    for i, wf in enumerate(workflows, 1):
        status = wf.get('status', 'unknown')
        project_name = wf.get('project_name', 'N/A')
        template = wf.get('workflow_name', wf.get('workflow_template_name', 'N/A'))
        updated = wf.get('updated_at')
        if updated:
            if hasattr(updated, 'strftime'):
                updated_str = updated.strftime('%Y-%m-%d %H:%M')
            else:
                updated_str = str(updated)[:16]
        else:
            updated_str = 'N/A'
        workflow_run_id = wf.get('workflow_run_id', 'N/A')

        # Truncate long project names
        if len(project_name) > 40:
            project_name = "..." + project_name[-37:]

        print(f"  [{i:2d}] {status:12s} | {template:25s} | {updated_str} | {project_name}")

    print("\n" + "-" * 80)
    print("Enter number to select workflow, or 'q' to quit:")

    while True:
        try:
            user_input = input("> ").strip().lower()
        except (KeyboardInterrupt, EOFError):
            print("\nCancelled.")
            return None

        if user_input == 'q' or user_input == 'quit':
            return None

        try:
            idx = int(user_input)
            if 1 <= idx <= len(workflows):
                return workflows[idx - 1]
            else:
                print(f"Invalid number. Enter 1-{len(workflows)} or 'q' to quit.")
        except ValueError:
            print("Invalid input. Enter a number or 'q' to quit.")


def main():
    # Parse arguments
    parser = argparse.ArgumentParser(
        description="Reset a workflow to a specific step or module, or detect/cleanup orphan data",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # List mode - show recent workflows and pick one
  python scripts/2025_12_20_reset_workflow_to_step.py workflow_db --list

  # Step mode (default) - reset to a specific step
  python scripts/2025_12_20_reset_workflow_to_step.py workflow_db --project-name "D:\\openai\\test\\test53"

  # Module mode - reset to a specific module within a step
  python scripts/2025_12_20_reset_workflow_to_step.py workflow_db --project-name "test53" --mode module

  # Orphan mode - detect and cleanup orphan events/branches
  python scripts/2025_12_20_reset_workflow_to_step.py workflow_db --list --mode orphan
        """
    )
    parser.add_argument("db_name", help="Database name (e.g., workflow_db)")
    parser.add_argument("--project-name", dest="project_name",
                       help="Project name to find workflow (matches project_name field in DB)")
    parser.add_argument("--list", action="store_true",
                       help="Show list of recent workflows to select from")
    parser.add_argument("--mode", choices=["step", "module", "orphan"], default="step",
                       help="Mode: 'step' (default), 'module', or 'orphan'")

    args = parser.parse_args()

    db_name = args.db_name
    mode = args.mode

    # Connect to database
    client = MongoClient("mongodb://localhost:27017")
    db = client[db_name]

    print(f"\nConnected to database: {db_name}")
    print(f"Mode: {mode}")

    # Find workflow - either by list selection or by project_name
    workflow = None

    if args.list or not args.project_name:
        # Show list and let user select
        workflow = list_and_select_workflow(db)
        if not workflow:
            print("No workflow selected.")
            client.close()
            sys.exit(0)
    else:
        # Find by project_name
        project_name = args.project_name
        print(f"Project name: {project_name}")

        # Search by project_name field
        workflow = db.workflow_runs.find_one(
            {"project_name": project_name},
            sort=[("updated_at", DESCENDING)]
        )

        if not workflow:
            print(f"\nError: No workflow found with project_name: {project_name}")
            print("\nShowing recent workflows instead...")
            workflow = list_and_select_workflow(db)
            if not workflow:
                print("No workflow selected.")
                client.close()
                sys.exit(0)

    workflow_run_id = workflow["workflow_run_id"]
    workflow_status = workflow.get("status", "unknown")
    workflow_project_name = workflow.get("project_name", "N/A")
    version_id = workflow.get("current_version_id")

    print(f"\nSelected workflow: {workflow_run_id}")
    print(f"Project name: {workflow_project_name}")
    print(f"Status: {workflow_status}")
    print(f"Version: {version_id}")

    if workflow_status in ["completed", "error"]:
        print(f"\nNote: This workflow has status '{workflow_status}'. Reset will change status to 'running'.")

    # Load steps from workflow version in database
    step_order, step_short_names, step_data_list = load_workflow_steps_from_db(db, version_id)

    if not step_order:
        print("\nError: Could not load steps from workflow version")
        print(f"Version ID: {version_id}")
        client.close()
        sys.exit(1)

    print(f"Loaded {len(step_order)} steps from workflow")

    # Build branch tree
    tree = get_branch_tree(db, workflow_run_id, step_order, step_short_names)

    if mode == "step":
        # Step mode - original behavior
        print_branch_tree(tree, step_short_names)
        run_step_mode(db, workflow_run_id, tree, step_order, step_short_names)
    elif mode == "module":
        # Module mode
        run_module_mode(db, workflow_run_id, tree, step_order, step_short_names, step_data_list)
    elif mode == "orphan":
        # Orphan detection and cleanup mode
        run_orphan_mode(db, workflow_run_id, step_order)

    client.close()


def run_step_mode(db, workflow_run_id: str, tree: Dict[str, Any], step_order: List[str], step_short_names: List[str]):
    """Run the interactive step mode."""

    # Interactive loop
    while True:
        try:
            user_input = input("\n> ").strip().lower()
        except (KeyboardInterrupt, EOFError):
            print("\nExiting...")
            break

        if user_input == 'q' or user_input == 'quit':
            print("Exiting...")
            break

        # Parse reset point
        parsed = parse_reset_point(user_input, tree)
        if not parsed:
            print(f"Invalid reset point: '{user_input}'")
            print("Enter a valid point like 'a3' or 'b5', or 'q' to quit")
            continue

        branch_id, step_num, branch_letter = parsed

        # Validate step number
        if step_num < 1 or step_num > len(step_order):
            print(f"Invalid step number: {step_num}. Valid range is 1-{len(step_order)}")
            continue

        # Calculate what will be affected
        affected = get_affected_items(db, workflow_run_id, branch_id, step_num, tree, step_order)

        if "error" in affected:
            print(f"Error: {affected['error']}")
            continue

        print(f"\n" + "-" * 50)
        print(f"RESET PREVIEW: {affected['reset_point']}")
        print("-" * 50)
        print(f"Steps to reset: {', '.join([f'{get_step_number(s, step_order)}:{s}' for s in affected['steps_to_delete']])}")
        print(f"Events in this branch: {affected['events_in_reset_branch']}")

        if affected['descendant_branches']:
            print(f"Child branches to delete: {', '.join([l.upper() for l in affected['descendant_branch_letters']])}")
            print(f"Events in child branches: {affected['descendant_events']}")

        print(f"Total events to delete: {affected['total_events']}")
        print(f"Token records to delete: {affected['tokens_to_delete']}")

        # Confirm
        print("\nType 'yes' to confirm reset, or anything else to cancel:")
        try:
            confirm = input("> ").strip().lower()
        except (KeyboardInterrupt, EOFError):
            print("\nCancelled.")
            continue

        if confirm == 'yes':
            execute_reset(db, workflow_run_id, affected, step_order, step_short_names)
            # Refresh tree
            tree = get_branch_tree(db, workflow_run_id, step_order, step_short_names)
            print_branch_tree(tree, step_short_names)
        else:
            print("Reset cancelled.")


def run_module_mode(
    db,
    workflow_run_id: str,
    tree: Dict[str, Any],
    step_order: List[str],
    step_short_names: List[str],
    step_data_list: List[Dict[str, Any]]
):
    """Run the interactive module mode."""
    selected_step = None
    selected_step_num = None
    selected_branch_id = None
    selected_branch_letter = None
    modules = None

    while True:
        if selected_step is None:
            # Step selection phase
            print_step_selection(tree, step_short_names)
            try:
                user_input = input("\n> ").strip().lower()
            except (KeyboardInterrupt, EOFError):
                print("\nExiting...")
                break

            if user_input == 'q' or user_input == 'quit':
                print("Exiting...")
                break

            # Parse step selection
            parsed = parse_reset_point(user_input, tree)
            if not parsed:
                print(f"Invalid step: '{user_input}'")
                print("Enter a valid step like 'a1' or 'b3', or 'q' to quit")
                continue

            branch_id, step_num, branch_letter = parsed

            # Validate step number
            if step_num < 1 or step_num > len(step_order):
                print(f"Invalid step number: {step_num}. Valid range is 1-{len(step_order)}")
                continue

            # Load modules for this step
            step_data = step_data_list[step_num - 1] if step_num <= len(step_data_list) else None
            if not step_data:
                print(f"Cannot load modules: step {step_num} has no step data")
                continue

            modules = load_modules_from_step_data(step_data)
            if not modules:
                print(f"No modules found in step {step_num}")
                continue

            selected_step = step_order[step_num - 1]
            selected_step_num = step_num
            selected_branch_id = branch_id
            selected_branch_letter = branch_letter

            # Show modules
            step_code = f"{branch_letter}{step_num}"
            step_name = step_short_names[step_num - 1] if step_num <= len(step_short_names) else selected_step
            print_modules(modules, step_code, step_name)

        else:
            # Module selection phase
            try:
                user_input = input("\n> ").strip().lower()
            except (KeyboardInterrupt, EOFError):
                print("\nExiting...")
                break

            if user_input == 'q' or user_input == 'quit':
                print("Exiting...")
                break

            if user_input == 'b' or user_input == 'back':
                # Go back to step selection
                selected_step = None
                selected_step_num = None
                selected_branch_id = None
                selected_branch_letter = None
                modules = None
                continue

            # Parse module number
            try:
                module_num = int(user_input)
            except ValueError:
                print(f"Invalid module number: '{user_input}'")
                print("Enter a module number, 'b' to go back, or 'q' to quit")
                continue

            if module_num < 1 or module_num > len(modules):
                print(f"Invalid module number: {module_num}. Valid range is 1-{len(modules)}")
                continue

            module_index = module_num - 1
            module_name = modules[module_index]["name"]

            # Calculate affected items
            affected = get_affected_items_module(
                db,
                workflow_run_id,
                selected_branch_id,
                selected_step_num,
                module_index,
                module_name,
                modules,
                tree,
                step_order
            )

            # Show preview
            print(f"\n" + "-" * 50)
            print(f"RESET PREVIEW: {affected['reset_point']} ({module_name})")
            print("-" * 50)
            print(f"Modules to reset in current step: {', '.join(affected['modules_to_delete'])}")
            print(f"Events in reset step: {affected['events_in_reset_step']}")

            if affected['steps_after']:
                print(f"Steps after (all deleted): {', '.join([f'{get_step_number(s, step_order)}:{s}' for s in affected['steps_after']])}")
                print(f"Events in later steps: {affected['events_in_later_steps']}")

            if affected['descendant_branches']:
                print(f"Child branches to delete: {', '.join([l.upper() for l in affected['descendant_branch_letters']])}")
                print(f"Events in child branches: {affected['descendant_events']}")

            print(f"Total events to delete: {affected['total_events']}")
            print(f"Token records to delete: {affected['tokens_to_delete']}")

            # Confirm
            print("\nType 'yes' to confirm reset, or anything else to cancel:")
            try:
                confirm = input("> ").strip().lower()
            except (KeyboardInterrupt, EOFError):
                print("\nCancelled.")
                continue

            if confirm == 'yes':
                execute_reset_module(db, workflow_run_id, affected, step_order, step_short_names, modules)
                # Refresh and go back to step selection
                tree = get_branch_tree(db, workflow_run_id, step_order, step_short_names)
                selected_step = None
                selected_step_num = None
                selected_branch_id = None
                selected_branch_letter = None
                modules = None
            else:
                print("Reset cancelled.")
                # Stay in module selection for this step
                step_code = f"{selected_branch_letter}{selected_step_num}"
                step_name = step_short_names[selected_step_num - 1] if selected_step_num <= len(step_short_names) else selected_step
                print_modules(modules, step_code, step_name)


if __name__ == "__main__":
    main()
