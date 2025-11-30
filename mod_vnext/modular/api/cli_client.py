"""
CLI Client for Workflow REST API

Provides a command-line interface that communicates with the workflow API.
Can work in two modes:
1. Direct mode: Uses WorkflowProcessor directly (no server needed)
2. HTTP mode: Connects to running API server

Usage:
    # Direct mode (default)
    python cli_client.py --project D:/test/project --workflow workflows/oms/workflow_v2.json

    # HTTP mode (requires running server)
    python cli_client.py --project D:/test/project --workflow workflows/oms/workflow_v2.json --api-url http://localhost:8000
"""

import argparse
import json
import os
import sys
from typing import Optional, Dict, Any

# Add modular to path
_script_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _script_dir not in sys.path:
    sys.path.insert(0, _script_dir)


# =============================================================================
# ANSI Colors
# =============================================================================

class Colors:
    RESET = '\033[0m'
    BOLD = '\033[1m'
    DIM = '\033[2m'
    RED = '\033[31m'
    GREEN = '\033[32m'
    YELLOW = '\033[33m'
    BLUE = '\033[34m'
    CYAN = '\033[36m'
    BRIGHT_CYAN = '\033[96m'


# =============================================================================
# Interaction Handlers
# =============================================================================

def handle_text_input(request: Dict) -> Dict:
    """Handle text input interaction"""
    prompt = request.get('prompt', 'Enter text')
    default = request.get('default_value', '')
    multiline = request.get('multiline', False)

    if default:
        display_prompt = f"{prompt} [{default}]: "
    else:
        display_prompt = f"{prompt}: "

    if multiline:
        print(f"{Colors.DIM}(Enter text, press Ctrl+D or empty line to finish){Colors.RESET}")
        lines = []
        try:
            while True:
                line = input()
                if not line:
                    break
                lines.append(line)
        except EOFError:
            pass
        value = '\n'.join(lines)
    else:
        value = input(display_prompt).strip()

    if not value and default:
        value = default

    return {
        "value": value,
        "selected_indices": [],
        "selected_options": [],
        "cancelled": False
    }


def handle_confirm(request: Dict) -> Dict:
    """Handle confirmation interaction"""
    prompt = request.get('prompt', 'Confirm?')
    default = request.get('default_confirm')

    if default is True:
        suffix = " [Y/n]: "
    elif default is False:
        suffix = " [y/N]: "
    else:
        suffix = " [y/n]: "

    while True:
        response = input(f"{prompt}{suffix}").strip().lower()

        if not response and default is not None:
            return {"value": default, "selected_indices": [], "selected_options": [], "cancelled": False}

        if response in ['y', 'yes']:
            return {"value": True, "selected_indices": [], "selected_options": [], "cancelled": False}
        elif response in ['n', 'no']:
            return {"value": False, "selected_indices": [], "selected_options": [], "cancelled": False}

        print("Please enter 'y' or 'n'")


def handle_select_from_list(request: Dict) -> Dict:
    """Handle selection from list"""
    options = request.get('options', [])
    prompt = request.get('prompt', 'Select an option')

    print(f"\n{prompt}")
    print("-" * 40)

    for i, opt in enumerate(options, 1):
        label = opt.get('label', f'Option {i}')
        desc = opt.get('description', '')
        if desc:
            print(f"  {Colors.YELLOW}{i}.{Colors.RESET} {label} - {desc}")
        else:
            print(f"  {Colors.YELLOW}{i}.{Colors.RESET} {label}")

    while True:
        try:
            selection = input(f"\nSelect (1-{len(options)}): ").strip()
            idx = int(selection) - 1
            if 0 <= idx < len(options):
                opt = options[idx]
                return {
                    "value": opt.get('label'),
                    "selected_indices": [idx],
                    "selected_options": [opt],
                    "cancelled": False
                }
            print(f"Please enter a number between 1 and {len(options)}")
        except ValueError:
            print("Please enter a valid number")


