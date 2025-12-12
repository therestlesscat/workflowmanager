#!/usr/bin/env python
"""
Event-Driven Workflow Runner

Usage:
    python run_workflow_events.py --workflow-template <path> --project-folder <path> [options]

Arguments:
    --workflow-template    Path to workflow JSON file
    --project-folder       Path to project output folder
    --ai-config           Path to AI config file (default: ai_config.json in project folder)
    --status-port         Port of centralized status server (default: 29878)
    -v, --verbose         Enable verbose logging
    --no-color            Disable colored output
"""

import sys
import os
import argparse

# Add project root to path
sys.path.insert(0, os.path.dirname(__file__))

from tui import run_workflow_cli


def main():
    parser = argparse.ArgumentParser(description="Run workflow with event-driven CLI")
    parser.add_argument("--workflow-template", "--workflow_template", required=True,
                       help="Path to workflow template JSON")
    parser.add_argument("--project-folder", "--project_folder", required=True,
                       help="Path to project output folder")
    parser.add_argument("--ai-config", default="ai_config.json",
                       help="Path to AI config file (absolute or relative to project folder). Default: ai_config.json")
    parser.add_argument("--status-port", type=int, default=29878,
                       help="Port of centralized status server (default: 29878)")
    parser.add_argument("-v", "--verbose", action="store_true",
                       help="Enable verbose logging")
    parser.add_argument("--no-color", action="store_true",
                       help="Disable colored output")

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

    # Run workflow
    print(f"Loading workflow: {workflow_path}")
    print(f"Output folder: {project_folder}")
    print()

    success = run_workflow_cli(
        workflow_path=workflow_path,
        project_folder=project_folder,
        ai_config_path=args.ai_config,
        status_port=args.status_port,
        verbose=args.verbose,
        use_colors=not args.no_color
    )

    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
