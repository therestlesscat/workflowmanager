"""
Diagnostic script to test status client connection
"""
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from status.status_client import StatusClient

def test_connection(port=9876):
    """Test connection to status server"""
    print(f"Testing connection to status server on port {port}...")

    client = StatusClient(
        status_port=port,
        project_folder=r"D:\openai\test_diagnose",
        workflow_name="Diagnostic Test"
    )

    print("Attempting to connect...")
    if client.connect():
        print(f"[OK] Connected successfully!")
        print(f"    Project ID: {client.project_id}")
        print(f"    Ping interval: {client.ping_interval}s")

        print("\nSending test update...")
        client.send_update(
            current_step="test_step",
            current_step_name="Diagnostic Test Step",
            duration=30
        )
        print("[OK] Update sent!")

        print("\nDisconnecting...")
        client.disconnect(reason="completed")
        print("[OK] Disconnected")

        print("\n[SUCCESS] Status client is working correctly!")
        print("Check the status server window - you should have seen a project appear briefly.")
        return True
    else:
        print("[ERROR] Failed to connect to status server")
        print(f"  Make sure the server is running on port {port}")
        print(f"  Start it with: python status/run_status_server.py")
        return False

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 9876
    test_connection(port)
