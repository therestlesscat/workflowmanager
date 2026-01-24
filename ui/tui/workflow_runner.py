"""
TUI Workflow Runners

Functions for running workflows via CLI (direct) or HTTP API.
"""

import os
import io
import json
import base64
import zipfile
import logging
import time
import threading
import queue
import difflib
from typing import Dict, Any, Optional, Tuple, List

from contracts import (
    InteractionType,
    InteractionRequest,
    InteractionResponse,
    SelectOption,
    EventType,
)
from contracts.capabilities import TUI_CAPABILITIES
from .colors import Colors
from .file_manager import FileManager, set_file_manager

# Module logger
_logger = logging.getLogger(__name__)

# Add TRACE log level (below DEBUG)
TRACE = 5
logging.addLevelName(TRACE, "TRACE")


# ============================================================================
# Diff Display Helpers
# ============================================================================

def _format_diff_value(value: Any, max_length: int = 80) -> str:
    """Format a value for display, truncating if needed."""
    if value is None:
        return "(none)"
    if isinstance(value, str):
        if len(value) > max_length:
            return f"{value[:max_length]}..."
        return value
    if isinstance(value, (dict, list)):
        s = json.dumps(value, indent=2)
        lines = s.split('\n')
        if len(lines) > 5:
            return '\n'.join(lines[:5]) + '\n...'
        return s
    return str(value)


def _create_inline_text_diff(old_text: str, new_text: str) -> List[str]:
    """Create inline diff with -/+ markers for text changes."""
    old_lines = old_text.splitlines(keepends=True)
    new_lines = new_text.splitlines(keepends=True)

    diff_lines = []
    differ = difflib.unified_diff(old_lines, new_lines, lineterm='')

    for line in differ:
        if line.startswith('---') or line.startswith('+++'):
            continue  # Skip file headers
        if line.startswith('@@'):
            diff_lines.append(f"  {Colors.CYAN}{line.rstrip()}{Colors.RESET}")
        elif line.startswith('-'):
            diff_lines.append(f"  {Colors.RED}{line.rstrip()}{Colors.RESET}")
        elif line.startswith('+'):
            diff_lines.append(f"  {Colors.GREEN}{line.rstrip()}{Colors.RESET}")
        else:
            diff_lines.append(f"  {line.rstrip()}")

    return diff_lines


def _display_version_diff(diff: Dict[str, Any]) -> None:
    """Display workflow version diff with inline text diffs."""
    changes = diff.get("changes", [])

    if not changes:
        print(f"  {Colors.DIM}No detailed changes{Colors.RESET}")
        return

    # Group changes by type
    added = [c for c in changes if c.get("type") == "added"]
    removed = [c for c in changes if c.get("type") == "removed"]
    changed = [c for c in changes if c.get("type") == "changed"]

    if added:
        print(f"\n  {Colors.GREEN}Added ({len(added)}):{Colors.RESET}")
        for change in added[:20]:  # Limit display
            path = change.get("path", "?")
            value = change.get("new_value")
            print(f"    {Colors.GREEN}+ {path}{Colors.RESET}")
            if isinstance(value, str) and len(value) < 200:
                for line in value.split('\n')[:3]:
                    print(f"      {Colors.DIM}{line[:100]}{Colors.RESET}")
        if len(added) > 20:
            print(f"    {Colors.DIM}... and {len(added) - 20} more{Colors.RESET}")

    if removed:
        print(f"\n  {Colors.RED}Removed ({len(removed)}):{Colors.RESET}")
        for change in removed[:20]:
            path = change.get("path", "?")
            value = change.get("old_value")
            print(f"    {Colors.RED}- {path}{Colors.RESET}")
            if isinstance(value, str) and len(value) < 200:
                for line in value.split('\n')[:3]:
                    print(f"      {Colors.DIM}{line[:100]}{Colors.RESET}")
        if len(removed) > 20:
            print(f"    {Colors.DIM}... and {len(removed) - 20} more{Colors.RESET}")

    if changed:
        print(f"\n  {Colors.YELLOW}Changed ({len(changed)}):{Colors.RESET}")
        for change in changed[:30]:  # Limit display
            path = change.get("path", "?")
            old_val = change.get("old_value")
            new_val = change.get("new_value")

            print(f"    {Colors.YELLOW}~ {path}{Colors.RESET}")

            # For string values, show inline diff
            if isinstance(old_val, str) and isinstance(new_val, str):
                if len(old_val) < 1000 and len(new_val) < 1000:
                    diff_lines = _create_inline_text_diff(old_val, new_val)
                    if diff_lines:
                        for line in diff_lines[:10]:
                            print(line)
                        if len(diff_lines) > 10:
                            print(f"      {Colors.DIM}... ({len(diff_lines) - 10} more lines){Colors.RESET}")
                    else:
                        # No line-by-line diff, show values
                        print(f"      {Colors.RED}- {old_val[:80]}{'...' if len(old_val) > 80 else ''}{Colors.RESET}")
                        print(f"      {Colors.GREEN}+ {new_val[:80]}{'...' if len(new_val) > 80 else ''}{Colors.RESET}")
                else:
                    print(f"      {Colors.DIM}(large text, {len(old_val)} -> {len(new_val)} chars){Colors.RESET}")
            else:
                # For non-strings, show old/new values
                old_str = _format_diff_value(old_val, 60)
                new_str = _format_diff_value(new_val, 60)
                if '\n' in old_str or '\n' in new_str:
                    print(f"      {Colors.RED}- {old_str.split(chr(10))[0]}{Colors.RESET}")
                    print(f"      {Colors.GREEN}+ {new_str.split(chr(10))[0]}{Colors.RESET}")
                else:
                    print(f"      {Colors.RED}- {old_str}{Colors.RESET}")
                    print(f"      {Colors.GREEN}+ {new_str}{Colors.RESET}")

        if len(changed) > 30:
            print(f"    {Colors.DIM}... and {len(changed) - 30} more changes{Colors.RESET}")


