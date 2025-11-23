"""
Main entry point for the workflow processor.
Extracted from workflow_processor.py - no changes to logic.
"""

import argparse
import os
import logging

# Import from split files
from helpers import ConditionalFormatter
from workflow_processor import WorkflowProcessor

def main():
    parser = argparse.ArgumentParser(description="Process creative workflow template")
    parser.add_argument("--workflow_template", required=True, help="Path to workflow template JSON")
    parser.add_argument("--project_folder", required=True, help="Path to project output folder")
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable verbose logging")
    parser.add_argument("-afr", "--ask-for-refinement", action="store_true", help="Enable prompt refinement option for step 2")
    parser.add_argument("--ai-config", default="ai_config.json", help="Path to AI config file (absolute or relative to project folder). Default: ai_config.json")
    args = parser.parse_args()

    # Resolve AI config path (absolute or relative to project_folder)
    ai_config_path = args.ai_config
    if not os.path.isabs(ai_config_path):
        # If relative path, make it relative to project_folder
        ai_config_path = os.path.join(args.project_folder, ai_config_path)

    try:
        processor = WorkflowProcessor(args.workflow_template, args.project_folder, args.verbose, args.ask_for_refinement, ai_config_path)
        processor.process_workflow()
    except KeyboardInterrupt:
        print("\n\n👋 Workflow terminated by user")
        return 0

if __name__ == "__main__":
    main()