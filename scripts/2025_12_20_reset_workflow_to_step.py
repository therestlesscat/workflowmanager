"""
Reset Workflow to Step Script

Interactive script to reset a workflow to a specific point by:
1. Showing all branches and their hierarchy visually
2. Letting you select a reset point using branch-step notation (e.g., a7, b3)
3. Deleting all events from that point onwards (including child branches)

Usage:
    python scripts/2025_12_20_reset_workflow_to_step.py <project_folder> <db_name>

Example:
    python scripts/2025_12_20_reset_workflow_to_step.py "D:\\openai\\test\\test53" workflow_db

The script will show a visual hierarchy like:
    Branch a (root):
        a1: user_input ........... [4 events]
        a2: prompt_generation .... [12 events]
        a3: image_analysis ....... [8 events]
            └─> Branch b (split at a3)
        a4: video_prompt ......... [6 events]

    Branch b (from a3):
        b4: video_prompt ......... [6 events]
        b5: text_overlays ........ [10 events]
            └─> Branch c (split at b5)
        b6: titles_descriptions .. [4 events]

Then you can enter a reset point like "a3" or "b5" to reset from that point.
"""

import sys
import os
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pymongo import MongoClient, ASCENDING, DESCENDING

# Step mapping for OMS workflow
STEP_ORDER = [
    "user_input",           # Step 1
    "prompt_generation",    # Step 2
    "image_analysis",       # Step 3
    "video_prompt_generation",  # Step 4
    "text_overlays",        # Step 5
    "titles_descriptions",  # Step 6
    "text_colors",          # Step 7
    "music_generation",     # Step 8
    "workflow_summary",     # Step 9
]

STEP_SHORT_NAMES = [
    "user_input",
    "prompt_gen",
    "image_analysis",
    "video_prompt",
    "text_overlays",
    "titles_desc",
    "text_colors",
    "music_gen",
    "summary",
]


def get_step_number(step_id: str) -> int:
    """Convert step_id to step number (1-9). Returns 0 if not found."""
    try:
        return STEP_ORDER.index(step_id) + 1
    except ValueError:
        return 0


def find_workflow_by_folder(db, project_folder: str) -> Optional[Dict[str, Any]]:
    """Find workflow by project folder path."""
    normalized = os.path.normpath(os.path.abspath(project_folder))
    normalized_forward = normalized.replace("\\", "/")

    # Try different path formats
    for path in [normalized, normalized_forward]:
        workflow = db.workflows.find_one({
            "project_path": path,
            "status": {"$nin": ["completed", "error"]}
        })
        if workflow:
            return workflow

    # Try partial match
    all_active = list(db.workflows.find({"status": {"$nin": ["completed", "error"]}}))
    for wf in all_active:
        wf_path = wf.get("project_path", "")
        wf_normalized = os.path.normpath(wf_path) if wf_path else ""
        if wf_normalized == normalized or wf_path == normalized_forward:
            return wf

    return None


def get_branch_tree(db, workflow_id: str) -> Dict[str, Any]:
    """
    Build a tree structure of branches with their steps and events.

    Returns:
        {
            "branches": [
                {
                    "branch_id": "br_xxx",
                    "letter": "a",
                    "parent_letter": None,
                    "parent_step": None,
                    "steps": [
                        {"step_num": 1, "step_id": "user_input", "event_count": 4, "first_event_id": "evt_xxx"},
                        ...
                    ],
                    "is_current": True
                },
                ...
            ],
            "letter_map": {"br_xxx": "a", "br_yyy": "b", ...}
        }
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
                    parent_step = get_step_number(cutoff_event.get("step_id", ""))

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
            step_num = get_step_number(step_id)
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
                        split_step = get_step_number(cutoff_event.get("step_id", ""))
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


def print_branch_tree(tree: Dict[str, Any]):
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
            step_name = STEP_SHORT_NAMES[step_num - 1] if step_num <= len(STEP_SHORT_NAMES) else step["step_id"]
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

    if step_num < 1 or step_num > 9:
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
    tree: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Calculate what will be deleted if we reset from a specific point.
    """
    letter_map = tree["letter_map"]
    reset_letter = letter_map.get(reset_branch_id, "?")

    # Steps to delete in the reset branch
    steps_to_delete = STEP_ORDER[reset_step_num - 1:]  # This step and all after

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
                                cutoff_step = get_step_number(cutoff_event.get("step_id", ""))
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


def execute_reset(
    db,
    workflow_id: str,
    affected: Dict[str, Any]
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

    # 4. Delete token records
    for step_id in steps_to_delete:
        result = db.tokens.delete_many({
            "workflow_id": workflow_id,
            "step_id": step_id
        })
        total_tokens_deleted += result.deleted_count

    if total_tokens_deleted > 0:
        print(f"  Deleted {total_tokens_deleted} token records")

    # 5. Update workflow status
    reset_step_num = get_step_number(steps_to_delete[0])
    if reset_step_num > 1:
        previous_step_id = STEP_ORDER[reset_step_num - 2]
        db.workflows.update_one(
            {"workflow_id": workflow_id},
            {"$set": {
                "status": "running",
                "current_step": steps_to_delete[0],
                "current_step_name": f"Step {reset_step_num}",
                "current_module": None,
                "updated_at": datetime.utcnow()
            }}
        )
    else:
        db.workflows.update_one(
            {"workflow_id": workflow_id},
            {"$set": {
                "status": "created",
                "current_step": None,
                "current_step_name": None,
                "current_module": None,
                "updated_at": datetime.utcnow()
            }}
        )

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
        print(f"\nError: No active workflow found for project folder: {project_folder}")
        print("\nActive workflows in database:")
        active = list(db.workflows.find({"status": {"$nin": ["completed", "error"]}}))
        for wf in active:
            print(f"  - {wf.get('project_path')} (ID: {wf.get('workflow_id')})")
        client.close()
        sys.exit(1)

    workflow_id = workflow["workflow_id"]
    print(f"Found workflow: {workflow_id}")

    # Build and display branch tree
    tree = get_branch_tree(db, workflow_id)
    print_branch_tree(tree)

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

        # Calculate what will be affected
        affected = get_affected_items(db, workflow_id, branch_id, step_num, tree)

        print(f"\n" + "-" * 50)
        print(f"RESET PREVIEW: {affected['reset_point']}")
        print("-" * 50)
        print(f"Steps to reset: {', '.join([f'{i+step_num}:{s}' for i, s in enumerate(affected['steps_to_delete'])])}")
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
            execute_reset(db, workflow_id, affected)
            # Refresh tree
            tree = get_branch_tree(db, workflow_id)
            print_branch_tree(tree)
        else:
            print("Reset cancelled.")

    client.close()


if __name__ == "__main__":
    main()