# ============================================================================
# Workflow Packaging for Server Upload
# ============================================================================

# Default ignore patterns (used when server is not available)
DEFAULT_IGNORE_PATTERNS = [
    # macOS
    '.DS_Store', '._*', '.Spotlight-V100', '.Trashes',
    # Windows
    'Thumbs.db', 'ehthumbs.db', 'Desktop.ini', '$RECYCLE.BIN',
    # Linux
    '*~', '.directory',
    # IDE/Editor
    '.idea/', '.vscode/', '*.swp', '*.swo', '.project', '.settings/',
    # Python
    '__pycache__/', '*.pyc', '*.pyo', '.Python', 'venv/', '.env',
    # Git
    '.git/', '.gitignore',
]


def fetch_ignore_patterns(server_url: str) -> List[str]:
    """
    Fetch ignore patterns from server config.

    Falls back to default patterns if server is not available.

    Args:
        server_url: Base URL of the workflow server

    Returns:
        List of ignore patterns
    """
    import fnmatch as _fnmatch  # Local import to avoid confusion
    try:
        import requests
        response = requests.get(f"{server_url}/config/ignore-patterns", timeout=5)
        if response.status_code == 200:
            data = response.json()
            patterns = data.get("patterns", DEFAULT_IGNORE_PATTERNS)
            _logger.debug(f"Fetched ignore patterns from server: {len(patterns)} patterns")
            return patterns
    except Exception as e:
        _logger.debug(f"Could not fetch ignore patterns from server: {e}")

    return DEFAULT_IGNORE_PATTERNS


def _should_ignore_file(filename: str, patterns: List[str]) -> bool:
    """Check if a file should be ignored based on patterns."""
    import fnmatch as _fnmatch

    for pattern in patterns:
        if pattern.endswith('/'):
            # Directory pattern
            dir_pattern = pattern[:-1]
            if filename == dir_pattern or filename.startswith(dir_pattern + '/'):
                return True
        else:
            # File pattern - match against full path or basename
            if _fnmatch.fnmatch(filename, pattern):
                return True
            basename = filename.split('/')[-1].split('\\')[-1]
            if _fnmatch.fnmatch(basename, pattern):
                return True

    return False


