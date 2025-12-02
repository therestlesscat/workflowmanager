"""
TUI Interaction Handlers - Console-based implementations.

This module provides:
1. CLIInteractionHandler - Console-based interaction rendering
2. APIInteractionHandler - For web API mode (stores request, returns control)
3. EventRenderer - Renders WorkflowEvents with colors to console
4. run_workflow_cli() - Event-driven CLI workflow runner (generator-based)
5. run_workflow_api() - REST API workflow runner (stateless, MongoDB-backed)

These implementations import the base class from the modular engine.
"""

from typing import Dict, Any, Optional, List, Generator

# Import from modular engine
import sys
import os

# Set up paths - modular/ needs to be in path for engine.xxx imports to work
_script_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_modular_path = os.path.join(_script_dir, 'modular')
if _modular_path not in sys.path:
    sys.path.insert(0, _modular_path)
if _script_dir not in sys.path:
    sys.path.insert(0, _script_dir)

from engine.module_interface import (
    InteractionType,
    InteractionRequest,
    InteractionResponse,
    SelectOption,
    WorkflowEvent,
    EventType,
    MessageLevel
)
from engine.interaction_handler import InteractionHandler


# ============================================================================
# Color/Style Constants for Console Output
# ============================================================================

# ANSI color codes
class Colors:
    """ANSI escape codes for terminal colors"""
    RESET = '\033[0m'
    BOLD = '\033[1m'
    DIM = '\033[2m'

    # Foreground colors
    BLACK = '\033[30m'
    RED = '\033[31m'
    GREEN = '\033[32m'
    YELLOW = '\033[33m'
    BLUE = '\033[34m'
    MAGENTA = '\033[35m'
    CYAN = '\033[36m'
    WHITE = '\033[37m'
    GRAY = '\033[90m'

    # Bright colors
    BRIGHT_RED = '\033[91m'
    BRIGHT_GREEN = '\033[92m'
    BRIGHT_YELLOW = '\033[93m'
    BRIGHT_BLUE = '\033[94m'
    BRIGHT_MAGENTA = '\033[95m'
    BRIGHT_CYAN = '\033[96m'
    BRIGHT_WHITE = '\033[97m'


# Map MessageLevel to colors
LEVEL_COLORS = {
    MessageLevel.DEBUG: Colors.GRAY,
    MessageLevel.INFO: Colors.RESET,
    MessageLevel.SUCCESS: Colors.GREEN,
    MessageLevel.WARNING: Colors.YELLOW,
    MessageLevel.ERROR: Colors.RED,
    MessageLevel.HEADER: Colors.BOLD + Colors.CYAN,
    MessageLevel.MUTED: Colors.DIM,
}


# ============================================================================
# Event Renderer - Renders WorkflowEvents to Console
# ============================================================================

class EventRenderer:
    """
    Renders WorkflowEvents to console with colors.

    This class handles the display of all event types, applying appropriate
    colors and formatting based on the event's message level.
    """

    def __init__(self, use_colors: bool = True, verbose: bool = False):
        """
        Initialize the event renderer.

        Args:
            use_colors: Whether to use ANSI colors (disable for piped output)
            verbose: Whether to show DEBUG level messages
        """
        self.use_colors = use_colors
        self.verbose = verbose

        # Check if stdout supports colors
        if use_colors:
            try:
                import sys
                self.use_colors = hasattr(sys.stdout, 'isatty') and sys.stdout.isatty()
            except Exception:
                self.use_colors = False

    def _colorize(self, text: str, level: MessageLevel) -> str:
        """Apply color to text based on message level."""
        if not self.use_colors:
            return text

        color = LEVEL_COLORS.get(level, '')
        if color:
            return f"{color}{text}{Colors.RESET}"
        return text

    def render(self, event: WorkflowEvent) -> None:
        """
        Render a workflow event to console.

        Args:
            event: The WorkflowEvent to render
        """
        # Skip DEBUG if not verbose
        if event.level == MessageLevel.DEBUG and not self.verbose:
            return

        # Route to specific renderer based on event type
        renderers = {
            EventType.MESSAGE: self._render_message,
            EventType.PROGRESS: self._render_progress,
            EventType.STATUS: self._render_status,
            EventType.MODULE_START: self._render_module_start,
            EventType.MODULE_COMPLETE: self._render_module_complete,
            EventType.MODULE_ERROR: self._render_module_error,
            EventType.WORKFLOW_START: self._render_workflow_start,
            EventType.WORKFLOW_COMPLETE: self._render_workflow_complete,
            EventType.WORKFLOW_ERROR: self._render_workflow_error,
            EventType.NEEDS_INPUT: self._render_needs_input,
            EventType.DATA_SAVED: self._render_data_saved,
            EventType.DATA_LOADED: self._render_data_loaded,
        }

        renderer = renderers.get(event.event_type, self._render_message)
        renderer(event)

    def _render_message(self, event: WorkflowEvent) -> None:
        """Render a simple message event."""
        if event.message:
            print(self._colorize(event.message, event.level))

    def _render_progress(self, event: WorkflowEvent) -> None:
        """Render a progress event."""
        progress_bar = f"[{event.current_step}/{event.total_steps}]"
        message = f"{progress_bar} {event.step_name}"
        print(self._colorize(message, MessageLevel.HEADER))

    def _render_status(self, event: WorkflowEvent) -> None:
        """Render a status change event."""
        print(self._colorize(f"Status: {event.message}", event.level))

    def _render_module_start(self, event: WorkflowEvent) -> None:
        """Render module start event."""
        separator = "─" * 80
        print(self._colorize(separator, MessageLevel.MUTED))
        print(self._colorize(event.message, MessageLevel.HEADER))
        if event.module_name:
            print(self._colorize(event.module_name, MessageLevel.MUTED))

    def _render_module_complete(self, event: WorkflowEvent) -> None:
        """Render module completion event."""
        print(self._colorize(f"✓ {event.message}", MessageLevel.SUCCESS))

    def _render_module_error(self, event: WorkflowEvent) -> None:
        """Render module error event."""
        print(self._colorize(f"✗ {event.message}", MessageLevel.ERROR))
        if event.error:
            print(self._colorize(f"  Error: {event.error}", MessageLevel.ERROR))

    def _render_workflow_start(self, event: WorkflowEvent) -> None:
        """Render workflow start event."""
        separator = "=" * 80
        print(self._colorize(separator, MessageLevel.HEADER))
        print(self._colorize(f"Starting workflow: {event.message}", MessageLevel.HEADER))
        print(self._colorize(separator, MessageLevel.HEADER))
        print()

    def _render_workflow_complete(self, event: WorkflowEvent) -> None:
        """Render workflow completion event."""
        separator = "=" * 80
        print()
        print(self._colorize(separator, MessageLevel.SUCCESS))
        print(self._colorize(event.message, MessageLevel.SUCCESS))
        print(self._colorize(separator, MessageLevel.SUCCESS))

    def _render_workflow_error(self, event: WorkflowEvent) -> None:
        """Render workflow error event."""
        separator = "=" * 80
        print()
        print(self._colorize(separator, MessageLevel.ERROR))
        print(self._colorize(event.message, MessageLevel.ERROR))
        print(self._colorize(separator, MessageLevel.ERROR))

    def _render_needs_input(self, event: WorkflowEvent) -> None:
        """Render needs-input event (just a placeholder, actual input handled elsewhere)."""
        # The actual interaction rendering is handled by CLIInteractionHandler
        # This is just a marker that input is needed
        pass

    def _render_data_saved(self, event: WorkflowEvent) -> None:
        """Render data saved event."""
        print(self._colorize(f"💾 {event.message}", MessageLevel.MUTED))

    def _render_data_loaded(self, event: WorkflowEvent) -> None:
        """Render data loaded event."""
        print(self._colorize(f"📂 {event.message}", MessageLevel.MUTED))


# ============================================================================
# CLI Workflow Runner - Event-Driven
# ============================================================================

def load_ai_config(config_path: str) -> dict:
    """
    Load AI configuration from JSON file.

    Args:
        config_path: Path to ai_config.json

    Returns:
        Dictionary containing AI config
    """
    import json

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