def handle_select_from_structured(request: Dict) -> Dict:
    """Handle selection from structured/hierarchical data"""
    display_data = request.get('display_data', {})
    all_children = display_data.get('all_children', [])
    options = request.get('options', [])
    title = request.get('title', 'Select an item')

    parent_display_fields = display_data.get('parent_display_fields', [])
    child_display_fields = display_data.get('child_display_fields', [])
    parent_summary_field = display_data.get('parent_summary_field')
    child_summary_field = display_data.get('child_summary_field')

    if not all_children:
        return handle_select_from_list(request)

    print(f"\n{title}")
    print("=" * 80)
    print()

    current_parent_idx = -1

    for i, item in enumerate(all_children, 1):
        parent = item.get('parent', {})
        child = item.get('child', {})
        parent_idx = item.get('parent_idx', 0)

        # Show parent header when entering new parent
        if parent_idx != current_parent_idx:
            current_parent_idx = parent_idx

            if parent_idx > 0:
                print()
                print("-" * 60)
                print()

            print(f"{Colors.BOLD}Aesthetic {parent_idx + 1}:{Colors.RESET}")

            if parent_summary_field and parent_summary_field in parent:
                print(f"  {Colors.BRIGHT_CYAN}► {parent[parent_summary_field]}{Colors.RESET}")

            for field in parent_display_fields:
                if field == parent_summary_field:
                    continue
                if field in parent and parent[field]:
                    display_name = field.replace('_', ' ').title()
                    print(f"  {display_name}: {parent[field]}")
            print()

        # Show child with number
        print(f"  {Colors.YELLOW}{i}.{Colors.RESET}")

        if child_summary_field and child_summary_field in child:
            print(f"     {Colors.BRIGHT_CYAN}► {child[child_summary_field]}{Colors.RESET}")

        for field in child_display_fields:
            if field == child_summary_field:
                continue
            if field in child and child[field]:
                display_name = field.replace('_', ' ').title()
                print(f"     {display_name}: {child[field]}")
        print()

    print("=" * 80)
    print()
    print(f"Select 1-{len(all_children)}, or 'r' to retry")
    print()

    while True:
        user_input = input("> ").strip()

        if not user_input:
            print("Please select an option")
            continue

        if user_input.lower() == 'r':
            # Handle retry
            feedback = get_retry_feedback()
            # Return retry with feedback
            return {
                "value": None,
                "selected_indices": [],
                "selected_options": [{"id": "retry", "metadata": {"is_retry": True}}],
                "custom_value": feedback,
                "cancelled": False
            }

        try:
            selection = int(user_input)
            if 1 <= selection <= len(all_children):
                idx = selection - 1
                opt = options[idx] if idx < len(options) else {}
                return {
                    "value": opt.get('label'),
                    "selected_indices": [idx],
                    "selected_options": [opt] if opt else [],
                    "cancelled": False
                }
            print(f"Please enter a number between 1 and {len(all_children)}")
        except ValueError:
            print("Invalid input. Please enter a number or 'r'")


def get_retry_feedback() -> str:
    """Get feedback for retry. Returns empty string to let server use workflow config."""
    print()
    print("-" * 60)
    print("Retry Options:")
    print(f"  {Colors.YELLOW}1.{Colors.RESET} Provide feedback")
    print(f"  {Colors.DIM}Enter - Continue without feedback{Colors.RESET}")
    print("-" * 60)

    choice = input("> ").strip()

    if choice == "1":
        print()
        print("Enter your feedback (what you'd like different):")
        print(f"{Colors.DIM}(Press Enter twice to finish){Colors.RESET}")
        print()

        lines = []
        try:
            while True:
                line = input("> ")
                if not line:
                    break
                lines.append(line)
        except EOFError:
            pass

        feedback = '\n'.join(lines).strip()
        if feedback:
            print(f"{Colors.GREEN}✓ Feedback recorded{Colors.RESET}")
            return feedback
        else:
            print(f"{Colors.DIM}No feedback provided, server will use workflow default{Colors.RESET}")
            return ""
    else:
        print(f"{Colors.DIM}Retrying with workflow default feedback...{Colors.RESET}")
        return ""