def create_workflow_zip(
    workflow_path: str,
    ignore_patterns: Optional[List[str]] = None
) -> Tuple[bytes, str]:
    """
    Create a zip archive of the workflow folder.

    Given a workflow path like 'workflows/oms/workflow_v3.json',
    zips the entire 'workflows/oms/' folder and returns the entry point.

    Args:
        workflow_path: Path to the main workflow JSON file
        ignore_patterns: Optional list of patterns to ignore (defaults to DEFAULT_IGNORE_PATTERNS)

    Returns:
        Tuple of (zip_bytes, entry_point) where entry_point is the
        relative path to the main workflow file within the zip.
    """
    if ignore_patterns is None:
        ignore_patterns = DEFAULT_IGNORE_PATTERNS

    workflow_path = os.path.abspath(workflow_path)
    workflow_dir = os.path.dirname(workflow_path)
    entry_point = os.path.basename(workflow_path)

    # Create in-memory zip
    zip_buffer = io.BytesIO()
    files_added = 0

    # Windows reserved device names that cause path issues
    windows_reserved = {'con', 'prn', 'aux', 'nul', 'com1', 'com2', 'com3', 'com4',
                        'com5', 'com6', 'com7', 'com8', 'com9', 'lpt1', 'lpt2',
                        'lpt3', 'lpt4', 'lpt5', 'lpt6', 'lpt7', 'lpt8', 'lpt9'}

    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zf:
        for root, dirs, files in os.walk(workflow_dir):
            # Filter out Windows reserved device names (they cause path issues)
            dirs[:] = [d for d in dirs if d.lower() not in windows_reserved]

            # Filter directories based on ignore patterns
            rel_root = os.path.relpath(root, workflow_dir)
            dirs[:] = [d for d in dirs
                       if not _should_ignore_file(
                           os.path.join(rel_root, d).replace('\\', '/'),
                           ignore_patterns
                       )]

            for file in files:
                # Skip Windows reserved device names
                if file.lower() in windows_reserved:
                    _logger.warning(f"Skipping Windows reserved name: {file}")
                    continue

                file_path = os.path.join(root, file)
                # Calculate relative path from workflow_dir
                arcname = os.path.relpath(file_path, workflow_dir).replace('\\', '/')

                # Check if file should be ignored
                if _should_ignore_file(arcname, ignore_patterns):
                    _logger.debug(f"Ignoring file: {arcname}")
                    continue

                zf.write(file_path, arcname)
                files_added += 1

    zip_bytes = zip_buffer.getvalue()
    _logger.info(f"Created workflow zip: {len(zip_bytes)} bytes, {files_added} files, entry_point: {entry_point}")
    return zip_bytes, entry_point


def encode_workflow_for_upload(
    workflow_path: str,
    ignore_patterns: Optional[List[str]] = None
) -> Tuple[str, str]:
    """
    Prepare workflow for server upload by zipping and base64 encoding.

    Args:
        workflow_path: Path to the main workflow JSON file
        ignore_patterns: Optional list of patterns to ignore

    Returns:
        Tuple of (base64_content, entry_point)
    """
    zip_bytes, entry_point = create_workflow_zip(workflow_path, ignore_patterns)
    base64_content = base64.b64encode(zip_bytes).decode('utf-8')
    return base64_content, entry_point


def extract_project_name(project_folder: str) -> str:
    """
    Extract project name from project folder path.

    Uses the last component of the path as the project name.
    E.g., '/home/user/projects/my-video' -> 'my-video'

    Args:
        project_folder: Path to project folder

    Returns:
        Project name string
    """
    return os.path.basename(os.path.normpath(project_folder))


# ============================================================================
# Config Loading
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


# ============================================================================
# CLI Workflow Runner - Event-Driven
# ============================================================================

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
    from engine.workflow_manager import WorkflowManager
    from tui.console_router import get_console_router
    from .event_renderer import EventRenderer
    from .handler import CLIInteractionHandler

    # Create renderer and interaction handler
    renderer = EventRenderer(use_colors=use_colors, verbose=verbose)
    interaction_handler = CLIInteractionHandler(project_folder=project_folder)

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

def _debug_log(message: str):
    """Log debug message"""
    _logger.debug(f"[DEBUG] {message}")


def _debug_request(method: str, url: str, request_body: dict):
    """Log API request details"""
    import json
    body_str = json.dumps(request_body, indent=2, default=str)
    if len(body_str) > 2000:
        body_str = body_str[:2000] + "\n... (truncated)"
    _logger.debug(f"[API REQUEST] {method} {url}\nRequest body:\n{body_str}")


def _debug_response(status_code: int, response_body: dict, elapsed_ms: float, time_since_user_ms: float):
    """Log API response details"""
    import json
    body_str = json.dumps(response_body, indent=2, default=str)
    if len(body_str) > 3000:
        body_str = body_str[:3000] + "\n... (truncated)"
    _logger.debug(f"[API RESPONSE] Status: {status_code} | Request time: {elapsed_ms:.0f}ms | Time since user: {time_since_user_ms:.0f}ms\nResponse body:\n{body_str}")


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