def run_workflow_cli(
    workflow_path: str,
    project_folder: str,
    ai_config_path: Optional[str] = None,
    status_port: Optional[int] = None,
    verbose: bool = False,
    use_colors: bool = True
) -> bool:
    """
    Run a workflow using the event-driven CLI interface.

    This function:
    1. Creates a WorkflowManager
    2. Gets the event generator via run_iter()
    3. Iterates over events, rendering each one
    4. Handles NEEDS_INPUT events by collecting user input
    5. Returns the final success/failure status

    Args:
        workflow_path: Path to workflow JSON file
        project_folder: Path to project output folder
        ai_config_path: Path to AI config file (default: ai_config.json in project folder)
        status_port: Optional port for status server
        verbose: Enable verbose output
        use_colors: Enable colored output

    Returns:
        True if workflow completed successfully, False otherwise
    """
    from datetime import datetime

    # Path setup already done at module load time (top of file)
    from engine.workflow_manager import WorkflowManager
    from engine.console_router import get_console_router

    # Create renderer and interaction handler
    renderer = EventRenderer(use_colors=use_colors, verbose=verbose)
    interaction_handler = CLIInteractionHandler()

    # Start console router so timer display works during API calls
    console_router = get_console_router()
    console_router.start()

    # Set up project folder
    os.makedirs(project_folder, exist_ok=True)
    ws_folder = os.path.join(project_folder, 'ws')
    os.makedirs(ws_folder, exist_ok=True)

    # Resolve AI config path
    if ai_config_path is None:
        ai_config_path = 'ai_config.json'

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
        return False
    except Exception as e:
        print(f"Error loading AI config: {e}")
        return False

    # Set API keys as environment variables
    if 'openai_api_key' in ai_config:
        os.environ['OPENAI_API_KEY'] = ai_config['openai_api_key']
    if 'anthropic_api_key' in ai_config:
        os.environ['ANTHROPIC_API_KEY'] = ai_config['anthropic_api_key']

    # Generate session timestamp
    session_timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

    # Create workflow manager
    manager = WorkflowManager(
        workflow_path=workflow_path,
        state_path=os.path.join(ws_folder, 'workflow_state.json'),
        services={
            'ai_config': ai_config,
            'project_folder': project_folder,
            'ws_folder': ws_folder,
            'session_timestamp': session_timestamp,
            'verbose': verbose,
        },
        status_port=status_port,
        project_folder=project_folder
    )

    # Get event generator
    gen = manager.run_iter()

    try:
        event = next(gen)
        while True:
            if event is None:
                # Generator yielded None, get next event
                event = next(gen)
                continue

            if event.event_type == EventType.NEEDS_INPUT:
                # Render any pending messages
                renderer.render(event)

                # Get interaction request from event
                request = event.interaction_request
                if request:
                    # Use CLI handler to collect response
                    response = interaction_handler.handle(request)

                    # Send response back to generator and get next event
                    event = gen.send(response)
                else:
                    # No request, just continue
                    event = next(gen)
            else:
                # Render the event
                renderer.render(event)
                event = next(gen)

    except StopIteration as e:
        # Workflow completed
        console_router.stop()
        return e.value

    except KeyboardInterrupt:
        print("\nWorkflow interrupted by user")
        console_router.stop()
        manager.cleanup_status_client(success=False)
        return False

    except Exception as e:
        print(f"\nError: {e}")
        import traceback
        traceback.print_exc()
        console_router.stop()
        return False


# ============================================================================
# HTTP API Client Workflow Runner
# ============================================================================

def _debug_log(message: str, verbose: bool):
    """Print debug message if verbose mode is enabled"""
    if verbose:
        print(f"{Colors.DIM}[DEBUG] {message}{Colors.RESET}")


def _debug_request(method: str, url: str, request_body: dict, verbose: bool):
    """Log API request details in verbose mode"""
    if verbose:
        import json
        print()
        print(f"{Colors.CYAN}{'=' * 60}{Colors.RESET}")
        print(f"{Colors.CYAN}[API REQUEST] {method} {url}{Colors.RESET}")
        print(f"{Colors.DIM}Request body:{Colors.RESET}")
        # Pretty print but limit long content
        body_str = json.dumps(request_body, indent=2, default=str)
        if len(body_str) > 2000:
            body_str = body_str[:2000] + "\n... (truncated)"
        print(f"{Colors.DIM}{body_str}{Colors.RESET}")
        print(f"{Colors.CYAN}{'=' * 60}{Colors.RESET}")


def _debug_response(status_code: int, response_body: dict, elapsed_ms: float, time_since_user_ms: float, verbose: bool):
    """Log API response details in verbose mode"""
    if verbose:
        import json
        print()
        print(f"{Colors.YELLOW}{'=' * 60}{Colors.RESET}")
        print(f"{Colors.YELLOW}[API RESPONSE] Status: {status_code}{Colors.RESET}")
        print(f"{Colors.YELLOW}Request time: {elapsed_ms:.0f}ms | Time since user response: {time_since_user_ms:.0f}ms{Colors.RESET}")
        print(f"{Colors.DIM}Response body:{Colors.RESET}")
        # Pretty print but limit long content (especially options arrays)
        body_str = json.dumps(response_body, indent=2, default=str)
        if len(body_str) > 3000:
            body_str = body_str[:3000] + "\n... (truncated)"
        print(f"{Colors.DIM}{body_str}{Colors.RESET}")
        print(f"{Colors.YELLOW}{'=' * 60}{Colors.RESET}")
        print()


def _make_request_with_timer(session, method: str, url: str, message: str = "Processing", **kwargs):
    """
    Make an HTTP request while showing a timer on the console.

    Args:
        session: requests.Session instance
        method: 'get' or 'post'
        url: URL to request
        message: Message to show with timer
        **kwargs: Additional arguments to pass to session.get/post

    Returns:
        Response object
    """
    import threading
    import time

    start_time = time.time()
    timer_running = threading.Event()
    timer_running.set()
    response_holder = [None]
    error_holder = [None]

    def show_timer():
        while timer_running.is_set():
            elapsed = time.time() - start_time
            # Use carriage return to update the same line
            print(f"\r{Colors.CYAN}{message}... {elapsed:.1f}s{Colors.RESET}", end='', flush=True)
            time.sleep(0.1)

    def make_request():
        try:
            if method.lower() == 'post':
                response_holder[0] = session.post(url, **kwargs)
            else:
                response_holder[0] = session.get(url, **kwargs)
        except Exception as e:
            error_holder[0] = e

    # Start timer thread
    timer_thread = threading.Thread(target=show_timer, daemon=True)
    timer_thread.start()

    # Start request thread
    request_thread = threading.Thread(target=make_request, daemon=True)
    request_thread.start()

    # Wait for request to complete
    request_thread.join()

    # Stop timer
    timer_running.clear()
    timer_thread.join(timeout=0.5)

    # Clear the timer line
    print("\r" + " " * 60 + "\r", end='', flush=True)

    if error_holder[0]:
        raise error_holder[0]

    return response_holder[0]


