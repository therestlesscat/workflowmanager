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
    parser.add_argument("--tui", action="store_true",
                       help="Enable TUI mode (Textual UI). Without this flag, runs in standard terminal mode.")
    parser.add_argument("--rich", action="store_true",
                       help="Enable Rich TUI mode (sticky status panel with perfect text selection). Overrides --tui if both specified.")
    parser.add_argument("--pt", action="store_true",
                       help="Enable prompt_toolkit mode (split panes with queue-based threading). Overrides --tui and --rich if specified.")
    parser.add_argument("--status-port", type=int, default=29877,
                       help="Port of centralized status server (default: 29877 for status_dev). If provided, workflow will send status updates to external status server.")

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

    # Create ws subfolder for all workflow data
    ws_folder = os.path.join(project_folder, 'ws')
    os.makedirs(ws_folder, exist_ok=True)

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
    # Priority: --pt > --rich > --tui
    use_pt = args.pt
    use_rich = args.rich and not use_pt
    use_tui = args.tui and not use_rich and not use_pt

    # Generate timestamp for this session (will be used for logs)
    from datetime import datetime
    session_timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

    services = {
        'ai_config': ai_config,
        'project_folder': project_folder,
        'ws_folder': ws_folder,
        'session_timestamp': session_timestamp,
        'verbose': args.verbose,
        'use_tui': use_tui,  # Pass TUI flag to workflow
        'use_rich': use_rich,  # Pass Rich flag to workflow
        'use_pt': use_pt  # Pass prompt_toolkit flag to workflow
    }

    # Set API keys as environment variables for modules to use
    if 'openai_api_key' in ai_config:
        os.environ['OPENAI_API_KEY'] = ai_config['openai_api_key']
    if 'anthropic_api_key' in ai_config:
        os.environ['ANTHROPIC_API_KEY'] = ai_config['anthropic_api_key']

    # Run the workflow with TextualRouter
    print(f"\nLoading workflow: {workflow_path}")
    print(f"Output folder: {project_folder}")
    print(f"Workflow data folder: {ws_folder}\n")

    # Set up log file for text selection/copying
    import logging

    # Create logs subfolder
    logs_folder = os.path.join(ws_folder, 'logs')
    os.makedirs(logs_folder, exist_ok=True)

    # Use session timestamp from services
    log_file = os.path.join(logs_folder, f'workflow_log_{session_timestamp}.txt')
    print(f"Log file: {log_file}")

    # Create file handler that writes all logs to file (new file for each run)
    file_handler = logging.FileHandler(log_file, mode='w', encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)
    file_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    file_handler.setFormatter(file_formatter)

    # Add to root logger so all workflow logs are captured
    root_logger = logging.getLogger()
    root_logger.addHandler(file_handler)

    # Also redirect stderr to the log file to capture Textual errors
    class TeeStderr:
        def __init__(self, file_path):
            self.terminal = sys.stderr
            self.log_file = open(file_path, 'w', encoding='utf-8')

        def write(self, message):
            self.terminal.write(message)
            self.log_file.write(message)
            self.log_file.flush()

        def flush(self):
            self.terminal.flush()
            self.log_file.flush()

    # Only redirect stderr if not already redirected
    if not hasattr(sys.stderr, 'log_file'):
        sys.stderr = TeeStderr(log_file)

    print(f"All logs will be saved to: {log_file}")
    print()

    # Select router based on --pt/--rich/--tui flags
    if use_pt:
        print("Running in prompt_toolkit mode (split panes with queue-based threading)")
        from engine.prompt_toolkit_router import get_prompt_toolkit_router
        router = get_prompt_toolkit_router(logs_folder=logs_folder, session_timestamp=session_timestamp)
    elif use_rich:
        print("Running in Rich TUI mode (sticky status panel)")
        from engine.rich_router import get_rich_router
        router = get_rich_router()
    elif use_tui:
        print("Running in TUI mode (Textual UI)")
        from engine.textual_router import get_textual_router
        router = get_textual_router()
    else:
        print("Running in standard terminal mode")
        from engine.console_router import get_console_router
        router = get_console_router()

    # Create result holder to get workflow result from thread
    result_holder = {'success': False}

    def workflow_callable():
        """Workflow logic that runs in background/main thread"""
        import time
        import traceback

        try:
            if use_pt or use_rich or use_tui:
                router.write_info("Initializing workflow manager...")
            else:
                print("Initializing workflow manager...")

            manager = WorkflowManager(
                workflow_path=workflow_path,
                state_path=os.path.join(ws_folder, 'workflow_state.json'),
                services=services,
                status_port=args.status_port,
                project_folder=project_folder
            )

            if use_pt or use_rich or use_tui:
                router.write_info("Starting workflow execution...")
            else:
                print("Starting workflow execution...")

            success = manager.run()
            result_holder['success'] = success

            # Clean up status client connection
            manager.cleanup_status_client(success=success)

            if use_rich:
                # Rich mode: just disable at the end
                router.disable()
            elif use_tui:
                # Give user time to see final state
                time.sleep(2)
                # Exit the TUI
                router.app.exit()

        except Exception as e:
            try:
                if use_pt or use_rich or use_tui:
                    router.write_error(f"Workflow error: {e}")
                    router.write_error(traceback.format_exc())
                    time.sleep(5)
                    if use_pt:
                        router.disable()
                    elif use_rich:
                        router.disable()
                    else:
                        router.app.exit()
                else:
                    print(f"\nWorkflow error: {e}", file=sys.stderr)
                    print(traceback.format_exc(), file=sys.stderr)
                result_holder['success'] = False
            except:
                # If router failed, print to stderr
                print(f"\nFATAL ERROR: {e}", file=sys.stderr)
                print(traceback.format_exc(), file=sys.stderr)
                result_holder['success'] = False

    try:
        if use_pt:
            # prompt_toolkit mode: router.run() handles threading internally
            router.enable()
            router.run(workflow_callable)
        elif use_rich:
            # Rich mode: Just run workflow directly (router handles UI)
            router.run(workflow_callable)
        elif use_tui:
            # Textual TUI mode: Define a wrapper that starts the router before running workflow
            def router_and_workflow():
                router.start()  # Wait for app to be ready and enable router
                workflow_callable()  # Then run the actual workflow

            # Run the app with the workflow
            router.run(router_and_workflow)
        else:
            # Console mode: Just run the workflow directly
            router.run(workflow_callable)

        # Check result
        if result_holder['success']:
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
    finally:
        # Ensure terminal is reset properly
        try:
            # Reset terminal to normal mode (disable mouse tracking)
            print("\033[?1000l", end='', flush=True)  # Disable X10 mouse tracking
            print("\033[?1002l", end='', flush=True)  # Disable button event tracking
            print("\033[?1003l", end='', flush=True)  # Disable any event tracking
            print("\033[?1006l", end='', flush=True)  # Disable SGR mouse mode
        except:
            pass


if __name__ == "__main__":
    main()
