#!/usr/bin/env python3
"""
POC Workflow Runner - Execute modular workflows

Usage:
    python poc/run_workflow.py <workflow_json_path>

Example:
    python poc/run_workflow.py poc/workflows/hello_world.json
"""

import sys
import os

# Add parent directory to path so we can import poc modules
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from poc.engine.workflow_manager import WorkflowManager


def main():
    """Main entry point"""
    if len(sys.argv) < 2:
        print("Usage: python poc/run_workflow.py <workflow_json_path>")
        print("\nExample:")
        print("    python poc/run_workflow.py poc/workflows/hello_world.json")
        sys.exit(1)

    workflow_path = sys.argv[1]

    if not os.path.exists(workflow_path):
        print(f"Error: Workflow file not found: {workflow_path}")
        sys.exit(1)

    # Create workflow manager and run
    try:
        manager = WorkflowManager(
            workflow_path=workflow_path,
            state_path="./poc/poc_state.json"
        )

        success = manager.run()

        if success:
            sys.exit(0)
        else:
            sys.exit(1)

    except KeyboardInterrupt:
        print("\n\nWorkflow interrupted by user")
        sys.exit(130)
    except Exception as e:
        print(f"\nFatal error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
