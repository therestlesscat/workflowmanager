"""
Test script for workflow state recovery.

Tests the recover_workflow function on workflow wf_1c07f403b5e5 which is stuck
in AWAITING_INPUT status but has no pending interaction (case A1).
"""

import sys
sys.path.insert(0, "/mnt/d/dev/wm-dev")

from server.api.database_provider import DatabaseProvider


def main():
    # Connect to dev database
    db = DatabaseProvider(database_name="workflow_db")

    workflow_run_id = "wf_1c07f403b5e5"

    print(f"=== Testing Recovery for {workflow_run_id} ===\n")

    # 1. Check current state
    workflow = db.get_workflow(workflow_run_id)
    if not workflow:
        print(f"ERROR: Workflow {workflow_run_id} not found")
        return

    print(f"Before Recovery:")
    print(f"  Status: {workflow.get('status')}")
    print(f"  Current Branch: {workflow.get('current_branch_id')}")

    # 2. Get position to see pending interaction
    position = db.get_workflow_position(workflow_run_id)
    print(f"  Pending Interaction: {position.get('pending_interaction') is not None}")
    print(f"  Completed Steps: {position.get('completed_steps', [])}")

    # 3. Find last stable event (for preview)
    events = db.get_lineage_events(workflow_run_id)
    print(f"\n  Total events in lineage: {len(events)}")

    # Show last few events
    print(f"\n  Last 5 events:")
    for event in events[-5:]:
        print(f"    - {event.get('event_type')} (branch: {event.get('branch_id')[:15]}... event: {event.get('event_id')[:15]}...)")

    # 4. Run recovery (dry run info)
    print(f"\n--- Checking Recovery ---")

    # Check if recovery is needed
    cached_status = workflow.get("status")
    pending = position.get("pending_interaction")

    if cached_status == "awaiting_input" and not pending:
        print(f"  Recovery needed: A1 - Status awaiting_input but no pending interaction")
    elif cached_status == "processing" and pending:
        print(f"  Recovery needed: A2 - Status processing but has pending interaction")
    else:
        print(f"  No recovery needed")

    # Ask for confirmation before running actual recovery
    print(f"\n--- Ready to run recovery ---")
    confirm = input("Run recovery? (yes/no): ").strip().lower()

    if confirm != "yes":
        print("Aborted")
        return

    # 5. Run actual recovery
    result = db.recover_workflow(workflow_run_id)

    if result:
        print(f"\nRecovery Applied:")
        print(f"  Reason: {result.get('reason')}")
        print(f"  Previous Branch: {result.get('previous_branch_id')}")
        print(f"  New Branch: {result.get('new_branch_id')}")
        print(f"  Cutoff Event: {result.get('cutoff_event_id')}")

        # Verify new state
        workflow_after = db.get_workflow(workflow_run_id)
        print(f"\nAfter Recovery:")
        print(f"  Status: {workflow_after.get('status')}")
        print(f"  Current Branch: {workflow_after.get('current_branch_id')}")

        # Check new position
        position_after = db.get_workflow_position(workflow_run_id)
        print(f"  Pending Interaction: {position_after.get('pending_interaction') is not None}")
        print(f"  Completed Steps: {position_after.get('completed_steps', [])}")
    else:
        print("\nNo recovery was needed")

    db.close()


if __name__ == "__main__":
    main()