def _stream_sse_request(
    session,
    url: str,
    method: str = 'get',
    json_data: dict = None,
    timeout: int = 300,
    cancel_check_interval: float = 0.1
) -> dict:
    """
    Make a streaming SSE request and process events.

    Shows real-time progress (elapsed time, tokens) while streaming.
    Returns the final result (interaction request, complete, or error).

    Uses a background thread for reading to allow Ctrl+C interruption.

    Args:
        session: requests.Session instance
        url: SSE endpoint URL
        method: 'get' or 'post'
        json_data: JSON body for POST requests
        timeout: Request timeout in seconds
        cancel_check_interval: How often to check for interrupts (seconds)

    Returns:
        Dict with 'type' and 'data' from the final event
    """
    import json as json_module

    start_time = time.time()
    last_progress = {"tokens": 0, "message": ""}
    progress_line_active = False  # Track if we have an active progress line

    def _log_debug(msg: str):
        """Log debug message, clearing progress line first if needed."""
        nonlocal progress_line_active
        if progress_line_active:
            # Clear the progress line before logging
            print("\r" + " " * 80 + "\r", end='', flush=True)
            progress_line_active = False
        _logger.debug(msg)

    def _log_trace(msg: str):
        """Log trace message (very verbose), clearing progress line first if needed."""
        nonlocal progress_line_active
        if _logger.isEnabledFor(TRACE):
            if progress_line_active:
                print("\r" + " " * 80 + "\r", end='', flush=True)
                progress_line_active = False
            _logger.log(TRACE, msg)

    _log_debug(f"[SSE] Starting request to {url}")

    try:
        # Make streaming request
        t_before_request = time.time()
        if method.lower() == 'post':
            response = session.post(
                url,
                json=json_data,
                stream=True,
                headers={"Accept": "text/event-stream"},
                timeout=timeout
            )
        else:
            response = session.get(
                url,
                stream=True,
                headers={"Accept": "text/event-stream"},
                timeout=timeout
            )
        t_after_request = time.time()

        _log_debug(f"[SSE] HTTP request completed in {(t_after_request - t_before_request)*1000:.0f}ms, status={response.status_code}")

        if response.status_code != 200:
            return {
                "type": "error",
                "data": {"message": f"HTTP {response.status_code}: {response.text}"}
            }

        _log_debug("[SSE] Connected, waiting for events...")

        # Use a queue and reader thread to allow Ctrl+C interruption
        # The main thread polls the queue and can be interrupted
        chunk_queue = queue.Queue()
        reader_done = threading.Event()
        reader_error = [None]

        def read_chunks():
            """Background thread that reads chunks and puts them in queue."""
            try:
                for chunk in response.iter_content(chunk_size=None, decode_unicode=True):
                    if chunk:
                        chunk_queue.put(chunk)
                chunk_queue.put(None)  # Signal end of stream
            except Exception as e:
                reader_error[0] = e
                chunk_queue.put(None)
            finally:
                reader_done.set()

        reader_thread = threading.Thread(target=read_chunks, daemon=True)
        reader_thread.start()

        # Parse SSE events from queue
        buffer = ""
        event_type = None
        event_data = None

        while True:
            try:
                # Poll queue with timeout to allow Ctrl+C
                chunk = chunk_queue.get(timeout=cancel_check_interval)
            except queue.Empty:
                # No chunk yet, show waiting indicator and continue
                elapsed = time.time() - start_time
                if not progress_line_active:
                    print(f"\r{Colors.CYAN}Waiting... {elapsed:.1f}s{Colors.RESET}", end='', flush=True)
                continue

            if chunk is None:
                # End of stream
                break

            _log_trace(f"[SSE] Received chunk: {repr(chunk[:50]) if len(chunk) > 50 else repr(chunk)}")

            buffer += chunk

            # Process complete lines from buffer
            while "\n" in buffer:
                line, buffer = buffer.split("\n", 1)
                line = line.rstrip("\r")  # Handle \r\n

                # Skip SSE comments (ping messages)
                if line.startswith(":"):
                    _log_debug("[SSE] Received ping")
                    continue

                if line.startswith("event:"):
                    event_type = line[6:].strip()
                    _log_trace(f"[SSE] Event type: {event_type}")

                elif line.startswith("data:"):
                    try:
                        event_data = json_module.loads(line[5:].strip())
                    except json_module.JSONDecodeError:
                        event_data = {"raw": line[5:].strip()}

                    # Process the event
                    if event_type == "progress":
                        # Update progress display - clear line first, then print
                        tokens = event_data.get("tokens", event_data.get("completion_tokens", 0))
                        message = event_data.get("message", "Processing")
                        elapsed_ms = event_data.get("elapsed_ms", int((time.time() - start_time) * 1000))

                        # Clear entire line with ANSI escape, then print progress
                        # \x1b[2K clears the line, \r moves cursor to start
                        if tokens > 0:
                            print(f"\x1b[2K\r{Colors.CYAN}{message}... {elapsed_ms/1000:.1f}s | Tokens: {tokens}{Colors.RESET}", end='', flush=True)
                        else:
                            print(f"\x1b[2K\r{Colors.CYAN}{message}... {elapsed_ms/1000:.1f}s{Colors.RESET}", end='', flush=True)
                        progress_line_active = True

                        last_progress = {"tokens": tokens, "message": message}

                    elif event_type == "started":
                        step_id = event_data.get("step_id", "")
                        _log_debug(f"[SSE] Started: step={step_id}")

                    elif event_type in ("interaction", "complete", "error", "cancelled"):
                        # Clear the progress line
                        if progress_line_active:
                            print("\x1b[2K\r", end='', flush=True)
                            progress_line_active = False

                        _log_debug(f"[SSE] Received final event: {event_type}")

                        # Close response and return
                        try:
                            response.close()
                        except Exception:
                            pass
                        return {"type": event_type, "data": event_data}

                elif line == "":
                    # Empty line separates events, reset for next event
                    event_type = None
                    event_data = None

        # Check for reader error
        if reader_error[0]:
            raise reader_error[0]

        # If we exit the loop without a final event, something went wrong
        if progress_line_active:
            print("\r" + " " * 80 + "\r", end='', flush=True)
        return {"type": "error", "data": {"message": "Stream ended unexpectedly"}}

    except KeyboardInterrupt:
        print("\r" + " " * 80 + "\r", end='', flush=True)
        print(f"{Colors.YELLOW}Cancelling request...{Colors.RESET}")
        # Close the response to signal server to stop
        try:
            response.close()
        except Exception:
            pass
        return {"type": "cancelled", "data": {"reason": "user_interrupt"}}

    except Exception as e:
        print("\r" + " " * 80 + "\r", end='', flush=True)
        # Close the response on error too
        try:
            response.close()
        except Exception:
            pass
        return {"type": "error", "data": {"message": str(e)}}


