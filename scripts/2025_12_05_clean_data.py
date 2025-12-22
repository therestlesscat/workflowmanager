#!/usr/bin/env python3
"""
Clean workflow data for a project.

Usage:
    python clean_data.py <project_folder>

Options:
    - Clear all data
    - Reset to a specific step (clears that step and all after)
"""

import argparse
import os
import sys
from pymongo import MongoClient


def get_workflow_for_project(db, project_path: str):
    """Find workflow by project path."""
    # Normalize path
    project_path = os.path.normpath(os.path.abspath(project_path))

    workflow = db.workflow_runs.find_one({"project_path": project_path})
    return workflow


def get_completed_steps(db, workflow_run_id: str):
    """Get list of completed steps in order."""
    # Find all STEP_COMPLETED events
    events = list(db.events.find({
        "workflow_run_id": workflow_run_id,
        "event_type": "step_completed"
    }).sort("timestamp", 1))

    steps = []
    for event in events:
        # step_id is at top level of event, not in data
        step_id = event.get("step_id") or event.get("data", {}).get("step_id")
        if step_id and step_id not in steps:
            steps.append(step_id)

    return steps


def get_step_start_timestamp(db, workflow_run_id: str, step_id: str):
    """Get the timestamp when a step started."""
    # step_id is at top level of event
    event = db.events.find_one({
        "workflow_run_id": workflow_run_id,
        "event_type": "step_started",
        "step_id": step_id
    })
    return event.get("timestamp") if event else None


def clear_all_data(db, workflow_run_id: str):
    """Clear all events for a workflow."""
    result = db.events.delete_many({"workflow_run_id": workflow_run_id})

    # Reset workflow status
    db.workflow_runs.update_one(
        {"workflow_run_id": workflow_run_id},
        {"$set": {
            "status": "created",
            "current_step": None,
            "current_module": None
        }}
    )

    return result.deleted_count


def clear_from_step(db, workflow_run_id: str, step_id: str):
    """Clear events from a step onwards (including that step)."""
    # Get timestamp of step start
    timestamp = get_step_start_timestamp(db, workflow_run_id, step_id)

    if not timestamp:
        print(f"Could not find start of step '{step_id}'")
        return 0

    # Delete all events from that timestamp onwards
    result = db.events.delete_many({
        "workflow_run_id": workflow_run_id,
        "timestamp": {"$gte": timestamp}
    })

    # Update workflow status
    db.workflow_runs.update_one(
        {"workflow_run_id": workflow_run_id},
        {"$set": {
            "status": "processing",
            "current_step": step_id,
            "current_module": None
        }}
    )

    return result.deleted_count


def main():
    parser = argparse.ArgumentParser(description="Clean workflow data for a project")
    parser.add_argument("project_folder", help="Path to project folder")
    parser.add_argument(
        "--mongo",
        default="mongodb://localhost:27017",
        help="MongoDB URI (default: mongodb://localhost:27017)"
    )
    parser.add_argument(
        "--db",
        default="workflow_db",
        help="MongoDB database name (default: workflow_db)"
    )

    args = parser.parse_args()

    # Normalize project path
    project_path = os.path.normpath(os.path.abspath(args.project_folder))

    if not os.path.exists(project_path):
        print(f"Error: Project folder not found: {project_path}")
        sys.exit(1)

    # Connect to MongoDB
    client = MongoClient(args.mongo)
    db = client[args.db]

    # Find workflow
    workflow = get_workflow_for_project(db, project_path)

    if not workflow:
        print(f"No workflow found for: {project_path}")
        sys.exit(1)

    workflow_run_id = workflow["workflow_run_id"]
    print(f"Found workflow: {workflow_run_id}")
    print(f"Status: {workflow.get('status')}")
    print(f"Current step: {workflow.get('current_step')}")
    print()

    # Get completed steps
    completed_steps = get_completed_steps(db, workflow_run_id)

    if not completed_steps:
        print("No completed steps found.")
        print()
    else:
        print("Completed steps:")
        for i, step in enumerate(completed_steps, 1):
            print(f"  {i}. {step}")
        print()

    # Show options
    print("Options:")
    print("  0. Clear ALL data (full reset)")
    if completed_steps:
        for i, step in enumerate(completed_steps, 1):
            print(f"  {i}. Reset to before '{step}' (clear this step and after)")
    print("  q. Quit")
    print()

    choice = input("Select option: ").strip().lower()

    if choice == 'q':
        print("Cancelled.")
        sys.exit(0)

    try:
        choice_num = int(choice)
    except ValueError:
        print("Invalid choice.")
        sys.exit(1)

    if choice_num == 0:
        # Clear all
        confirm = input("Are you sure you want to clear ALL data? (yes/no): ").strip().lower()
        if confirm == 'yes':
            deleted = clear_all_data(db, workflow_run_id)
            print(f"Deleted {deleted} events. Workflow reset to initial state.")
        else:
            print("Cancelled.")
    elif 1 <= choice_num <= len(completed_steps):
        step_id = completed_steps[choice_num - 1]
        confirm = input(f"Clear '{step_id}' and all steps after? (yes/no): ").strip().lower()
        if confirm == 'yes':
            deleted = clear_from_step(db, workflow_run_id, step_id)
            print(f"Deleted {deleted} events. Workflow reset to before '{step_id}'.")
        else:
            print("Cancelled.")
    else:
        print("Invalid choice.")
        sys.exit(1)

    client.close()


if __name__ == "__main__":
    main()