def run_workflow_http(
    workflow_path: str,
    project_folder: str,
    server_url: str = "http://localhost:8000",
    ai_config_path: Optional[str] = None,
    verbose: bool = False,
    use_colors: bool = True,
    force_new: bool = False
) -> bool:
    """
    Run a workflow using the HTTP REST API.

    This function connects to a running server (started via server.py) and
    interacts with it via HTTP calls. All workflow state is managed server-side.

    Args:
        workflow_path: Path to workflow JSON file
        project_folder: Path to project output folder
        server_url: URL of the workflow API server
        ai_config_path: Path to AI config file
        verbose: Enable verbose output (includes API request/response logging)
        use_colors: Enable colored output
        force_new: Force new workflow even if one exists

    Returns:
        True if workflow completed successfully, False otherwise
    """
    import requests
    import json
    import time

    # Create a session for connection pooling (reuses TCP connections)
    session = requests.Session()

    # Resolve paths
    workflow_path = os.path.abspath(workflow_path)
    project_folder = os.path.abspath(project_folder)

    # Resolve AI config path
    if ai_config_path is None:
        ai_config_path = 'ai_config.json'
    if not os.path.isabs(ai_config_path):
        if os.path.exists(ai_config_path):
            ai_config_path = os.path.abspath(ai_config_path)
        else:
            ai_config_path = os.path.join(project_folder, ai_config_path)

    # Check server is running
    try:
        health = session.get(f"{server_url}/health", timeout=5)
        if health.status_code != 200:
            print(f"Error: Server at {server_url} returned status {health.status_code}")
            return False
        print(f"Connected to server at {server_url}")
    except requests.exceptions.ConnectionError:
        print(f"Error: Cannot connect to server at {server_url}")
        print("Make sure the server is running: python server.py")
        return False

    # Create interaction handler
    interaction_handler = CLIInteractionHandler()

    try:
        # Check for existing workflow if not forcing new
        if not force_new:
            try:
                check_response = session.get(
                    f"{server_url}/workflow/check",
                    params={"project_path": project_folder},
                    timeout=5
                )
                if check_response.status_code == 200:
                    check_result = check_response.json()
                    if check_result.get("exists"):
                        wf_id = check_result.get("workflow_id", "")[:8]
                        wf_status = check_result.get("status", "unknown")
                        wf_step = check_result.get("current_step", "unknown")
                        wf_module = check_result.get("current_module", "unknown")

                        print()
                        print("=" * 80)
                        print(f"Resume detected - Workflow: {wf_id}...")
                        print(f"  Status: {wf_status}")
                        print(f"  Current step: {wf_step}")
                        print(f"  Current module: {wf_module}")
                        print("=" * 80)
                        print()

                        while True:
                            choice = input("Enter 'r' to resume, 'f' for fresh start: ").strip().lower()
                            if choice == 'r':
                                print("Resuming workflow...")
                                break
                            elif choice == 'f':
                                print("Starting fresh workflow...")
                                force_new = True
                                break
                            else:
                                print("Invalid choice. Please enter 'r' or 'f'.")
            except Exception as e:
                # If check fails, continue without prompting
                if verbose:
                    print(f"Could not check for existing workflow: {e}")

        # Start workflow
        print(f"\nStarting workflow for project: {project_folder}")
        print("=" * 80)

        start_request = {
            "project_path": project_folder,
            "workflow_path": workflow_path,
            "ai_config_path": ai_config_path,
            "force_new": force_new
        }

        # Track time since last user response (starts from workflow start)
        last_user_response_time = time.time()

        _debug_request("POST", f"{server_url}/workflow/start", start_request, verbose)
        request_start = time.time()

        response = _make_request_with_timer(
            session, 'post', f"{server_url}/workflow/start",
            message="Starting workflow",
            json=start_request,
            timeout=300  # 5 min timeout for long operations
        )

        elapsed_ms = (time.time() - request_start) * 1000
        time_since_user_ms = (time.time() - last_user_response_time) * 1000

        if response.status_code != 200:
            _debug_response(response.status_code, {"error": response.text}, elapsed_ms, time_since_user_ms, verbose)
            print(f"Error starting workflow: {response.text}")
            return False

        result = response.json()
        _debug_response(response.status_code, result, elapsed_ms, time_since_user_ms, verbose)

        workflow_id = result.get("workflow_id")
        print(f"Workflow ID: {workflow_id}")
        print()

        # Main loop
        while True:
            status = result.get("status")

            if verbose:
                print(f"{Colors.DIM}[Status: {status}]{Colors.RESET}")

            if status == "completed":
                print()
                print("=" * 80)
                print(f"{Colors.GREEN}Workflow completed successfully!{Colors.RESET}")
                print("=" * 80)
                return True

            if status == "error":
                error = result.get("error") or "Unknown error"
                print()
                print("=" * 80)
                print(f"{Colors.RED}Workflow error: {error}{Colors.RESET}")
                print("=" * 80)
                return False

            if status == "awaiting_input":
                interaction = result.get("interaction_request")
                if not interaction:
                    print(f"{Colors.RED}No interaction request in response{Colors.RESET}")
                    return False

                # Convert dict to API model for the converter
                from api.models import InteractionRequest as APIInteractionRequest, SelectOption as APISelectOption

                # Build options
                options = [
                    APISelectOption(**opt) for opt in interaction.get("options", [])
                ]
                extra_options = [
                    APISelectOption(**opt) for opt in interaction.get("extra_options", [])
                ]

                api_request = APIInteractionRequest(
                    interaction_id=interaction.get("interaction_id", ""),
                    interaction_type=interaction.get("interaction_type", "text_input"),
                    title=interaction.get("title", ""),
                    prompt=interaction.get("prompt", ""),
                    description=interaction.get("description", ""),
                    options=options,
                    min_selections=interaction.get("min_selections", 1),
                    max_selections=interaction.get("max_selections", 1),
                    allow_custom=interaction.get("allow_custom", False),
                    default_selection=interaction.get("default_selection"),
                    groups=interaction.get("groups", {}),
                    display_data=interaction.get("display_data", {}),
                    multiline=interaction.get("multiline", False),
                    placeholder=interaction.get("placeholder", ""),
                    default_value=interaction.get("default_value", ""),
                    allow_empty=interaction.get("allow_empty", False),
                    context=interaction.get("context", {}),
                    extra_options=extra_options
                )

                # Convert API model to engine model for the handler
                engine_request = _convert_api_to_engine_request(api_request)

                # Handle interaction using existing CLI handler
                try:
                    user_response = interaction_handler.handle(engine_request)
                except KeyboardInterrupt:
                    print("\n\nCancelled by user")
                    return False

                # Convert response to API format
                api_response = _convert_engine_to_api_response(user_response)

                # Record time of user response for timing
                last_user_response_time = time.time()

                # Send response
                respond_request = {
                    "workflow_id": workflow_id,
                    "interaction_id": interaction.get("interaction_id"),
                    "response": api_response.model_dump()
                }

                _debug_request("POST", f"{server_url}/workflow/respond", respond_request, verbose)
                request_start = time.time()

                # Make request with timer display
                resp = _make_request_with_timer(
                    session, 'post', f"{server_url}/workflow/respond",
                    message="Processing",
                    json=respond_request,
                    timeout=300
                )
                t_post = time.time()

                elapsed_ms = (t_post - request_start) * 1000
                time_since_user_ms = (t_post - last_user_response_time) * 1000

                if verbose:
                    print(f"{Colors.DIM}[DEBUG] request took: {elapsed_ms:.0f}ms{Colors.RESET}")

                if resp.status_code != 200:
                    _debug_response(resp.status_code, {"error": resp.text}, elapsed_ms, time_since_user_ms, verbose)
                    print(f"{Colors.RED}Error sending response: {resp.text}{Colors.RESET}")
                    return False

                t_json_start = time.time()
                result = resp.json()
                t_json_end = time.time()
                if verbose:
                    print(f"{Colors.DIM}[DEBUG] resp.json() took: {(t_json_end-t_json_start)*1000:.0f}ms{Colors.RESET}")

                _debug_response(resp.status_code, result, elapsed_ms, time_since_user_ms, verbose)

            elif status == "processing":
                # Workflow is still processing in background - poll for status
                print(f"{Colors.YELLOW}Workflow is processing...{Colors.RESET}")

                # Poll for completion
                poll_count = 0
                max_polls = 600  # 10 minutes max at 1 second intervals
                while poll_count < max_polls:
                    time.sleep(1)
                    poll_count += 1

                    try:
                        status_resp = session.get(
                            f"{server_url}/workflow/{workflow_id}/status",
                            timeout=30
                        )
                        if status_resp.status_code == 200:
                            status_result = status_resp.json()
                            new_status = status_result.get("status")

                            if new_status != "processing":
                                # Status changed - fetch full response with interaction_request
                                if verbose:
                                    print(f"{Colors.DIM}[Status changed to: {new_status}]{Colors.RESET}")

                                # The status endpoint returns limited info, so we need to
                                # use the full status_result which should have all details
                                result = status_result
                                break
                            else:
                                # Still processing - show progress
                                if poll_count % 10 == 0:  # Every 10 seconds
                                    print(f"{Colors.DIM}Still processing... ({poll_count}s){Colors.RESET}")
                        else:
                            print(f"{Colors.RED}Status poll failed: {status_resp.status_code}{Colors.RESET}")
                            break
                    except Exception as e:
                        print(f"{Colors.RED}Status poll error: {e}{Colors.RESET}")
                        break
                else:
                    # Max polls reached
                    print(f"{Colors.RED}Timeout waiting for workflow to complete{Colors.RESET}")
                    return False

                # Continue with the new status (result was updated in the poll loop)
                continue

            else:
                print(f"{Colors.YELLOW}Unknown status: {status}{Colors.RESET}")
                break

    except KeyboardInterrupt:
        print("\n\nWorkflow interrupted by user")
        return False

    except Exception as e:
        print(f"\n{Colors.RED}Error: {e}{Colors.RESET}")
        if verbose:
            import traceback
            traceback.print_exc()
        return False


def _convert_api_to_engine_request(api_request) -> InteractionRequest:
    """Convert API InteractionRequest model to engine InteractionRequest"""
    from api.models import InteractionType as APIInteractionType

    # Map API interaction type to engine type
    type_map = {
        APIInteractionType.TEXT_INPUT: InteractionType.TEXT_INPUT,
        APIInteractionType.CONFIRM: InteractionType.CONFIRM,
        APIInteractionType.SELECT_FROM_LIST: InteractionType.SELECT_FROM_LIST,
        APIInteractionType.SELECT_FROM_STRUCTURED: InteractionType.SELECT_FROM_STRUCTURED,
        APIInteractionType.REVIEW_GROUPED: InteractionType.REVIEW_GROUPED,
        APIInteractionType.FILE_INPUT: InteractionType.FILE_INPUT,
    }

    engine_type = type_map.get(api_request.interaction_type, InteractionType.TEXT_INPUT)

    # Convert options
    options = [
        SelectOption(
            id=opt.id,
            label=opt.label,
            description=opt.description,
            metadata=opt.metadata
        )
        for opt in api_request.options
    ]

    extra_options = [
        SelectOption(
            id=opt.id,
            label=opt.label,
            description=opt.description,
            metadata=opt.metadata
        )
        for opt in api_request.extra_options
    ]

    return InteractionRequest(
        interaction_type=engine_type,
        interaction_id=api_request.interaction_id,
        title=api_request.title,
        prompt=api_request.prompt,
        description=api_request.description,
        options=options,
        min_selections=api_request.min_selections,
        max_selections=api_request.max_selections,
        allow_custom=api_request.allow_custom,
        default_selection=api_request.default_selection,
        groups=api_request.groups,
        display_data=api_request.display_data,
        multiline=api_request.multiline,
        placeholder=api_request.placeholder,
        default_value=api_request.default_value,
        allow_empty=api_request.allow_empty,
        context=api_request.context,
        extra_options=extra_options
    )


