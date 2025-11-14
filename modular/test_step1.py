"""
Test Step 1 of workflow_v2_proper.json
"""
from engine.workflow_manager import WorkflowManager

# Create manager with workflow path and run
manager = WorkflowManager(workflow_path='workflows/workflow_v2_proper.json')
manager.run()