def handle_interaction(request: Dict) -> Dict:
    """Route to appropriate interaction handler"""
    interaction_type = request.get('interaction_type', 'text_input')

    handlers = {
        'text_input': handle_text_input,
        'confirm': handle_confirm,
        'select_from_list': handle_select_from_list,
        'select_from_structured': handle_select_from_structured,
    }

    handler = handlers.get(interaction_type, handle_text_input)
    return handler(request)


# =============================================================================
# Workflow Client
# =============================================================================

class DirectWorkflowClient:
    """Client that uses WorkflowProcessor directly (no HTTP)"""

    def __init__(self, mongo_uri: str = "mongodb://localhost:27017", db_name: str = "workflow_db"):
        from .database_provider import DatabaseProvider
        from .workflow_processor import WorkflowProcessor

        self.db = DatabaseProvider(connection_string=mongo_uri, database_name=db_name)
        self.processor = WorkflowProcessor(self.db)

    def start(self, project_path: str, workflow_path: str, ai_config_path: str = None, force_new: bool = False) -> Dict:
        ai_config = {}
        if ai_config_path:
            ai_config = self._load_ai_config(ai_config_path)

        response = self.processor.start_workflow(
            project_path=project_path,
            workflow_path=workflow_path,
            ai_config=ai_config,
            force_new=force_new
        )
        return response.model_dump()

    def respond(self, workflow_id: str, interaction_id: str, response: Dict) -> Dict:
        from .models import InteractionResponseData

        response_data = InteractionResponseData(**response)
        result = self.processor.respond(workflow_id, interaction_id, response_data)
        return result.model_dump()

    def retry(self, workflow_id: str, target_module: str, feedback: str = None) -> Dict:
        result = self.processor.retry(workflow_id, target_module, feedback)
        return result.model_dump()

    def _load_ai_config(self, path: str) -> Dict:
        if not os.path.exists(path):
            return {}

        with open(path, 'r') as f:
            config = json.load(f)

        # Read API key from file if specified
        if 'api_key_file' in config:
            api_key_file = config['api_key_file']
            if os.path.exists(api_key_file):
                with open(api_key_file, 'r') as f:
                    api_key = f.read().strip()

                provider = config.get('provider', 'openai')
                if provider == 'openai':
                    config['openai_api_key'] = api_key
                    os.environ['OPENAI_API_KEY'] = api_key
                elif provider == 'anthropic':
                    config['anthropic_api_key'] = api_key
                    os.environ['ANTHROPIC_API_KEY'] = api_key

        return config

    def close(self):
        self.db.close()


class HTTPWorkflowClient:
    """Client that connects to workflow API server via HTTP"""

    def __init__(self, api_url: str = "http://localhost:8000"):
        import requests
        self.api_url = api_url.rstrip('/')
        self.session = requests.Session()

    def start(self, project_path: str, workflow_path: str, ai_config_path: str = None, force_new: bool = False) -> Dict:
        response = self.session.post(
            f"{self.api_url}/workflow/start",
            json={
                "project_path": project_path,
                "workflow_path": workflow_path,
                "ai_config_path": ai_config_path,
                "force_new": force_new
            }
        )
        response.raise_for_status()
        return response.json()

    def respond(self, workflow_id: str, interaction_id: str, response: Dict) -> Dict:
        result = self.session.post(
            f"{self.api_url}/workflow/respond",
            json={
                "workflow_id": workflow_id,
                "interaction_id": interaction_id,
                "response": response
            }
        )
        result.raise_for_status()
        return result.json()

    def retry(self, workflow_id: str, target_module: str, feedback: str = None) -> Dict:
        result = self.session.post(
            f"{self.api_url}/workflow/retry",
            json={
                "workflow_id": workflow_id,
                "target_module": target_module,
                "feedback": feedback
            }
        )
        result.raise_for_status()
        return result.json()

    def close(self):
        self.session.close()


