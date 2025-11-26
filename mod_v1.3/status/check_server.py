"""
Quick script to check if status server is running and responding
"""
import socket
import sys

def check_status_server(port=9876):
    """Check if status server is running on the specified port"""
    try:
        # Try to connect
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(2.0)
        result = sock.connect_ex(('localhost', port))
        sock.close()

        if result == 0:
            print(f"[OK] Status server IS running on port {port}")
            print(f"  You can connect workflows with: --status-port {port}")
            return True
        else:
            print(f"[ERROR] Port {port} is not accepting connections")
            print(f"  Start the server with: python status/run_status_server.py")
            return False

    except Exception as e:
        print(f"[ERROR] Error checking port {port}: {e}")
        return False

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 9876
    check_status_server(port)
