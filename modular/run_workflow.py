#!/usr/bin/env python
"""
OMS Video Generation Workflow Runner

Usage:
    python run_workflow.py [workflow_file]
    
    workflow_file: Path to workflow JSON (default: workflows/workflow_v2_proper.json)
"""

import sys
from pathlib import Path
from engine.workflow_manager import WorkflowManager


def main():
    # Get workflow path from args or use default
    if len(sys.argv) > 1:
        workflow_path = sys.argv[1]
    else:
        workflow_path = 'workflows/workflow_v2_proper.json'
    
    # Check if file exists
    if not Path(workflow_path).exists():
        print(f"Error: Workflow file not found: {workflow_path}")
        print("\nUsage: python run_workflow.py [workflow_file]")
        sys.exit(1)
    
    # Run the workflow
    print(f"Loading workflow: {workflow_path}\n")
    
    try:
        manager = WorkflowManager(workflow_path=workflow_path)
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