def _convert_dict_to_engine_request(data: Dict[str, Any]) -> InteractionRequest:
    """Convert API response dict to engine InteractionRequest.

    Directly converts dict from API response to contracts dataclass,
    avoiding any imports from server/api.
    """
    # Map string interaction type to engine enum
    type_str = data.get("interaction_type", "text_input")
    type_map = {
        "text_input": InteractionType.TEXT_INPUT,
        "confirm": InteractionType.CONFIRM,
        "select_from_structured": InteractionType.SELECT_FROM_STRUCTURED,
        "review_grouped": InteractionType.REVIEW_GROUPED,
        "file_input": InteractionType.FILE_INPUT,
        "file_download": InteractionType.FILE_DOWNLOAD,
    }
    engine_type = type_map.get(type_str, InteractionType.TEXT_INPUT)

    # Convert options from dicts to SelectOption dataclasses
    options = [
        SelectOption(
            id=opt.get("id", ""),
            label=opt.get("label", ""),
            description=opt.get("description", ""),
            metadata=opt.get("metadata", {})
        )
        for opt in data.get("options", [])
    ]

    extra_options = [
        SelectOption(
            id=opt.get("id", ""),
            label=opt.get("label", ""),
            description=opt.get("description", ""),
            metadata=opt.get("metadata", {})
        )
        for opt in data.get("extra_options", [])
    ]

    return InteractionRequest(
        interaction_type=engine_type,
        interaction_id=data.get("interaction_id", ""),
        title=data.get("title", ""),
        prompt=data.get("prompt", ""),
        description=data.get("description", ""),
        options=options,
        min_selections=data.get("min_selections", 1),
        max_selections=data.get("max_selections", 1),
        allow_custom=data.get("allow_custom", False),
        default_selection=data.get("default_selection"),
        groups=data.get("groups", {}),
        display_data=data.get("display_data", {}),
        multiline=data.get("multiline", False),
        placeholder=data.get("placeholder", ""),
        default_value=data.get("default_value", ""),
        allow_empty=data.get("allow_empty", False),
        context=data.get("context", {}),
        extra_options=extra_options,
        resolver_schema=data.get("resolver_schema"),
        # FILE_DOWNLOAD fields
        file_content=data.get("file_content"),
        file_name=data.get("file_name", ""),
        file_content_type=data.get("file_content_type", "text"),
        file_destination=data.get("file_destination", "root"),
    )