def _convert_engine_to_api_response(engine_response: InteractionResponse):
    """Convert engine InteractionResponse to API InteractionResponseData"""
    from api.models import InteractionResponseData

    return InteractionResponseData(
        value=engine_response.value,
        selected_indices=engine_response.selected_indices,
        selected_options=engine_response.selected_options,
        custom_value=engine_response.custom_value or engine_response.retry_feedback,
        cancelled=engine_response.cancelled,
        retry_requested=engine_response.retry_requested,
        retry_groups=engine_response.retry_groups,
        jump_back_requested=engine_response.jump_back_requested,
        jump_back_target=engine_response.jump_back_target
    )


class CLIInteractionHandler(InteractionHandler):
    """
    CLI-based interaction handler.

    Renders interaction requests to the console and collects user input.
    Uses the router if available for consistent terminal handling.
    """

    def __init__(self, context=None):
        """
        Initialize CLI interaction handler.

        Args:
            context: ExecutionContext with router and logger
        """
        self.context = context
        self.router = getattr(context, 'router', None) if context else None
        self.logger = getattr(context, 'logger', None) if context else None

    def _log(self, message: str):
        """Log a message using logger or print"""
        if self.logger:
            self.logger.info(message)
        else:
            print(message)

    def _log_warning(self, message: str):
        """Log a warning"""
        if self.logger:
            self.logger.warning(message)
        else:
            print(f"Warning: {message}")

    def _prompt(self, prompt: str) -> str:
        """Get user input via router or standard input"""
        if self.router:
            return self.router.prompt(prompt)
        return input(prompt).strip()

    def _prompt_multiline(self, prompt: str) -> str:
        """Get multiline input"""
        if self.router and hasattr(self.router, 'prompt'):
            return self.router.prompt(prompt, multiline=True)

        # Fallback to prompt_toolkit or basic input
        try:
            from prompt_toolkit import prompt as pt_prompt
            from prompt_toolkit.key_binding import KeyBindings

            kb = KeyBindings()

            @kb.add('escape', 'enter')
            @kb.add('c-d')
            def _(event):
                event.current_buffer.validate_and_handle()

            result = pt_prompt(prompt, multiline=True, key_bindings=kb)
            return result.strip()
        except ImportError:
            return input(prompt).strip()

    def _get_retry_feedback(self) -> str:
        """
        Show retry feedback options and collect feedback if requested.

        Returns:
            Feedback string (user-provided or empty for server default)
        """
        self._log("")
        self._log("-" * 60)
        self._log("Retry Options:")
        self._log(f"  {Colors.YELLOW}1.{Colors.RESET} Provide feedback")
        self._log(f"  {Colors.DIM}Enter - Continue without feedback{Colors.RESET}")
        self._log("-" * 60)

        choice = self._prompt("> ").strip()

        if choice == "1":
            self._log("")
            self._log("Enter your feedback (what you'd like different):")
            self._log(f"{Colors.DIM}(Press Escape+Enter or Ctrl+D when done){Colors.RESET}")
            self._log("")

            # Use prompt_toolkit for multiline input
            try:
                from prompt_toolkit import prompt as pt_prompt
                from prompt_toolkit.key_binding import KeyBindings

                kb = KeyBindings()

                @kb.add('escape', 'enter')
                @kb.add('c-d')
                def _(event):
                    event.current_buffer.validate_and_handle()

                feedback = pt_prompt("> ", multiline=True, key_bindings=kb)
                feedback = feedback.strip()

                if feedback:
                    self._log(f"{Colors.GREEN}✓ Feedback recorded{Colors.RESET}")
                    return feedback
                else:
                    self._log(f"{Colors.DIM}No feedback provided, server will use workflow default{Colors.RESET}")
                    return ""

            except ImportError:
                # Fallback to simple input
                feedback = input("> ").strip()
                if feedback:
                    self._log(f"{Colors.GREEN}✓ Feedback recorded{Colors.RESET}")
                    return feedback
                else:
                    return ""
        else:
            # No feedback - server will use workflow's no_feedback_message
            self._log(f"{Colors.DIM}Retrying with workflow default feedback...{Colors.RESET}")
            return ""

    def _get_time_based_color(self, timestamp_str: str) -> str:
        """
        Get color based on how recently the option was used.
        - 0-24h: Magenta (recently used, should avoid)
        - 24-72h: Yellow (moderately recent)
        - 72-120h: Green (good to use again)
        - >120h: Bright green (very safe to reuse)
        """
        if not timestamp_str:
            return Colors.RESET

        try:
            from datetime import datetime
            timestamp = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
            now = datetime.now(timestamp.tzinfo) if timestamp.tzinfo else datetime.now()
            delta = now - timestamp
            hours = delta.total_seconds() / 3600

            if hours < 24:
                return Colors.MAGENTA      # 0-24h - Recently used
            elif hours < 72:
                return Colors.YELLOW       # 24-72h - Moderately recent
            elif hours < 120:
                return Colors.GREEN        # 72-120h - Good to use
            else:
                return Colors.BRIGHT_GREEN  # >120h - Very safe to reuse
        except:
            return Colors.RESET

    def _hex_to_ansi_swatch(self, hex_color: str) -> str:
        """Convert HEX color to ANSI colored block for terminal display"""
        if not hex_color:
            return "  "  # Empty swatch
        try:
            hex_color = hex_color.lstrip('#')
            r = int(hex_color[0:2], 16)
            g = int(hex_color[2:4], 16)
            b = int(hex_color[4:6], 16)
            ansi_color = f"\033[48;2;{r};{g};{b}m"
            reset = "\033[0m"
            return f"{ansi_color}  {reset}"
        except (ValueError, IndexError):
            return "  "

    # ========================================================================
    # Schema-based rendering helpers
    # ========================================================================

    def _render_schema_based(self, data: Any, schema: dict, indent: int = 0) -> List[dict]:
        """
        Render data according to JSON Schema with display hints.
        Returns list of selectable items with their indices.

        Schema extensions:
        - display: true/false - whether to show this field
        - display_label: string - label to show
        - selectable: true/false - whether this array can be selected from

        Returns list of dicts: [{indices: [x, y], display_text: "...", data: {...}}, ...]
        """
        selectable_items = []
        schema_type = schema.get('type')
        prefix = "  " * indent

        if schema_type == 'object':
            properties = schema.get('properties', {})

            # Find arrays to process
            for key, prop_schema in properties.items():
                if prop_schema.get('type') == 'array' and prop_schema.get('display', True):
                    array_data = data.get(key, []) if isinstance(data, dict) else []
                    items_schema = prop_schema.get('items', {})
                    is_selectable = prop_schema.get('selectable', False)
                    display_label = prop_schema.get('display_label', key.replace('_', ' ').title())

                    for i, item in enumerate(array_data):
                        # Render this item
                        item_text = self._render_schema_item(item, items_schema, indent)

                        if is_selectable:
                            selectable_items.append({
                                'indices': [i],
                                'display_text': item_text,
                                'data': item,
                                'parent_label': display_label,
                                'parent_index': i
                            })
                        else:
                            # Check for nested selectable arrays
                            nested_items = self._find_nested_selectable(item, items_schema, [i], indent + 1)
                            selectable_items.extend(nested_items)

        elif schema_type == 'array':
            items_schema = schema.get('items', {})
            is_selectable = schema.get('selectable', False)
            array_data = data if isinstance(data, list) else []

            for i, item in enumerate(array_data):
                item_text = self._render_schema_item(item, items_schema, indent)

                if is_selectable:
                    selectable_items.append({
                        'indices': [i],
                        'display_text': item_text,
                        'data': item
                    })
                else:
                    nested_items = self._find_nested_selectable(item, items_schema, [i], indent + 1)
                    selectable_items.extend(nested_items)

        return selectable_items

    def _find_nested_selectable(self, data: Any, schema: dict, parent_indices: List[int], indent: int) -> List[dict]:
        """Find nested selectable arrays within an item."""
        selectable_items = []

        if schema.get('type') != 'object':
            return selectable_items

        properties = schema.get('properties', {})

        for key, prop_schema in properties.items():
            if prop_schema.get('type') == 'array':
                array_data = data.get(key, []) if isinstance(data, dict) else []
                items_schema = prop_schema.get('items', {})
                is_selectable = prop_schema.get('selectable', False)

                if is_selectable:
                    for i, item in enumerate(array_data):
                        item_text = self._render_schema_item(item, items_schema, indent)
                        selectable_items.append({
                            'indices': parent_indices + [i],
                            'display_text': item_text,
                            'data': item,
                            'parent_data': data,
                            'parent_indices': parent_indices
                        })
                else:
                    # Go deeper
                    for i, item in enumerate(array_data):
                        nested = self._find_nested_selectable(item, items_schema, parent_indices + [i], indent + 1)
                        selectable_items.extend(nested)

        return selectable_items

    def _render_schema_item(self, item: Any, schema: dict, indent: int) -> str:
        """Render a single item according to its schema."""
        lines = []
        prefix = "  " * indent

        if schema.get('type') == 'object':
            properties = schema.get('properties', {})

            for key, prop_schema in properties.items():
                if not prop_schema.get('display', False):
                    continue
                if prop_schema.get('type') == 'array':
                    continue  # Skip arrays in item display

                value = item.get(key, '') if isinstance(item, dict) else ''
                if value:
                    display_label = prop_schema.get('display_label', key.replace('_', ' ').title())
                    lines.append(f"{prefix}{display_label}: {value}")

        elif isinstance(item, str):
            lines.append(f"{prefix}{item}")
        else:
            lines.append(f"{prefix}{str(item)}")

        return '\n'.join(lines)

    def _display_schema_data(self, data: Any, schema: dict, multi_select: bool = False) -> List[dict]:
        """
        Display data according to schema and return list of selectable items.
        """
        selectable_items = []
        schema_type = schema.get('type')

        if schema_type == 'object':
            properties = schema.get('properties', {})

            for key, prop_schema in properties.items():
                if prop_schema.get('type') != 'array':
                    continue
                if not prop_schema.get('display', True):
                    continue

                array_data = data.get(key, []) if isinstance(data, dict) else []
                items_schema = prop_schema.get('items', {})
                is_selectable = prop_schema.get('selectable', False)
                display_label = prop_schema.get('display_label', key.replace('_', ' ').title())

                # Check if this array has nested selectable children
                has_nested_selectable = self._has_nested_selectable(items_schema)

                for parent_idx, parent_item in enumerate(array_data):
                    # Display parent header
                    self._log("")
                    if parent_idx > 0:
                        self._log("-" * 60)
                    self._log(f"{Colors.BOLD}{display_label} {parent_idx + 1}:{Colors.RESET}")

                    # Display parent fields
                    self._display_schema_fields(parent_item, items_schema, indent=1)

                    if is_selectable and not has_nested_selectable:
                        # Parent level is selectable
                        selectable_items.append({
                            'indices': [parent_idx],
                            'data': parent_item,
                            'label': f"{display_label} {parent_idx + 1}"
                        })
                    elif has_nested_selectable:
                        # Find and display nested selectable items
                        child_items = self._display_nested_selectable(
                            parent_item, items_schema, [parent_idx], len(selectable_items) + 1
                        )
                        selectable_items.extend(child_items)

        elif schema_type == 'array':
            # Root is array
            items_schema = schema.get('items', {})
            is_selectable = schema.get('selectable', False)
            array_data = data if isinstance(data, list) else []

            for idx, item in enumerate(array_data):
                if is_selectable:
                    self._log(f"\n{Colors.YELLOW}{len(selectable_items) + 1}.{Colors.RESET}")
                    self._display_schema_fields(item, items_schema, indent=1)
                    selectable_items.append({
                        'indices': [idx],
                        'data': item,
                        'label': f"Item {idx + 1}"
                    })

        return selectable_items

    def _has_nested_selectable(self, schema: dict) -> bool:
        """Check if schema has any nested selectable arrays."""
        if schema.get('type') != 'object':
            return False

        properties = schema.get('properties', {})
        for key, prop_schema in properties.items():
            if prop_schema.get('type') == 'array' and prop_schema.get('selectable'):
                return True
            if prop_schema.get('type') == 'array':
                items_schema = prop_schema.get('items', {})
                if self._has_nested_selectable(items_schema):
                    return True
        return False

    def _display_nested_selectable(self, parent_data: Any, parent_schema: dict,
                                    parent_indices: List[int], start_number: int) -> List[dict]:
        """Display and collect nested selectable items."""
        selectable_items = []

        if parent_schema.get('type') != 'object':
            return selectable_items

        properties = parent_schema.get('properties', {})

        for key, prop_schema in properties.items():
            if prop_schema.get('type') != 'array':
                continue

            array_data = parent_data.get(key, []) if isinstance(parent_data, dict) else []
            items_schema = prop_schema.get('items', {})
            is_selectable = prop_schema.get('selectable', False)
            display_label = prop_schema.get('display_label', key.replace('_', ' ').title())

            if is_selectable:
                self._log("")
                for child_idx, child_item in enumerate(array_data):
                    item_num = start_number + len(selectable_items)
                    self._log(f"  {Colors.YELLOW}{item_num}.{Colors.RESET}")
                    self._display_schema_fields(child_item, items_schema, indent=2)

                    selectable_items.append({
                        'indices': parent_indices + [child_idx],
                        'data': child_item,
                        'parent_data': parent_data,
                        'label': f"{display_label} {child_idx + 1}"
                    })

        return selectable_items

    def _display_schema_fields(self, item: Any, schema: dict, indent: int = 0) -> None:
        """Display fields of an item according to schema."""
        prefix = "  " * indent

        if schema.get('type') != 'object':
            self._log(f"{prefix}{item}")
            return

        properties = schema.get('properties', {})

        for key, prop_schema in properties.items():
            if not prop_schema.get('display', False):
                continue
            if prop_schema.get('type') == 'array':
                continue  # Skip arrays, handled separately

            value = item.get(key, '') if isinstance(item, dict) else ''
            if value:
                display_label = prop_schema.get('display_label', key.replace('_', ' ').title())
                # Highlight if it's a summary/title field
                if 'title' in key.lower() or 'summary' in key.lower():
                    self._log(f"{prefix}{Colors.BRIGHT_CYAN}► {value}{Colors.RESET}")
                else:
                    self._log(f"{prefix}{display_label}: {value}")

    def _render_display_before(self, display_before: dict) -> None:
        """Render display_before content based on its type"""
        if not display_before:
            return

        display_type = display_before.get('type', '')
        data = display_before.get('data', {})

        if display_type == 'elevenlabs_prompts':
            self._render_elevenlabs_prompts(data)
        else:
            # Generic rendering for unknown types
            self._log(f"\n{Colors.CYAN}{'=' * 80}{Colors.RESET}")
            if isinstance(data, dict):
                for key, value in data.items():
                    self._log(f"{key}: {value}")
            else:
                self._log(str(data))
            self._log(f"{Colors.CYAN}{'=' * 80}{Colors.RESET}\n")

    def _render_elevenlabs_prompts(self, data: dict) -> None:
        """Render ElevenLabs prompts in a formatted way"""
        self._log(f"\n{Colors.CYAN}{'=' * 80}{Colors.RESET}")
        self._log(f"{Colors.BOLD}🎼 ELEVENLABS PROMPTS{Colors.RESET}")
        self._log(f"{Colors.CYAN}{'=' * 80}{Colors.RESET}")

        track_title = data.get('track_title', 'Untitled')
        self._log(f"\n{Colors.BOLD}Track Title:{Colors.RESET} {track_title}")

        technical_prompt = data.get('elevenlabs_prompt_technical', '')
        if technical_prompt:
            self._log(f"\n{Colors.YELLOW}--- TECHNICAL PROMPT ---{Colors.RESET}")
            # Word wrap long prompts
            for line in technical_prompt.split('\n'):
                self._log(line)

        theatrical_prompt = data.get('elevenlabs_prompt_theatrical', '')
        if theatrical_prompt:
            self._log(f"\n{Colors.YELLOW}--- THEATRICAL PROMPT ---{Colors.RESET}")
            for line in theatrical_prompt.split('\n'):
                self._log(line)

        self._log("")

    def handle(self, request: InteractionRequest) -> InteractionResponse:
        """Route to appropriate handler based on interaction type"""
        handlers = {
            InteractionType.TEXT_INPUT: self._handle_text_input,
            InteractionType.CONFIRM: self._handle_confirm,
            InteractionType.SELECT_FROM_LIST: self._handle_select_from_list,
            InteractionType.SELECT_FROM_STRUCTURED: self._handle_select_from_structured,
            InteractionType.REVIEW_GROUPED: self._handle_review_grouped,
            InteractionType.RESUME_CHOICE: self._handle_resume_choice,
            InteractionType.RETRY_OPTIONS: self._handle_retry_options,
            InteractionType.FILE_INPUT: self._handle_file_input,
        }

        handler = handlers.get(request.interaction_type)
        if handler:
            return handler(request)

        # Unknown type - return cancelled
        return InteractionResponse(
            interaction_id=request.interaction_id,
            cancelled=True
        )

    def _handle_text_input(self, request: InteractionRequest) -> InteractionResponse:
        """Handle text input interaction"""
        try:
            # Build prompt
            if request.default_value:
                full_prompt = f"{request.prompt} [{request.default_value}]: "
            else:
                full_prompt = f"{request.prompt}: "

            while True:
                if request.multiline:
                    user_input = self._prompt_multiline(full_prompt)
                else:
                    user_input = self._prompt(full_prompt)

                # Check for extra options (like retry triggers)
                if request.extra_options:
                    for opt in request.extra_options:
                        # Check if input matches an extra option
                        if user_input.lower() == opt.id.lower():
                            return InteractionResponse(
                                interaction_id=request.interaction_id,
                                jump_back_requested=True,
                                jump_back_target=opt.id
                            )

                # Use default if empty
                if not user_input and request.default_value:
                    user_input = request.default_value
                    break

                # Validate non-empty if required
                if not user_input and not request.allow_empty:
                    self._log_warning("Input cannot be empty. Please try again.")
                    continue

                break

            return InteractionResponse(
                interaction_id=request.interaction_id,
                value=user_input
            )

        except (KeyboardInterrupt, EOFError):
            return InteractionResponse(
                interaction_id=request.interaction_id,
                cancelled=True
            )

    def _handle_confirm(self, request: InteractionRequest) -> InteractionResponse:
        """Handle confirmation interaction"""
        try:
            # Build prompt suffix
            if request.default_confirm is True:
                suffix = " [Y/n]: "
            elif request.default_confirm is False:
                suffix = " [y/N]: "
            else:
                suffix = " [y/n]: "

            full_prompt = request.prompt + suffix

            while True:
                user_input = self._prompt(full_prompt).lower()

                # Use default if empty
                if not user_input and request.default_confirm is not None:
                    return InteractionResponse(
                        interaction_id=request.interaction_id,
                        value=request.default_confirm
                    )

                if not user_input:
                    self._log_warning("Please answer yes or no.")
                    continue

                if user_input in ['y', 'yes']:
                    return InteractionResponse(
                        interaction_id=request.interaction_id,
                        value=True
                    )
                elif user_input in ['n', 'no']:
                    return InteractionResponse(
                        interaction_id=request.interaction_id,
                        value=False
                    )
                else:
                    self._log_warning("Please answer with 'y' or 'n'.")

        except (KeyboardInterrupt, EOFError):
            return InteractionResponse(
                interaction_id=request.interaction_id,
                cancelled=True
            )

    def _handle_select_from_list(self, request: InteractionRequest) -> InteractionResponse:
        """Handle selection from list interaction"""
        try:
            # Check display settings from request
            display_data = request.display_data or {}
            show_compatibility = display_data.get('show_compatibility', False)
            track_usage = display_data.get('track_usage', False)
            display_before = display_data.get('display_before')

            # Render display_before content if present
            if display_before:
                self._render_display_before(display_before)

            # Display prompt and title
            if request.title:
                self._log(f"\n{request.title}")
            if request.prompt:
                self._log(request.prompt)

            # Display options with colors based on metadata
            for i, opt in enumerate(request.options, 1):
                metadata = opt.metadata or {}

                # Determine color based on compatibility or usage
                color = Colors.RESET
                suffix = ""

                # Compatibility coloring (takes precedence)
                if show_compatibility and 'compatibility' in metadata:
                    compat = metadata['compatibility']
                    color = compat.get('color', Colors.RESET)
                    score = compat.get('score', 0)
                    suffix = f" [{int(score)}%]"

                # Usage time coloring (if no compatibility)
                elif track_usage and 'usage' in metadata:
                    usage = metadata['usage']
                    time_ago = usage.get('time_ago', '')
                    last_used = usage.get('last_used', '')

                    # Get time-based color
                    if last_used:
                        color = self._get_time_based_color(last_used)
                    if time_ago:
                        suffix = f" (last: {time_ago})"

                # Build display line based on display_type (or fallback to key detection)
                display_type = metadata.get('display_type', '')
                paragraph = metadata.get('paragraph', {})
                sentences = paragraph.get('sentences', [])
                color_combo = metadata.get('color_combo', {})

                if display_type == 'paragraph' and sentences:
                    # Display label on first line
                    self._log(f"  {color}{i}. {opt.label}{suffix}{Colors.RESET}")
                    # Display each sentence on its own line, indented
                    for idx, sentence in enumerate(sentences, 1):
                        self._log(f"     {Colors.DIM}[{idx}]{Colors.RESET} {sentence}")
                    self._log("")  # Empty line between paragraphs
                elif display_type == 'color_combo' and color_combo:
                    # Color combination display with swatches
                    font_name = color_combo.get('font_name', 'Unknown')
                    text_color = color_combo.get('text_color', '')
                    stroke_color = color_combo.get('stroke_color', '')
                    shadow_color = color_combo.get('shadow_color', '')
                    shadow_opacity = color_combo.get('shadow_opacity', 0)
                    shadow_angle = color_combo.get('shadow_angle', 0)
                    shadow_distance = color_combo.get('shadow_distance', 0)
                    shadow_size = color_combo.get('shadow_size', 0)
                    shadow_blur = color_combo.get('shadow_blur', 0)

                    # Build ANSI color swatches
                    text_swatch = self._hex_to_ansi_swatch(text_color)
                    stroke_swatch = self._hex_to_ansi_swatch(stroke_color)
                    shadow_swatch = self._hex_to_ansi_swatch(shadow_color)

                    # Format like server-side table
                    line = (
                        f"  {color}{i}. {opt.label}{suffix}{Colors.RESET}\n"
                        f"     {font_name:<30} "
                        f"{text_swatch} {text_color:<12} "
                        f"{stroke_swatch} {stroke_color:<12} "
                        f"{shadow_swatch} {shadow_color:<12} "
                        f"{int(shadow_opacity)}% ∠{int(shadow_angle)}° {int(shadow_distance)}px {int(shadow_size)}px {int(shadow_blur)}px"
                    )
                    self._log(line)
                elif opt.description:
                    line = f"  {color}{i}. {opt.label} - {opt.description}{suffix}{Colors.RESET}"
                    self._log(line)
                else:
                    line = f"  {color}{i}. {opt.label}{suffix}{Colors.RESET}"
                    self._log(line)

            # Display extra options (like retry, jump back)
            extra_start = len(request.options) + 1
            for i, opt in enumerate(request.extra_options, extra_start):
                self._log(f"  {i}. {opt.label}")

            total_options = len(request.options) + len(request.extra_options)
            is_multi = request.max_selections > 1

            # Build input prompt
            if is_multi:
                input_prompt = f"Select option(s) (1-{total_options}, comma-separated): "
            elif request.default_selection is not None:
                input_prompt = f"Select option (1-{total_options}) [{request.default_selection + 1}]: "
            else:
                input_prompt = f"Select option (1-{total_options}): "

            while True:
                user_input = self._prompt(input_prompt)

                # Handle default
                if not user_input and request.default_selection is not None and not is_multi:
                    idx = request.default_selection
                    if 0 <= idx < len(request.options):
                        opt = request.options[idx]
                        return InteractionResponse(
                            interaction_id=request.interaction_id,
                            selected_indices=[idx],
                            selected_options=[{"id": opt.id, "label": opt.label, "metadata": opt.metadata}],
                            value=opt.label
                        )

                if not user_input:
                    self._log_warning("Please select an option.")
                    continue

                # Parse selection(s)
                try:
                    if is_multi:
                        if ',' in user_input:
                            selections = [int(s.strip()) for s in user_input.split(',')]
                        else:
                            selections = [int(s) for s in user_input.split()]
                    else:
                        selections = [int(user_input)]

                    # Validate and process
                    selected_indices = []
                    selected_options = []

                    for sel in selections:
                        if sel < 1 or sel > total_options:
                            self._log_warning(f"Selection {sel} is out of range (1-{total_options}).")
                            selected_indices = []
                            break

                        idx = sel - 1
                        if idx < len(request.options):
                            # Regular option
                            opt = request.options[idx]
                            selected_indices.append(idx)
                            selected_options.append({
                                "id": opt.id,
                                "label": opt.label,
                                "description": opt.description,
                                "metadata": opt.metadata
                            })
                        else:
                            # Extra option (retry, jump back, etc.)
                            extra_idx = idx - len(request.options)
                            extra_opt = request.extra_options[extra_idx]

                            # Check if it's a jump back option
                            if extra_opt.id.startswith("restart_") or "jump" in extra_opt.id.lower():
                                return InteractionResponse(
                                    interaction_id=request.interaction_id,
                                    jump_back_requested=True,
                                    jump_back_target=extra_opt.id
                                )
                            elif extra_opt.id in ["retry", "refine"]:
                                return InteractionResponse(
                                    interaction_id=request.interaction_id,
                                    retry_requested=True
                                )

                    if selected_indices:
                        value = selected_options[0]["label"] if len(selected_options) == 1 else ", ".join(o["label"] for o in selected_options)
                        return InteractionResponse(
                            interaction_id=request.interaction_id,
                            selected_indices=selected_indices,
                            selected_options=selected_options,
                            value=value
                        )

                except ValueError:
                    self._log_warning("Invalid input. Please enter a number.")

        except (KeyboardInterrupt, EOFError):
            return InteractionResponse(
                interaction_id=request.interaction_id,
                cancelled=True
            )

    def _handle_schema_based_select(self, request: InteractionRequest, data: Any,
                                     schema: dict, multi_select: bool, mode: str) -> InteractionResponse:
        """Handle selection using JSON Schema with display hints."""
        try:
            # Display title
            self._log("")
            self._log(request.title or request.prompt or "Make a selection")
            self._log("=" * 80)

            # Display data according to schema and collect selectable items
            selectable_items = self._display_schema_data(data, schema, multi_select)

            if not selectable_items:
                self._log_warning("No selectable items found in data.")
                return InteractionResponse(
                    interaction_id=request.interaction_id,
                    cancelled=True
                )

            self._log("")
            self._log("=" * 80)
            self._log("")

            if multi_select:
                self._log(f"Select items (e.g., '1,3,5' or '1-3'), or 'r' to retry")
            else:
                self._log(f"Select 1-{len(selectable_items)}, or 'r' to retry")
            self._log("")

            # Get user selection
            while True:
                user_input = self._prompt("> ").strip()

                if not user_input:
                    self._log_warning("Please make a selection.")
                    continue

                # Check for retry
                if user_input.lower() == 'r':
                    feedback = self._get_retry_feedback()
                    return InteractionResponse(
                        interaction_id=request.interaction_id,
                        retry_requested=True,
                        retry_feedback=feedback
                    )

                # Check for extra options (jump back, etc.)
                if request.extra_options:
                    for opt in request.extra_options:
                        if user_input.lower() == opt.id.lower():
                            return InteractionResponse(
                                interaction_id=request.interaction_id,
                                jump_back_requested=True,
                                jump_back_target=opt.id
                            )

                # Parse selection
                try:
                    if multi_select:
                        # Parse comma/space separated or ranges
                        selected_indices = self._parse_multi_selection(user_input, len(selectable_items))
                    else:
                        selection = int(user_input)
                        if selection < 1 or selection > len(selectable_items):
                            self._log_warning(f"Please enter a number between 1 and {len(selectable_items)}")
                            continue
                        selected_indices = [selection - 1]

                    # Build response with proper indices
                    selected_data = []
                    result_indices = []

                    for idx in selected_indices:
                        item = selectable_items[idx]
                        selected_data.append(item['data'])
                        result_indices.append(item['indices'])

                    # For single select, flatten indices
                    if not multi_select and len(result_indices) == 1:
                        result_indices = result_indices[0]

                    return InteractionResponse(
                        interaction_id=request.interaction_id,
                        selected_indices=result_indices,
                        selected_options=[{
                            'metadata': {'indices': item['indices'], 'data': item['data']}
                        } for idx in selected_indices for item in [selectable_items[idx]]],
                        value=str(selected_indices)
                    )

                except ValueError:
                    self._log_warning("Invalid input. Please enter a number or valid selection.")

        except (KeyboardInterrupt, EOFError):
            return InteractionResponse(
                interaction_id=request.interaction_id,
                cancelled=True
            )

    def _parse_multi_selection(self, input_str: str, max_items: int) -> List[int]:
        """Parse multi-selection input like '1,3,5' or '1-3' or '1 2 3'."""
        indices = set()

        # Replace commas and spaces with consistent delimiter
        parts = input_str.replace(',', ' ').split()

        for part in parts:
            if '-' in part:
                # Range like '1-3'
                try:
                    start, end = part.split('-')
                    start_idx = int(start) - 1
                    end_idx = int(end) - 1
                    for i in range(start_idx, end_idx + 1):
                        if 0 <= i < max_items:
                            indices.add(i)
                except ValueError:
                    continue
            else:
                # Single number
                try:
                    idx = int(part) - 1
                    if 0 <= idx < max_items:
                        indices.add(idx)
                except ValueError:
                    continue

        return sorted(list(indices))

    def _handle_select_from_structured(self, request: InteractionRequest) -> InteractionResponse:
        """Handle selection from structured/hierarchical data with proper formatting"""
        try:
            display_data = request.display_data or {}

            # Check for new schema-based format
            schema = display_data.get('schema')
            data = display_data.get('data')
            multi_select = display_data.get('multi_select', False)
            mode = display_data.get('mode', 'select')

            if schema and data:
                return self._handle_schema_based_select(request, data, schema, multi_select, mode)

            # Legacy format support
            all_children = display_data.get('all_children', [])
            parent_display_fields = display_data.get('parent_display_fields', [])
            child_display_fields = display_data.get('child_display_fields', [])
            parent_summary_field = display_data.get('parent_summary_field')
            child_summary_field = display_data.get('child_summary_field')

            # If no structured data available, fall back to simple list
            if not all_children:
                return self._handle_select_from_list(request)

            # Display title
            self._log("")
            self._log(request.title or "Select an item")
            self._log("=" * 80)
            self._log("")

            # Track current parent to show headers
            current_parent_idx = -1

            for i, item in enumerate(all_children, 1):
                parent = item.get('parent', {})
                child = item.get('child', {})
                parent_idx = item.get('parent_idx', 0)
                child_idx = item.get('child_idx', 0)

                # Show parent header when we enter a new parent
                if parent_idx != current_parent_idx:
                    current_parent_idx = parent_idx

                    # Separator between aesthetics (not before first)
                    if parent_idx > 0:
                        self._log("")
                        self._log("-" * 60)
                        self._log("")

                    # Show parent header
                    self._log(f"{Colors.BOLD}Aesthetic {parent_idx + 1}:{Colors.RESET}")

                    # Show parent summary field first (highlighted)
                    if parent_summary_field and parent_summary_field in parent and parent[parent_summary_field]:
                        self._log(f"  {Colors.BRIGHT_CYAN}► {parent[parent_summary_field]}{Colors.RESET}")

                    # Show other parent fields
                    for field in parent_display_fields:
                        if field == parent_summary_field:
                            continue
                        if field in parent and parent[field]:
                            display_name = field.replace('_', ' ').title()
                            self._log(f"  {display_name}: {parent[field]}")
                    self._log("")

                # Show child with number
                self._log(f"  {Colors.YELLOW}{i}.{Colors.RESET}")

                # Show child summary field first (highlighted)
                if child_summary_field and child_summary_field in child and child[child_summary_field]:
                    self._log(f"     {Colors.BRIGHT_CYAN}► {child[child_summary_field]}{Colors.RESET}")

                # Show other child fields
                for field in child_display_fields:
                    if field == child_summary_field:
                        continue
                    if field in child and child[field]:
                        display_name = field.replace('_', ' ').title()
                        self._log(f"     {display_name}: {child[field]}")
                self._log("")

            self._log("=" * 80)
            self._log("")
            self._log(f"Select 1-{len(all_children)}, or 'r' to retry")
            self._log("")

            # Get user selection
            while True:
                user_input = self._prompt("> ")

                if not user_input:
                    self._log_warning("Please select an option.")
                    continue

                # Check for 'r' shortcut for retry
                if user_input.lower() == 'r':
                    # Show feedback options
                    feedback = self._get_retry_feedback()
                    return InteractionResponse(
                        interaction_id=request.interaction_id,
                        retry_requested=True,
                        retry_feedback=feedback
                    )

                try:
                    selection = int(user_input)

                    if selection < 1 or selection > len(all_children):
                        self._log_warning(f"Please enter a number between 1 and {len(all_children)}")
                        continue

                    # Valid selection
                    idx = selection - 1
                    selected_item = all_children[idx]
                    opt = request.options[idx]

                    return InteractionResponse(
                        interaction_id=request.interaction_id,
                        selected_indices=[idx],
                        selected_options=[{
                            "id": opt.id,
                            "label": opt.label,
                            "description": opt.description,
                            "metadata": opt.metadata
                        }],
                        value=opt.label
                    )

                except ValueError:
                    self._log_warning("Invalid input. Please enter a number.")

        except (KeyboardInterrupt, EOFError):
            return InteractionResponse(
                interaction_id=request.interaction_id,
                cancelled=True
            )

    def _handle_review_grouped(self, request: InteractionRequest) -> InteractionResponse:
        """Handle review of grouped prompts with per-group feedback option"""
        try:
            # Display title
            self._log("")
            self._log("=" * 80)
            self._log(request.title or "Review Generated Content")
            self._log("=" * 80)

            # Display grouped content - try groups first, fall back to display_data.prompts
            groups = request.groups
            if not groups and request.display_data:
                # Fall back to display_data for prompts
                groups = request.display_data.get('prompts', {})
            group_names = list(groups.keys())

            for idx, (group_name, group_data) in enumerate(groups.items(), 1):
                self._log("")
                self._log(f"{idx}. {group_name.upper()} GROUP")
                self._log("-" * 40)

                # Display group content
                if isinstance(group_data, dict):
                    for key, value in group_data.items():
                        self._log(f"\n{key}:")
                        self._log("-" * 40)
                        if isinstance(value, str):
                            for line in value.split('\n'):
                                self._log(line)
                        else:
                            self._log(str(value))
                elif isinstance(group_data, list):
                    for item in group_data:
                        self._log(str(item))

            # Show options menu
            self._log("")
            self._log("=" * 80)
            self._log("Options:")

            # Group options with feedback
            for idx, group_name in enumerate(group_names, 1):
                self._log(f"  {idx}. Provide feedback for {group_name.upper()} group")

            # Show extra options (jump back, etc.)
            next_num = len(group_names) + 1
            for opt in request.extra_options:
                self._log(f"  {next_num}. {opt.label}")
                next_num += 1

            self._log("")
            self._log(f"  {Colors.YELLOW}r{Colors.RESET} - Regenerate all groups")
            self._log(f"  {Colors.DIM}Enter - Accept and continue{Colors.RESET}")
            self._log("")

            # Collect feedback loop
            collected_feedback = {}

            while True:
                user_input = self._prompt("> ").strip()

                # Empty input = accept and continue
                if not user_input:
                    # If we collected any feedback, return retry with that feedback
                    if collected_feedback:
                        feedback_text = "\n".join([
                            f"[{group}]: {fb}" for group, fb in collected_feedback.items()
                        ])
                        return InteractionResponse(
                            interaction_id=request.interaction_id,
                            retry_requested=True,
                            retry_groups=list(collected_feedback.keys()),
                            retry_feedback=feedback_text
                        )
                    # No feedback, just accept
                    return InteractionResponse(
                        interaction_id=request.interaction_id,
                        value="accepted"
                    )

                # 'r' = regenerate all with optional feedback
                if user_input.lower() == 'r':
                    feedback = self._get_retry_feedback()
                    return InteractionResponse(
                        interaction_id=request.interaction_id,
                        retry_requested=True,
                        retry_groups=group_names,
                        retry_feedback=feedback
                    )

                # Try to parse as number
                try:
                    sel = int(user_input)

                    # Check if it's a group number (for feedback)
                    if 1 <= sel <= len(group_names):
                        group_name = group_names[sel - 1]
                        self._log("")
                        self._log(f"Enter feedback for {group_name.upper()} group:")
                        self._log(f"{Colors.DIM}(Press Escape+Enter or Ctrl+D when done){Colors.RESET}")

                        try:
                            from prompt_toolkit import prompt as pt_prompt
                            from prompt_toolkit.key_binding import KeyBindings

                            kb = KeyBindings()

                            @kb.add('escape', 'enter')
                            @kb.add('c-d')
                            def _(event):
                                event.current_buffer.validate_and_handle()

                            feedback = pt_prompt("> ", multiline=True, key_bindings=kb)
                            feedback = feedback.strip()

                            if feedback:
                                collected_feedback[group_name] = feedback
                                self._log(f"{Colors.GREEN}✓ Feedback recorded for {group_name.upper()}{Colors.RESET}")
                            else:
                                self._log(f"{Colors.DIM}No feedback provided{Colors.RESET}")

                        except ImportError:
                            feedback = input("> ").strip()
                            if feedback:
                                collected_feedback[group_name] = feedback
                                self._log(f"{Colors.GREEN}✓ Feedback recorded for {group_name.upper()}{Colors.RESET}")

                        # Show updated status
                        if collected_feedback:
                            self._log("")
                            self._log(f"{Colors.CYAN}Feedback collected for: {', '.join(collected_feedback.keys())}{Colors.RESET}")
                            self._log(f"{Colors.DIM}Press Enter to regenerate with feedback, or select another group{Colors.RESET}")
                        continue

                    # Check if it's an extra option (jump back)
                    extra_start = len(group_names) + 1
                    if sel >= extra_start and sel < extra_start + len(request.extra_options):
                        extra_opt = request.extra_options[sel - extra_start]
                        return InteractionResponse(
                            interaction_id=request.interaction_id,
                            jump_back_requested=True,
                            jump_back_target=extra_opt.id
                        )

                    self._log_warning(f"Invalid selection. Enter 1-{len(group_names)}, r, or press Enter.")

                except ValueError:
                    self._log_warning("Invalid input. Enter a number, 'r', or press Enter.")

        except (KeyboardInterrupt, EOFError):
            return InteractionResponse(
                interaction_id=request.interaction_id,
                cancelled=True
            )

    def _handle_resume_choice(self, request: InteractionRequest) -> InteractionResponse:
        """Handle workflow resume choice"""
        try:
            self._log("")
            self._log("=" * 80)
            self._log(request.title or "SAVED WORKFLOW STATE DETECTED")
            self._log("=" * 80)

            # Display context info
            ctx = request.context
            if ctx.get('completed_step'):
                self._log(f"Last completed step: {ctx['completed_step']}")
            if ctx.get('timestamp'):
                self._log(f"Saved at: {ctx['timestamp']}")
            if ctx.get('next_step'):
                self._log(f"Next step would be: {ctx['next_step']}")

            self._log("")

            while True:
                self._log("Type 'r' to RESUME, 'f' to start FRESH: ")
                user_input = self._prompt("> ").lower().strip()

                if user_input == 'r':
                    return InteractionResponse(
                        interaction_id=request.interaction_id,
                        value="resume"
                    )
                elif user_input == 'f':
                    return InteractionResponse(
                        interaction_id=request.interaction_id,
                        value="fresh"
                    )
                else:
                    self._log_warning("Invalid input. Please type 'r' to resume or 'f' for fresh.")

        except (KeyboardInterrupt, EOFError):
            return InteractionResponse(
                interaction_id=request.interaction_id,
                value="fresh"  # Default to fresh on interrupt
            )

    def _handle_retry_options(self, request: InteractionRequest) -> InteractionResponse:
        """Handle retry parameter modification"""
        try:
            self._log("")
            self._log("=" * 80)
            self._log(request.title or "Retry Options")
            self._log("=" * 80)

            # Display modifiable parameters
            params = request.options  # Using options for parameters
            self._log("")
            self._log("Modify parameters for regeneration:")
            self._log("")

            for i, param in enumerate(params, 1):
                if param.description:
                    self._log(f"  {i}. {param.label} - {param.description}")
                else:
                    self._log(f"  {i}. {param.label}")

            # Show feedback option if available
            feedback_enabled = request.context.get('feedback_enabled', False)
            feedback_num = None
            if feedback_enabled:
                feedback_num = len(params) + 1
                self._log(f"  {feedback_num}. feedback - Add feedback/guidance")

            self._log("")
            self._log("Press Enter to continue, or select option to modify:")

            modified_params = {}
            feedback_text = None

            while True:
                selection = self._prompt("> ")

                if not selection:
                    break

                try:
                    sel_num = int(selection)

                    if feedback_enabled and sel_num == feedback_num:
                        self._log("")
                        self._log("Enter your feedback/guidance:")
                        feedback_text = self._prompt_multiline("> ")
                        if feedback_text:
                            self._log(f"Feedback recorded")
                        continue

                    if 1 <= sel_num <= len(params):
                        param = params[sel_num - 1]
                        self._log(f"Current value for '{param.label}': {param.metadata.get('current_value', 'N/A')}")
                        new_value = self._prompt("Enter new value: ")

                        # Try to parse as number
                        try:
                            if '.' in new_value:
                                new_value = float(new_value)
                            else:
                                new_value = int(new_value)
                        except ValueError:
                            pass

                        modified_params[param.id] = new_value
                        self._log(f"Set {param.label} = {new_value}")
                    else:
                        self._log_warning("Invalid selection")
                except ValueError:
                    self._log_warning("Please enter a number or press Enter to continue")

            return InteractionResponse(
                interaction_id=request.interaction_id,
                value=modified_params,
                custom_value=feedback_text
            )

        except (KeyboardInterrupt, EOFError):
            return InteractionResponse(
                interaction_id=request.interaction_id,
                cancelled=True
            )

    def _handle_file_input(self, request: InteractionRequest) -> InteractionResponse:
        """Handle file input interaction"""
        try:
            # Display prompt
            self._log("")
            if request.title:
                self._log(f"{request.title}")
            if request.description:
                self._log(f"{Colors.DIM}{request.description}{Colors.RESET}")
            self._log("")

            # Show extra options (jump back)
            if request.extra_options:
                for i, opt in enumerate(request.extra_options, 1):
                    self._log(f"  {i}. {opt.label}")
                self._log("")

            # Get file path input
            prompt_text = request.prompt or "Enter file path"
            while True:
                user_input = self._prompt(f"{prompt_text}: ")

                if not user_input:
                    self._log_warning("Please enter a file path.")
                    continue

                # Check if input matches an extra option number
                if request.extra_options:
                    try:
                        sel = int(user_input)
                        if 1 <= sel <= len(request.extra_options):
                            opt = request.extra_options[sel - 1]
                            return InteractionResponse(
                                interaction_id=request.interaction_id,
                                selected_options=[{
                                    "id": opt.id,
                                    "label": opt.label,
                                    "metadata": opt.metadata
                                }]
                            )
                    except ValueError:
                        pass  # Not a number, treat as file path

                # Return the file path
                return InteractionResponse(
                    interaction_id=request.interaction_id,
                    value=user_input
                )

        except (KeyboardInterrupt, EOFError):
            return InteractionResponse(
                interaction_id=request.interaction_id,
                cancelled=True
            )


class APIInteractionHandler(InteractionHandler):
    """
    API-based interaction handler.

    Instead of rendering UI, this handler stores the interaction request
    and returns a special response indicating that user input is needed.

    The workflow manager checks for this and returns control to the API caller.
    """

    def __init__(self):
        self.pending_request: Optional[InteractionRequest] = None

    def handle(self, request: InteractionRequest) -> InteractionResponse:
        """
        Store the request and return a 'pending' response.

        The workflow manager should check for this and pause execution.
        """
        self.pending_request = request

        # Return a response indicating we need external input
        return InteractionResponse(
            interaction_id=request.interaction_id,
            cancelled=False,
            # Special marker that workflow manager checks
            value="__AWAITING_INPUT__"
        )

    def get_pending_request(self) -> Optional[InteractionRequest]:
        """Get the pending interaction request for API response"""
        return self.pending_request

    def clear_pending(self):
        """Clear the pending request after it's been handled"""
        self.pending_request = None
