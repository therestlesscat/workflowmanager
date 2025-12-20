"""
Reset Workflow to Step Script

Interactive script to reset a workflow to a specific point by:
1. Reading step structure from the workflow JSON
2. Showing all branches and their hierarchy visually
3. Letting you select a reset point using branch-step notation (e.g., a7, b3)
4. Deleting all events from that point onwards (including child branches)
5. Cleaning up any dangling data

Usage:
    python scripts/2025_12_20_reset_workflow_to_step.py <project_folder> <db_name>

Example:
    python scripts/2025_12_20_reset_workflow_to_step.py "D:\\openai\\test\\test53" workflow_db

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

Then you can enter a reset point like "a3" or "b5" to reset from that point.
"""

import sys
import os
import json
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pymongo import MongoClient, ASCENDING, DESCENDING


def load_workflow_steps(workflow_path: str) -> Tuple[List[str], List[str]]:
    """
    Load step IDs and short names from workflow JSON.

    Returns:
        Tuple of (step_ids, step_short_names)
    """
    if not workflow_path or not os.path.exists(workflow_path):
        print(f"Warning: Workflow path not found: {workflow_path}")
        return [], []

    try:
        with open(workflow_path, 'r', encoding='utf-8') as f:
            workflow_data = json.load(f)
    except Exception as e:
        print(f"Warning: Failed to load workflow JSON: {e}")
        return [], []

    steps = workflow_data.get("steps", [])
    step_ids = []
    step_short_names = []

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
            except Exception as e:
                print(f"Warning: Failed to load step {ref_path}: {e}")
        elif isinstance(step_ref, dict) and "step_id" in step_ref:
            # Inline step definition
            step_id = step_ref["step_id"]
            step_ids.append(step_id)
            short_name = step_id.replace("_", " ")[:15]
            step_short_names.append(short_name)

    return step_ids, step_short_names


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
        workflow = db.workflows.find_one(
            {"project_path": path},
            sort=[("updated_at", DESCENDING)]
        )
        if workflow:
            return workflow

    # Try partial match on all workflows
    all_workflows = list(db.workflows.find().sort("updated_at", DESCENDING))
    for wf in all_workflows:
        wf_path = wf.get("project_path", "")
        wf_normalized = os.path.normpath(wf_path) if wf_path else ""
        if wf_normalized == normalized or wf_path == normalized_forward:
            return wf

    return None


