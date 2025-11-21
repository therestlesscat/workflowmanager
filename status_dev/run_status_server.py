"""
Status Server Launcher

Usage:
    python run_status_server.py                    # Use default config
    python run_status_server.py status_config.json # Use custom config
"""

import sys
import os

# Add parent directory to path to import status modules
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from status.status_server_textual import main

if __name__ == '__main__':
    main()