def _convert_engine_to_api_response(engine_response: InteractionResponse) -> Dict[str, Any]:
    """Convert engine InteractionResponse to dict for API serialization.

    Uses dataclasses.asdict() to avoid importing Pydantic models from the server.
    The API server will validate/convert this dict to its Pydantic model.
    """
    from dataclasses import asdict

    result = asdict(engine_response)
    # Handle retry_feedback -> custom_value mapping for API compatibility
    if engine_response.retry_feedback and not engine_response.custom_value:
        result['custom_value'] = engine_response.retry_feedback
    return result


def run_workflow_http(
    workflow_path: str,
    project_folder: str,
    server_url: str = "http://127.0.0.1:8000",
    ai_config_path: Optional[str] = None,
    verbose: bool = False,
    use_colors: bool = True,
    force_new: bool = False,
    use_streaming: bool = True,
    access_key: Optional[str] = None,
    project_name: Optional[str] = None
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
        use_streaming: Use SSE streaming for real-time progress and cancellation support
        access_key: API access key for authentication
        project_name: Project name for workflow identification (default: full project folder path)

    Returns:
        True if workflow completed successfully, False otherwise
    """
    import requests
    import json
    from urllib3.util.retry import Retry
    from requests.adapters import HTTPAdapter
    from .handler import CLIInteractionHandler
    from .state_manager import StateManager, set_state_manager

    # Create a session with connection pooling and keep-alive
    session = requests.Session()

    # Configure connection pool with keep-alive to prevent dropped connections
    # This reduces the ~2s delay from TCP reconnection when idle
    adapter = HTTPAdapter(
        pool_connections=1,
        pool_maxsize=1,
        max_retries=Retry(total=0),  # Don't retry on errors (we handle that ourselves)
        pool_block=False
    )
    session.mount('http://', adapter)
    session.mount('https://', adapter)

    # Set keep-alive headers
    session.headers.update({
        'Connection': 'keep-alive',
        'Keep-Alive': 'timeout=300'  # Request 5 min keep-alive from server
    })

    # Set access key header if provided
    if access_key:
        session.headers.update({
            'X-Access-Key': access_key
        })

    # Resolve paths
    workflow_path = os.path.abspath(workflow_path)
    project_folder = os.path.abspath(project_folder)

    # Use provided project_name or default to full project_folder path
    if project_name is None:
        project_name = project_folder

    # Resolve AI config path and load config
    if ai_config_path is None:
        ai_config_path = 'ai_config.json'
    if not os.path.isabs(ai_config_path):
        if os.path.exists(ai_config_path):
            ai_config_path = os.path.abspath(ai_config_path)
        else:
            ai_config_path = os.path.join(project_folder, ai_config_path)

    # Load AI config as dict for inline sending
    try:
        ai_config = load_ai_config(ai_config_path)
        print(f"Loaded AI config from: {ai_config_path}")
    except FileNotFoundError:
        print(f"Warning: AI config not found: {ai_config_path}")
        ai_config = {}
    except Exception as e:
        print(f"Warning: Error loading AI config: {e}")
        ai_config = {}

    # Read workflow JSON to get workflow_template_name (workflow_id field in JSON)
    try:
        with open(workflow_path, 'r', encoding='utf-8') as f:
            workflow_json = json.load(f)
        workflow_template_name = workflow_json.get('workflow_id', os.path.basename(workflow_path))
    except Exception as e:
        print(f"Error reading workflow file: {e}")
        return False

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
    interaction_handler = CLIInteractionHandler(project_folder=project_folder)

    try:
        # Check for existing workflow if not forcing new
        if not force_new:
            try:
                check_response = session.get(
                    f"{server_url}/workflow/check",
                    params={
                        "project_name": project_name,
                        "workflow_template_name": workflow_template_name
                    },
                    timeout=5
                )
                if check_response.status_code == 200:
                    check_result = check_response.json()
                    if check_result.get("exists"):
                        wf_id = check_result.get("workflow_run_id", "")[:8]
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
                _logger.debug(f"Could not check for existing workflow: {e}")

        # Fetch ignore patterns from server for consistent zip/hash generation
        ignore_patterns = fetch_ignore_patterns(server_url)
        _logger.debug(f"Using {len(ignore_patterns)} ignore patterns for workflow packaging")

        # Prepare workflow content for upload
        print(f"\nPreparing workflow for upload...")
        try:
            workflow_content, entry_point = encode_workflow_for_upload(workflow_path, ignore_patterns)
            print(f"  Workflow packaged: {len(workflow_content)} bytes (base64)")
        except Exception as e:
            print(f"Error packaging workflow: {e}")
            return False

        # Start workflow
        print(f"\nStarting workflow for project: {project_name}")
        print("=" * 80)

        start_request = {
            "project_name": project_name,
            "workflow_content": workflow_content,
            "workflow_entry_point": entry_point,
            "ai_config": ai_config,
            "force_new": force_new,
            "capabilities": TUI_CAPABILITIES,
        }

        # Track time since last user response (starts from workflow start)
        last_user_response_time = time.time()

        _debug_request("POST", f"{server_url}/workflow/start", start_request)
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
            _debug_response(response.status_code, {"error": response.text}, elapsed_ms, time_since_user_ms)
            print(f"Error starting workflow: {response.text}")
            return False

        result = response.json()
        _debug_response(response.status_code, result, elapsed_ms, time_since_user_ms)

        # Handle version confirmation if workflow content changed
        result_data = result.get("result") or {}
        if result_data.get("requires_confirmation"):
            print()
            print("=" * 80)
            print(f"{Colors.YELLOW}Workflow version change detected{Colors.RESET}")
            print("=" * 80)

            diff = result_data.get("version_diff", {})

            if diff.get("summary"):
                print(f"  {Colors.BOLD}{diff['summary']}{Colors.RESET}")

            # Display detailed diff with inline text diffs
            _display_version_diff(diff)

            print()
            while True:
                choice = input("Apply this version? (y/n): ").strip().lower()
                if choice == 'y':
                    # Confirm the version - resend the full request
                    print("Confirming new version...")
                    confirm_response = session.post(
                        f"{server_url}/workflow/start/confirm",
                        json=start_request,  # Resend the same request
                        timeout=300
                    )
                    if confirm_response.status_code != 200:
                        print(f"Error confirming version: {confirm_response.text}")
                        return False
                    result = confirm_response.json()
                    break
                elif choice == 'n':
                    print("Cancelled by user")
                    return False
                else:
                    print("Invalid choice. Please enter 'y' or 'n'.")

        workflow_run_id = result.get("workflow_run_id")
        print(f"Workflow ID: {workflow_run_id}")
        print()

        # Start state manager for background state sync
        state_manager = StateManager(
            server_url=server_url,
            workflow_run_id=workflow_run_id,
            poll_interval=1.0
        )
        state_manager.start()
        set_state_manager(state_manager)
        _logger.debug("[StateManager] Started background state sync")

        # Start file manager for background file sync
        file_manager = FileManager(
            server_url=server_url,
            workflow_run_id=workflow_run_id,
            project_folder=project_folder,
            poll_interval=2.0
        )
        file_manager.start()
        set_file_manager(file_manager)
        _logger.log(TRACE, "[FileManager] Started background file sync")

        # Main loop
        while True:
            status = result.get("status")

            _logger.debug(f"[Status: {status}]")

            if status == "completed":
                # Final sync to ensure all files are downloaded
                if 'file_manager' in locals():
                    file_manager.final_sync()
                    file_manager.stop()
                    set_file_manager(None)

                print()
                print("=" * 80)
                print(f"{Colors.GREEN}Workflow completed successfully!{Colors.RESET}")
                print("=" * 80)
                return True

            if status == "error":
                # Final sync to ensure all files are downloaded
                if 'file_manager' in locals():
                    file_manager.final_sync()
                    file_manager.stop()
                    set_file_manager(None)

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

                # Convert API response dict directly to engine dataclass (no Pydantic imports needed)
                engine_request = _convert_dict_to_engine_request(interaction)

                # Handle interaction using existing CLI handler
                try:
                    user_response = interaction_handler.handle(engine_request)
                    t_after_input = time.time()
                    _logger.debug(f"[TIMING] User input received at {t_after_input}")
                except KeyboardInterrupt:
                    print("\n\nCancelled by user")
                    return False

                # Convert response to API format (returns dict, no Pydantic needed)
                t0 = time.time()
                api_response = _convert_engine_to_api_response(user_response)
                t1 = time.time()
                _logger.debug(f"[TIMING] _convert_engine_to_api_response: {(t1-t0)*1000:.0f}ms")

                # Record time of user response for timing
                last_user_response_time = time.time()

                # Send response
                respond_request = {
                    "workflow_run_id": workflow_run_id,
                    "interaction_id": interaction.get("interaction_id"),
                    "response": api_response  # Already a dict
                }
                t2 = time.time()
                _logger.debug(f"[TIMING] Build respond_request: {(t2-t1)*1000:.0f}ms")

                _debug_request("POST", f"{server_url}/workflow/respond", respond_request)
                request_start = time.time()
                time_since_input = (request_start - t_after_input) * 1000
                _logger.debug(f"[TIMING] About to send request - {time_since_input:.0f}ms since user input")

                # Show immediate feedback that we're processing
                print(f"\r{Colors.CYAN}Processing...{Colors.RESET}", end='', flush=True)

                if use_streaming:
                    # Use SSE streaming for real-time progress and cancellation support
                    sse_result = _stream_sse_request(
                        session,
                        f"{server_url}/workflow/{workflow_run_id}/stream/respond",
                        method='post',
                        json_data=respond_request,
                        timeout=300
                    )

                    t_post = time.time()
                    elapsed_ms = (t_post - request_start) * 1000

                    if sse_result["type"] == "error":
                        print(f"{Colors.RED}Error: {sse_result['data'].get('message')}{Colors.RESET}")
                        return False
                    elif sse_result["type"] == "cancelled":
                        print(f"{Colors.YELLOW}Request cancelled{Colors.RESET}")
                        return False
                    elif sse_result["type"] == "interaction":
                        # Convert SSE response to expected format
                        result = {
                            "status": "awaiting_input",
                            "workflow_run_id": workflow_run_id,
                            "interaction_request": sse_result["data"]
                        }
                    elif sse_result["type"] == "complete":
                        result = {
                            "status": "completed",
                            "workflow_run_id": workflow_run_id,
                            "result": sse_result["data"]
                        }
                    else:
                        result = {
                            "status": sse_result["type"],
                            "workflow_run_id": workflow_run_id
                        }

                    _logger.debug(f"[DEBUG] SSE request took: {elapsed_ms:.0f}ms")

                else:
                    # Use traditional blocking request
                    resp = _make_request_with_timer(
                        session, 'post', f"{server_url}/workflow/respond",
                        message="Processing",
                        json=respond_request,
                        timeout=300
                    )
                    t_post = time.time()

                    elapsed_ms = (t_post - request_start) * 1000
                    time_since_user_ms = (t_post - last_user_response_time) * 1000

                    _logger.debug(f"[DEBUG] request took: {elapsed_ms:.0f}ms")

                    if resp.status_code != 200:
                        _debug_response(resp.status_code, {"error": resp.text}, elapsed_ms, time_since_user_ms)
                        print(f"{Colors.RED}Error sending response: {resp.text}{Colors.RESET}")
                        return False

                    t_json_start = time.time()
                    result = resp.json()
                    t_json_end = time.time()
                    _logger.debug(f"[DEBUG] resp.json() took: {(t_json_end-t_json_start)*1000:.0f}ms")

                    _debug_response(resp.status_code, result, elapsed_ms, time_since_user_ms)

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
                            f"{server_url}/workflow/{workflow_run_id}/status",
                            timeout=30
                        )
                        if status_resp.status_code == 200:
                            status_result = status_resp.json()
                            new_status = status_result.get("status")

                            if new_status != "processing":
                                # Status changed - fetch full response with interaction_request
                                _logger.debug(f"[Status changed to: {new_status}]")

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
        _logger.exception(f"Workflow error: {e}")
        return False

    finally:
        # Cleanup file manager (may already be stopped in completed/error handlers)
        if 'file_manager' in locals() and file_manager._running:
            file_manager.final_sync()
            file_manager.stop()
            set_file_manager(None)
            _logger.log(TRACE, f"[FileManager] Stopped (synced {file_manager.get_stats()['files_synced']} files)")

        # Cleanup state manager
        if 'state_manager' in locals():
            state_manager.stop()
            set_state_manager(None)
            _logger.debug("[StateManager] Stopped")