# =============================================================================
# Main CLI Loop
# =============================================================================

def run_workflow_cli(
    project_path: str,
    workflow_path: str,
    ai_config_path: str = None,
    api_url: str = None,
    force_new: bool = False,
    verbose: bool = False
):
    """
    Run workflow with CLI interaction.

    Args:
        project_path: Path to project folder
        workflow_path: Path to workflow JSON
        ai_config_path: Path to AI config JSON
        api_url: If provided, use HTTP mode; otherwise direct mode
        force_new: Force new workflow
        verbose: Enable verbose output
    """
    # Create client
    if api_url:
        print(f"Connecting to API at {api_url}...")
        client = HTTPWorkflowClient(api_url)
    else:
        print("Running in direct mode...")
        client = DirectWorkflowClient()

    try:
        # Start workflow
        print(f"Starting workflow for project: {project_path}")
        result = client.start(
            project_path=os.path.abspath(project_path),
            workflow_path=os.path.abspath(workflow_path),
            ai_config_path=os.path.abspath(ai_config_path) if ai_config_path else None,
            force_new=force_new
        )

        workflow_id = result.get('workflow_id')
        print(f"Workflow ID: {workflow_id}")

        # Main loop
        while True:
            status = result.get('status')

            if verbose:
                print(f"\n{Colors.DIM}Status: {status}{Colors.RESET}")

            if status == 'completed':
                print(f"\n{Colors.GREEN}Workflow completed successfully!{Colors.RESET}")
                break

            if status == 'error':
                error = result.get('error', 'Unknown error')
                print(f"\n{Colors.RED}Error: {error}{Colors.RESET}")
                break

            if status == 'awaiting_input':
                interaction = result.get('interaction_request')
                if not interaction:
                    print(f"{Colors.RED}No interaction request in response{Colors.RESET}")
                    break

                # Handle interaction
                try:
                    response = handle_interaction(interaction)
                except KeyboardInterrupt:
                    print("\n\nCancelled by user")
                    break

                # Check if this was a retry
                is_retry = any(
                    opt.get('metadata', {}).get('is_retry')
                    for opt in response.get('selected_options', [])
                )

                if is_retry:
                    # This is a retry - need to get the target module and feedback
                    # For now, just respond normally - the API will detect retry
                    pass

                # Send response
                result = client.respond(
                    workflow_id=workflow_id,
                    interaction_id=interaction.get('interaction_id'),
                    response=response
                )

            else:
                # Unknown status
                print(f"{Colors.YELLOW}Unknown status: {status}{Colors.RESET}")
                if verbose:
                    print(json.dumps(result, indent=2))
                break

    except KeyboardInterrupt:
        print("\n\nWorkflow interrupted")
    except Exception as e:
        print(f"\n{Colors.RED}Error: {e}{Colors.RESET}")
        if verbose:
            import traceback
            traceback.print_exc()
    finally:
        client.close()


# =============================================================================
# Entry Point
# =============================================================================

def main():
    parser = argparse.ArgumentParser(description="Workflow CLI Client")
    parser.add_argument("--project", "-p", required=True, help="Project folder path")
    parser.add_argument("--workflow", "-w", required=True, help="Workflow JSON path")
    parser.add_argument("--ai-config", "-c", help="AI config JSON path")
    parser.add_argument("--api-url", help="API server URL (omit for direct mode)")
    parser.add_argument("--force-new", "-f", action="store_true", help="Force new workflow")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose output")

    args = parser.parse_args()

    run_workflow_cli(
        project_path=args.project,
        workflow_path=args.workflow,
        ai_config_path=args.ai_config,
        api_url=args.api_url,
        force_new=args.force_new,
        verbose=args.verbose
    )


if __name__ == "__main__":
    main()
