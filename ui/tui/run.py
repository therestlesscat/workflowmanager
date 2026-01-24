#!/usr/bin/env python
"""
Workflow Runner - CLI client for running workflows via HTTP API.

Connects to a running workflow server (started via server.py) and runs
workflows interactively through the TUI.

Usage:
    python ui/tui/run.py --workflow-template <path> --project-folder <path> [options]

Arguments:
    --workflow-template    Path to workflow JSON file
    --project-folder       Path to project output folder
    --ai-config           Path to AI config file (default: ai_config.json in project folder)
    --server-url          URL of workflow API server (default: http://127.0.0.1:8000)
    --force-new           Force new workflow (ignore saved state)
    -v, --verbose         Enable verbose logging
    --no-color            Disable colored output

Example:
    # First, start the server:
    ./start_server.sh --port 8000

    # Then, run a workflow:
    ./start_tui.sh --workflow workflow.json --project ./output
"""

import argparse
import logging
import os
import sys

# Add paths
sys.path.insert(0, os.path.dirname(__file__))


def main():
    parser = argparse.ArgumentParser(description="Run workflow via HTTP API")

    parser.add_argument(
        "--workflow-template", "--workflow_template",
        required=True,
        help="Path to workflow template JSON"
    )
    parser.add_argument(
        "--project-folder", "--project_folder",
        required=True,
        help="Path to project output folder"
    )
    parser.add_argument(
        "--ai-config",
        default="ai_config.json",
        help="Path to AI config file (absolute or relative to project folder). Default: ai_config.json"
    )
    parser.add_argument(
        "--server-url",
        default="http://127.0.0.1:8000",
        help="URL of workflow API server (default: http://127.0.0.1:8000)"
    )
    parser.add_argument(
        "--force-new",
        action="store_true",
        help="Force new workflow (ignore saved state)"
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose logging (DEBUG level)"
    )
    parser.add_argument(
        "--trace",
        action="store_true",
        help="Enable trace logging (very verbose, includes SSE chunks)"
    )
    parser.add_argument(
        "--no-color",
        action="store_true",
        help="Disable colored output"
    )
    parser.add_argument(
        "--access-key",
        default=os.environ.get("WORKFLOW_ACCESS_KEY"),
        help="API access key (or set WORKFLOW_ACCESS_KEY env var)"
    )
    parser.add_argument(
        "--project-name",
        default=None,
        help="Project name for workflow identification (default: full project folder path)"
    )

    args = parser.parse_args()

    # Resolve workflow template path
    workflow_path = args.workflow_template
    if not os.path.isabs(workflow_path):
        workflow_path = os.path.abspath(workflow_path)

    # Check if workflow file exists
    if not os.path.exists(workflow_path):
        print(f"Error: Workflow file not found: {workflow_path}")
        sys.exit(1)

    # Resolve project folder
    project_folder = args.project_folder
    if not os.path.isabs(project_folder):
        project_folder = os.path.abspath(project_folder)

    # Configure logging based on verbose/trace flags
    # TRACE level = 5 (below DEBUG = 10)
    TRACE = 5
    logging.addLevelName(TRACE, "TRACE")

    if args.trace:
        logging.basicConfig(
            level=TRACE,
            format='%(name)s - %(levelname)s - %(message)s'
        )
    elif args.verbose:
        logging.basicConfig(
            level=logging.DEBUG,
            format='%(name)s - %(levelname)s - %(message)s'
        )
    else:
        logging.basicConfig(level=logging.WARNING)

    # Import TUI (relative import since we're inside the tui package)
    from .workflow_runner import run_workflow_http

    # Run workflow
    print(f"Loading workflow: {workflow_path}")
    print(f"Output folder: {project_folder}")
    print(f"Server: {args.server_url}")
    print()

    success = run_workflow_http(
        workflow_path=workflow_path,
        project_folder=project_folder,
        server_url=args.server_url,
        ai_config_path=args.ai_config,
        verbose=args.verbose,
        use_colors=not args.no_color,
        force_new=args.force_new,
        access_key=args.access_key,
        project_name=args.project_name
    )

    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
