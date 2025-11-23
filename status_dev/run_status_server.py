"""
Status Server Launcher (Dev Version - Port 29878)

Usage:
    python run_status_server.py                    # Use default config (port 29878)
    python run_status_server.py --port 29878       # Specify port explicitly
"""

import sys
import os

# Add parent directory to path to import status modules
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from status_dev.status_server_textual import main

if __name__ == '__main__':
    # Default to port 29878 for status_dev (status uses 29877)
    if '--port' not in sys.argv:
        sys.argv.extend(['--port', '29878'])
    main()
