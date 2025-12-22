"""
Quick test script for the Workflow API

Tests:
1. Database connection
2. Workflow creation
3. Event storage
"""

import sys
import os

# Fix console encoding for Windows
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# Add server to path
_script_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _script_dir not in sys.path:
    sys.path.insert(0, _script_dir)

from api.database_provider import DatabaseProvider, DbEventType


def test_database():
    """Test MongoDB connection and basic operations"""
    print("Testing database connection...")

    try:
        db = DatabaseProvider()
        print("  [OK] Connected to MongoDB")

        # Test workflow creation
        workflow_run_id, is_new = db.get_or_create_workflow(
            project_path="D:/test/api_test",
            workflow_name="test"
        )
        print(f"  [OK] Created/found workflow: {workflow_run_id} (new: {is_new})")

        # Test event storage
        event_id = db.store_event(
            workflow_run_id=workflow_run_id,
            event_type=DbEventType.WORKFLOW_CREATED,
            data={"test": True}
        )
        print(f"  [OK] Stored event: {event_id}")

        # Test event retrieval
        events = db.get_events(workflow_run_id)
        print(f"  [OK] Retrieved {len(events)} events")

        # Test position
        position = db.get_workflow_position(workflow_run_id)
        print(f"  [OK] Got workflow position: {position}")

        # Cleanup
        db.delete_workflow(workflow_run_id)
        print(f"  [OK] Cleaned up test workflow")

        db.close()
        print("\n[OK] All database tests passed!")
        return True

    except Exception as e:
        print(f"\n[FAIL] Database test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_processor():
    """Test WorkflowProcessor"""
    print("\nTesting workflow processor...")

    try:
        from api.workflow_processor import WorkflowProcessor

        db = DatabaseProvider()
        processor = WorkflowProcessor(db)
        print("  [OK] Created processor")

        # Check module registry
        modules = list(processor.registry._modules.keys())
        print(f"  [OK] Discovered {len(modules)} modules")

        db.close()
        print("\n[OK] Processor test passed!")
        return True

    except Exception as e:
        print(f"\n[FAIL] Processor test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_api_models():
    """Test Pydantic models"""
    print("\nTesting API models...")

    try:
        from api.models import (
            StartWorkflowRequest,
            WorkflowResponse,
            WorkflowStatus,
            ApiInteractionRequest,
            ApiInteractionType,
        )

        # Test request model
        req = StartWorkflowRequest(
            project_path="D:/test",
            workflow_path="workflow.json"
        )
        print(f"  [OK] Created StartWorkflowRequest")

        # Test response model
        resp = WorkflowResponse(
            workflow_run_id="wf_test123",
            status=WorkflowStatus.PROCESSING,
            message="Test"
        )
        print(f"  [OK] Created WorkflowResponse")

        # Test interaction model
        interaction = ApiInteractionRequest(
            interaction_id="int_123",
            interaction_type=ApiInteractionType.TEXT_INPUT,
            prompt="Enter text"
        )
        print(f"  [OK] Created ApiInteractionRequest")

        print("\n[OK] Model tests passed!")
        return True

    except Exception as e:
        print(f"\n[FAIL] Model test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    print("=" * 60)
    print("Workflow API Test Suite")
    print("=" * 60)

    results = []
    results.append(("Database", test_database()))
    results.append(("Processor", test_processor()))
    results.append(("Models", test_api_models()))

    print("\n" + "=" * 60)
    print("Results:")
    print("=" * 60)

    all_passed = True
    for name, passed in results:
        status = "PASS" if passed else "FAIL"
        print(f"  {name}: {status}")
        if not passed:
            all_passed = False

    print()
    if all_passed:
        print("All tests passed!")
        sys.exit(0)
    else:
        print("Some tests failed!")
        sys.exit(1)