def get_branch_tree(db, workflow_id: str, step_order: List[str], step_short_names: List[str]) -> Dict[str, Any]:
    """
    Build a tree structure of branches with their steps and events.
    """
    # Get all branches
    branches = list(db.branches.find({"workflow_id": workflow_id}))

    # Get current branch
    workflow = db.workflows.find_one({"workflow_id": workflow_id})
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
            {"workflow_id": workflow_id, "branch_id": branch_id}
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
    workflow_id: str,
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
        "workflow_id": workflow_id,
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
            "workflow_id": workflow_id,
            "branch_id": desc_id
        })

    # Token records
    tokens_in_reset = db.tokens.count_documents({
        "workflow_id": workflow_id,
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


def cleanup_dangling_data(db, workflow_id: str) -> Dict[str, int]:
    """
    Clean up any dangling data after a reset.

    Returns counts of cleaned up items.
    """
    cleaned = {}

    # Get all valid branch IDs for this workflow
    valid_branches = set()
    for branch in db.branches.find({"workflow_id": workflow_id}):
        valid_branches.add(branch["branch_id"])

    # 1. Find events with invalid branch IDs
    orphan_events = db.events.count_documents({
        "workflow_id": workflow_id,
        "branch_id": {"$nin": list(valid_branches)}
    })
    if orphan_events > 0:
        result = db.events.delete_many({
            "workflow_id": workflow_id,
            "branch_id": {"$nin": list(valid_branches)}
        })
        cleaned["orphan_events"] = result.deleted_count

    # 2. Find branches with invalid lineage references
    all_branches = list(db.branches.find({"workflow_id": workflow_id}))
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
            db.events.delete_many({"workflow_id": workflow_id, "branch_id": branch_id})
            db.branches.delete_one({"branch_id": branch_id})
        cleaned["invalid_branches"] = len(invalid_branches)

    # 3. Find token records for non-existent steps
    # Get all valid step IDs from events
    valid_steps = set()
    for event in db.events.find({"workflow_id": workflow_id}, {"step_id": 1}):
        step_id = event.get("step_id")
        if step_id:
            valid_steps.add(step_id)

    if valid_steps:
        orphan_tokens = db.tokens.delete_many({
            "workflow_id": workflow_id,
            "step_id": {"$nin": list(valid_steps)}
        })
        if orphan_tokens.deleted_count > 0:
            cleaned["orphan_tokens"] = orphan_tokens.deleted_count

    return cleaned


def execute_reset(
    db,
    workflow_id: str,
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
            "workflow_id": workflow_id,
            "branch_id": reset_branch_id,
            "step_id": step_id
        })
        if result.deleted_count > 0:
            print(f"  Deleted {result.deleted_count} events from {step_id}")
            total_events_deleted += result.deleted_count

    # 2. Delete all events in descendant branches
    for desc_id in descendant_branches:
        result = db.events.delete_many({
            "workflow_id": workflow_id,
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
            "workflow_id": workflow_id,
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
        db.workflows.update_one(
            {"workflow_id": workflow_id},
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
        db.workflows.update_one(
            {"workflow_id": workflow_id},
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
    workflow = db.workflows.find_one({"workflow_id": workflow_id})
    current_branch = workflow.get("current_branch_id")
    if current_branch in descendant_branches:
        # Switch to reset branch
        db.workflows.update_one(
            {"workflow_id": workflow_id},
            {"$set": {"current_branch_id": reset_branch_id}}
        )
        print(f"  Switched current branch to {reset_branch_id}")

    # 7. Clean up any dangling data
    dangling_cleaned = cleanup_dangling_data(db, workflow_id)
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


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        print("\nError: Missing required arguments")
        print("Usage: python scripts/2025_12_20_reset_workflow_to_step.py <project_folder> <db_name>")
        print("\nExample:")
        print('  python scripts/2025_12_20_reset_workflow_to_step.py "D:\\openai\\test\\test53" workflow_db')
        sys.exit(1)

    project_folder = sys.argv[1]
    db_name = sys.argv[2]

    # Connect to database
    client = MongoClient("mongodb://localhost:27017")
    db = client[db_name]

    print(f"\nConnected to database: {db_name}")
    print(f"Project folder: {project_folder}")

    # Find workflow
    workflow = find_workflow_by_folder(db, project_folder)

    if not workflow:
        print(f"\nError: No workflow found for project folder: {project_folder}")
        print("\nAll workflows in database:")
        all_wf = list(db.workflows.find().sort("updated_at", DESCENDING).limit(20))
        for wf in all_wf:
            status = wf.get('status', 'unknown')
            print(f"  - [{status}] {wf.get('project_path')} (ID: {wf.get('workflow_id')})")
        client.close()
        sys.exit(1)

    workflow_id = workflow["workflow_id"]
    workflow_path = workflow.get("workflow_path")
    workflow_status = workflow.get("status", "unknown")
    print(f"Found workflow: {workflow_id}")
    print(f"Workflow status: {workflow_status}")
    print(f"Workflow path: {workflow_path}")

    if workflow_status in ["completed", "error"]:
        print(f"\nNote: This workflow has status '{workflow_status}'. Reset will change status to 'running'.")

    # Load steps from workflow JSON
    step_order, step_short_names = load_workflow_steps(workflow_path)

    if not step_order:
        print("\nError: Could not load steps from workflow JSON")
        print("Workflow path may be missing or invalid")
        client.close()
        sys.exit(1)

    print(f"Loaded {len(step_order)} steps from workflow")

    # Build and display branch tree
    tree = get_branch_tree(db, workflow_id, step_order, step_short_names)
    print_branch_tree(tree, step_short_names)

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
        affected = get_affected_items(db, workflow_id, branch_id, step_num, tree, step_order)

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
            execute_reset(db, workflow_id, affected, step_order, step_short_names)
            # Refresh tree
            tree = get_branch_tree(db, workflow_id, step_order, step_short_names)
            print_branch_tree(tree, step_short_names)
        else:
            print("Reset cancelled.")

    client.close()


if __name__ == "__main__":
    main()
