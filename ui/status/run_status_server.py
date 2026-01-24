"""
Status Display Launcher

Starts the status display that polls the workflow API server.

Usage:
    python run_status_server.py                              # Default: http://localhost:8000
    python run_status_server.py --server-url http://host:port
"""

import sys
import os

# Add parent directory to path to import status modules
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from status.status_server_textual import main

if __name__ == '__main__':
    main()
