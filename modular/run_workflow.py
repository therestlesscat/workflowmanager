#!/usr/bin/env python
"""
OMS Video Generation Workflow Runner

Usage:
    python run_workflow.py --workflow-template <path> --project-folder <path> [options]

Arguments:
    --workflow-template    Path to workflow JSON file
    --project-folder       Path to project output folder
    --ai-config           Path to AI config file (default: ai_config.json in project folder)
    -v, --verbose         Enable verbose logging
"""

import sys
import os
import json
import argparse
from pathlib import Path
from engine.workflow_manager import WorkflowManager


def load_ai_config(config_path: str) -> dict:
    """
    Load AI configuration from JSON file

    Args:
        config_path: Path to ai_config.json

    Returns:
        Dictionary containing AI config
    """
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"AI config file not found: {config_path}")

    with open(config_path, 'r', encoding='utf-8') as f:
        config = json.load(f)

    # Read API key from file if api_key_file is specified
    if 'api_key_file' in config:
        api_key_file = config['api_key_file']
        if os.path.exists(api_key_file):
            with open(api_key_file, 'r', encoding='utf-8') as f:
                api_key = f.read().strip()

            # Set the API key based on provider
            provider = config.get('provider', 'openai')
            if provider == 'openai':
                config['openai_api_key'] = api_key
            elif provider == 'anthropic':
                config['anthropic_api_key'] = api_key
        else:
            print(f"Warning: API key file not found: {api_key_file}")

    return config


def main():
    parser = argparse.ArgumentParser(description="Process creative workflow template")
    parser.add_argument("--workflow-template", "--workflow_template", required=True,
                       help="Path to workflow template JSON")
    parser.add_argument("--project-folder", "--project_folder", required=True,
                       help="Path to project output folder")
    parser.add_argument("-v", "--verbose", action="store_true",
                       help="Enable verbose logging")
    parser.add_argument("--ai-config", default="ai_config.json",
                       help="Path to AI config file (absolute or relative to project folder). Default: ai_config.json")

    args = parser.parse_args()

    # Resolve workflow template path
    workflow_path = args.workflow_template
    if not os.path.isabs(workflow_path):
        workflow_path = os.path.abspath(workflow_path)

    # Check if workflow file exists
    if not os.path.exists(workflow_path):
        print(f"Error: Workflow file not found: {workflow_path}")
        sys.exit(1)

    # Ensure project folder exists
    project_folder = args.project_folder
    if not os.path.isabs(project_folder):
        project_folder = os.path.abspath(project_folder)

    os.makedirs(project_folder, exist_ok=True)

    # Resolve AI config path
    # Priority: 1) Absolute path, 2) Relative to current dir, 3) Relative to project_folder
    ai_config_path = args.ai_config
    if not os.path.isabs(ai_config_path):
        # Check if file exists in current directory first
        if os.path.exists(ai_config_path):
            ai_config_path = os.path.abspath(ai_config_path)
        else:
            # Fall back to project_folder
            ai_config_path = os.path.join(project_folder, ai_config_path)

    # Load AI configuration
    try:
        ai_config = load_ai_config(ai_config_path)
        print(f"Loaded AI config from: {ai_config_path}")
        print(f"  Provider: {ai_config.get('provider', 'unknown')}")
        print(f"  Model: {ai_config.get('model', 'unknown')}")
    except FileNotFoundError as e:
        print(f"Error: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"Error loading AI config: {e}")
        sys.exit(1)

    # Prepare services dictionary with AI config
    services = {
        'ai_config': ai_config,
        'project_folder': project_folder,
        'verbose': args.verbose
    }

    # Set API keys as environment variables for modules to use
    if 'openai_api_key' in ai_config:
        os.environ['OPENAI_API_KEY'] = ai_config['openai_api_key']
    if 'anthropic_api_key' in ai_config:
        os.environ['ANTHROPIC_API_KEY'] = ai_config['anthropic_api_key']

    # Run the workflow
    print(f"\nLoading workflow: {workflow_path}")
    print(f"Output folder: {project_folder}\n")

    try:
        manager = WorkflowManager(
            workflow_path=workflow_path,
            state_path=os.path.join(project_folder, 'workflow_state.json'),
            services=services
        )
        success = manager.run()

        if success:
            print(f"\nWorkflow completed successfully!")
            print(f"Output saved to: {project_folder}")
            sys.exit(0)
        else:
            print(f"\nWorkflow failed")
            sys.exit(1)

    except KeyboardInterrupt:
        print("\n\nWorkflow interrupted by user")
        sys.exit(130)
    except Exception as e:
        print(f"\nFatal error: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
