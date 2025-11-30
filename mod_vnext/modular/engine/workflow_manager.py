"""
Workflow Manager - Orchestrates module execution based on JSON workflow definition

🚨 CRITICAL DESIGN PRINCIPLE 🚨
This file is CORE ENGINE code and must be 100% GENERIC.

NEVER hardcode workflow-specific values:
  ❌ NO hardcoded field names (e.g., 'aesthetic_concepts', 'sora', 'video_prompts')
  ❌ NO hardcoded groups or categories
  ❌ NO workflow-specific logic or assumptions

✅ ALL workflow-specific data must come from:
  - Workflow JSON configuration
  - Module outputs stored in state
  - Dynamic retrieval from state (e.g., self.state.get('_all_groups'))

See DESIGN_PRINCIPLES.md for full guidelines.
"""

import json
import os
from typing import Dict, Any, Optional, Generator
from .module_interface import (
    Module,
    InteractionRequest,
    InteractionResponse,
    WorkflowEvent,
    EventType,
    MessageLevel,
    InteractiveModule,
    ExecutableModule
)
from .module_registry import ModuleRegistry
from .state_manager import StateManager
from .parameter_resolver import ParameterResolver
from .execution_context import ExecutionContext
from .retry_manager import RetryManager
from .interaction_handler import InteractionHandler


class WorkflowManager:
    """
    Manages workflow execution by:
    - Loading workflow JSON definition
    - Executing steps in sequence
    - Managing state and module output passing
    - Handling errors and recovery
    """

    def __init__(
        self,
        workflow_path: str,
        state_path: Optional[str] = None,
        services: Optional[Dict[str, Any]] = None,
        status_port: Optional[int] = None,
        project_folder: Optional[str] = None,
        interaction_handler: Optional[InteractionHandler] = None,
        api_mode: bool = False
    ):
        """
        Initialize workflow manager

        Args:
            workflow_path: Path to workflow JSON file
            state_path: Optional path to persist state
            services: Optional dictionary of services to provide to modules
            status_port: Optional port for centralized status server
            project_folder: Optional project folder path for status display
            interaction_handler: Optional custom interaction handler (defaults to CLI)
            api_mode: If True, use APIInteractionHandler instead of CLI
        """
        self.workflow_path = workflow_path
        self.workflow = self._load_workflow(workflow_path)

        # Store workflow directory for file reference resolution
        self.workflow_dir = os.path.dirname(os.path.abspath(workflow_path))

        # Store status server configuration
        self.status_port = status_port
        self.project_folder = project_folder or os.path.dirname(os.path.abspath(workflow_path))
        self.status_client = None  # Will be initialized in run() if status_port is provided

        # Initialize core components
        self.state = StateManager(state_path)

        # Load config: merge workflow-embedded config with external config.json
        workflow_config = self.workflow.get('config', {})
        external_config = self._load_external_config()
        merged_config = {**external_config, **workflow_config}  # workflow config takes precedence

        self.resolver = ParameterResolver(self.state, base_dir=self.workflow_dir, config=merged_config)
        self.registry = ModuleRegistry()

        # Ensure workflow_dir is in services
        services_dict = services or {}
        services_dict['workflow_dir'] = self.workflow_dir

        self.context = ExecutionContext(
            state_manager=self.state,
            parameter_resolver=self.resolver,
            services=services_dict,
            config=merged_config
        )

        # Set workflow_path on context for modules that need it (e.g., usage history)
        self.context.workflow_path = self.workflow_dir

        # Initialize retry manager
        self.retry_manager = RetryManager(self.context)

        # Initialize interaction handler (must be provided or created by caller)
        self.api_mode = api_mode
        self.interaction_handler = interaction_handler  # Can be None if no interactive modules

        # For API mode, track pending interaction
        self.pending_interaction: Optional[InteractionRequest] = None
        self.pending_module_context: Optional[Dict[str, Any]] = None

        # Register modules (would be auto-discovered in full implementation)
        self.registry.discover_modules()

        # Build module name lookup map: {step_id: {module_name: module_index}}
        self.module_name_map = self._build_module_name_map()

        # Initialize resume tracking
        # Use the same directory as state_path if provided, otherwise use workflow directory
        if state_path:
            state_dir = os.path.dirname(state_path)
            # Handle case where state_path is just a filename
            if not state_dir:
                state_dir = '.'
        else:
            state_dir = os.path.dirname(workflow_path)

        # Use a different filename for workflow resume state to avoid conflicts
        self.workflow_state_file = os.path.join(state_dir, 'workflow_resume.json')
        self.resume_from_step = None

    def cleanup_status_client(self, success: bool = True):
        """Clean up status client connection"""
        if self.status_client:
            try:
                reason = "completed" if success else "failed"
                self.status_client.disconnect(reason=reason)
                self.status_client = None
            except Exception as e:
                self.context.logger.debug(f"Error disconnecting status client: {e}")

    def _load_workflow(self, path: str) -> Dict[str, Any]:
        """
        Load workflow from JSON file

        Args:
            path: Path to workflow JSON

        Returns:
            Workflow dictionary

        Raises:
            FileNotFoundError: If file doesn't exist
            json.JSONDecodeError: If JSON is invalid
        """
        if not os.path.exists(path):
            raise FileNotFoundError(f"Workflow file not found: {path}")

        with open(path, 'r', encoding='utf-8') as f:
            workflow = json.load(f)

        # Resolve step references (supports external step files)
        return self._resolve_step_references(workflow, os.path.dirname(os.path.abspath(path)))

    def _resolve_step_references(self, workflow: Dict[str, Any], workflow_dir: str) -> Dict[str, Any]:
        """
        Resolve $ref in steps array, loading external step files.

        Supports both inline steps and external step file references:
        - Inline: {"step_id": "...", "modules": [...]}
        - External: {"$ref": "steps/1_user_input/step.json", "type": "json"}

        Args:
            workflow: Workflow dictionary
            workflow_dir: Directory containing the workflow file

        Returns:
            Workflow with resolved step references
        """
        steps = workflow.get('steps', [])
        resolved_steps = []

        for step in steps:
            if isinstance(step, dict) and '$ref' in step:
                # Load step from external file
                step_content = self._load_step_file(step['$ref'], workflow_dir)
                resolved_steps.append(step_content)
            else:
                # Inline step, use as-is
                resolved_steps.append(step)

        workflow['steps'] = resolved_steps
        return workflow

    def _load_step_file(self, step_path: str, workflow_dir: str) -> Dict[str, Any]:
        """
        Load step file and adjust relative $ref paths.

        When a step is loaded from an external file (e.g., steps/1_user_input/step.json),
        any $ref paths within that step are relative to the step file's directory.
        This method adjusts those paths to be relative to the workflow root directory.

        Args:
            step_path: Path to step file (relative to workflow directory)
            workflow_dir: Directory containing the workflow file

        Returns:
            Step dictionary with adjusted $ref paths
        """
        full_path = os.path.join(workflow_dir, step_path)

        if not os.path.exists(full_path):
            raise FileNotFoundError(f"Step file not found: {step_path} (resolved to: {full_path})")

        with open(full_path, 'r', encoding='utf-8') as f:
            step_content = json.load(f)

        # Adjust all $ref paths to be relative to workflow root
        step_rel_dir = os.path.dirname(step_path)  # e.g., "steps/1_user_input"
        if step_rel_dir:
            step_content = self._adjust_ref_paths(step_content, step_rel_dir)

        return step_content

    def _adjust_ref_paths(self, obj: Any, prefix: str) -> Any:
        """
        Recursively adjust $ref paths by prepending step directory.

        Converts relative paths in step files to be relative to workflow root.
        For example, if a step at "steps/1_user_input/step.json" references
        "prompts/foo.txt", this becomes "steps/1_user_input/prompts/foo.txt".

        Args:
            obj: Object to process (dict, list, or primitive)
            prefix: Directory prefix to prepend (e.g., "steps/1_user_input")

        Returns:
            Object with adjusted $ref paths
        """
        if isinstance(obj, dict):
            result = {}
            for k, v in obj.items():
                if k == '$ref' and isinstance(v, str) and not v.startswith('/') and not os.path.isabs(v):
                    # Prepend step directory to relative path
                    result[k] = os.path.join(prefix, v).replace('\\', '/')
                else:
                    result[k] = self._adjust_ref_paths(v, prefix)
            return result
        elif isinstance(obj, list):
            return [self._adjust_ref_paths(item, prefix) for item in obj]
        return obj

    def _load_external_config(self) -> Dict[str, Any]:
        """
        Load external config.json file. Searches in order:
        1. Workflow directory (e.g., modular/workflows/oms/config.json)
        2. Modular root directory (e.g., modular/config.json)

        Returns:
            Config dictionary, or empty dict if file doesn't exist
        """
        # Search paths in priority order
        search_paths = [
            os.path.join(self.workflow_dir, 'config.json'),  # Workflow-specific config
            os.path.join(self.workflow_dir, '..', '..', 'config.json'),  # modular/config.json (from workflows/oms/)
        ]

        for config_path in search_paths:
            config_path = os.path.normpath(config_path)
            if os.path.exists(config_path):
                try:
                    with open(config_path, 'r', encoding='utf-8') as f:
                        return json.load(f)
                except Exception:
                    continue

        return {}

    def _build_module_name_map(self) -> Dict[str, Dict[str, int]]:
        """
        Build a nested hashmap for fast module name lookups.

        Returns:
            Dict mapping step_id -> {module_name -> module_index}
        """
        name_map = {}

        for step in self.workflow.get('steps', []):
            step_id = step.get('step_id')
            if not step_id:
                continue

            step_map = {}
            for idx, module in enumerate(step.get('modules', [])):
                module_name = module.get('name')
                if module_name:
                    if module_name in step_map:
                        self.context.logger.warning(
                            f"Duplicate module name '{module_name}' in step '{step_id}' - using first occurrence"
                        )
                    else:
                        step_map[module_name] = idx

            if step_map:
                name_map[step_id] = step_map

        return name_map

    def _get_input(self, prompt: str = "> ") -> str:
        """
        Get single-line input from user using router if available

        Args:
            prompt: Prompt to display

        Returns:
            User input string
        """
        try:
            # Try to use router for TUI input
            if hasattr(self.context, 'router') and self.context.router:
                return self.context.router.prompt(prompt)
        except Exception:
            pass

        # Fallback to standard input
        return input(prompt).strip()

    def _get_multiline_input(self, prompt: str = "> ") -> str:
        """
        Get multi-line input from user with full editing capabilities.
        Uses prompt_toolkit for rich terminal input with:
        - Multi-line editing
        - Arrow keys to navigate
        - Standard editing shortcuts (Ctrl+A, Ctrl+E, etc.)
        - Press Esc+Enter or Meta+Enter to submit (or Ctrl+D on empty line)

        Args:
            prompt: Prompt to display

        Returns:
            Complete multi-line input string
        """
        try:
            # Try to use router for TUI input with multiline=True
            if hasattr(self.context, 'router') and self.context.router:
                return self.context.router.prompt(prompt, multiline=True)
        except Exception:
            pass

        try:
            from prompt_toolkit import prompt as pt_prompt
            from prompt_toolkit.key_binding import KeyBindings

            # Create custom key bindings
            kb = KeyBindings()

            # Allow Esc+Enter or Alt+Enter to submit
            @kb.add('escape', 'enter')
            @kb.add('c-d')  # Ctrl+D also submits
            def _(event):
                event.current_buffer.validate_and_handle()

            result = pt_prompt(
                prompt,
                multiline=True,
                key_bindings=kb
            )
            return result.strip()

        except ImportError:
            # Fallback to basic input if prompt_toolkit not available
            self.context.logger.warning("prompt_toolkit not installed, using basic input")
            return input(prompt).strip()
        except (EOFError, KeyboardInterrupt):
            return ""

    def _register_builtin_modules(self):
        """Register built-in modules (in full implementation, would auto-discover)"""
        # Import and register modules
        # from poc.modules.user.text_input import TextInputModule
        # from poc.modules.prompt.template import TemplateModule
        # from poc.modules.display.print_text import PrintTextModule
        # from poc.modules.io.save_json import SaveJSONModule

        # self.registry.register(TextInputModule())
        # self.registry.register(TemplateModule())
        # self.registry.register(PrintTextModule())
        # self.registry.register(SaveJSONModule())

    def _save_workflow_state(self, completed_step_index: int, step_id: str) -> None:
        """
        Save workflow state after completing a step

        Args:
            completed_step_index: Index of the completed step
            step_id: ID of the completed step
        """
        try:
            import datetime

            # Get state data grouped by step
            state_by_step = self.state.get_state_grouped_by_step()

            # Count total variables for logging
            total_vars = sum(len(vars) for vars in state_by_step.values())
            self.context.logger.debug(f"Saving {total_vars} state variables across {len(state_by_step)} steps")

            # Get status display state if available
            status_display_state = None
            try:
                from engine.workflow_status import get_status_display
                display = get_status_display()
                status_display_state = display.get_state()
            except Exception:
                pass

            workflow_state = {
                'workflow_path': self.workflow_path,
                'completed_step_index': completed_step_index,
                'completed_step_id': step_id,
                'timestamp': datetime.datetime.now().isoformat(),
                'state_by_step': state_by_step,
                'status_display': status_display_state,
                'retry_history': self.retry_manager.history
            }

            # Ensure directory exists
            state_dir = os.path.dirname(self.workflow_state_file)
            if state_dir:
                os.makedirs(state_dir, exist_ok=True)

            with open(self.workflow_state_file, 'w', encoding='utf-8') as f:
                json.dump(workflow_state, f, indent=2, default=str)

            self.context.logger.info(f"💾 Saved workflow progress to: {self.workflow_state_file}")
            self.context.logger.info(f"   You can safely stop and resume from step: {step_id}")

        except Exception as e:
            import traceback
            self.context.logger.error(f"Failed to save workflow state: {str(e)}")
            self.context.logger.debug(f"Traceback: {traceback.format_exc()}")

    def _load_workflow_state(self) -> Optional[Dict[str, Any]]:
        """
        Load workflow state from file if it exists

        Returns:
            Workflow state dict or None if file doesn't exist
        """
        if not os.path.exists(self.workflow_state_file):
            return None

        try:
            with open(self.workflow_state_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            self.context.logger.warning(f"Failed to load workflow state: {str(e)}")
            return None

    def _cleanup_workspace_files(self) -> None:
        """
        Clean up workspace files when starting fresh.
        Deletes all files in the workspace directory except logs folder.
        """
        try:
            ws_dir = self.context.project_folder
            if not ws_dir or not os.path.exists(ws_dir):
                return

            deleted_count = 0
            kept_count = 0

            for item in os.listdir(ws_dir):
                item_path = os.path.join(ws_dir, item)

                # Skip logs directory
                if item == 'logs' or item.startswith('.'):
                    kept_count += 1
                    continue

                try:
                    if os.path.isfile(item_path):
                        os.remove(item_path)
                        deleted_count += 1
                        self.context.logger.debug(f"Deleted file: {item}")
                    elif os.path.isdir(item_path):
                        import shutil
                        shutil.rmtree(item_path)
                        deleted_count += 1
                        self.context.logger.debug(f"Deleted directory: {item}")
                except Exception as e:
                    self.context.logger.warning(f"Failed to delete {item}: {e}")

            if deleted_count > 0:
                self.context.logger.info(f"🗑️  Cleaned workspace: deleted {deleted_count} items (kept logs)")

        except Exception as e:
            self.context.logger.warning(f"Failed to clean workspace: {str(e)}")

    def _extract_status_display_from_state(self) -> Optional[Dict[str, Any]]:
        """
        Extract status display state from workflow state variables using workflow config.

        The workflow JSON can define a `status_display_config` section that specifies
        how to extract display values from state variables:

        "status_display_config": {
            "mappings": [
                {
                    "display_key": "duration",
                    "state_key": "duration_selection",
                    "extract": "video_duration"  // nested field to extract from dict
                },
                {
                    "display_key": "theme",
                    "state_key": "theme_selection",
                    "extract": "value",
                    "fallback": "split_before:-"  // for string: take part before " - "
                },
                {
                    "display_key": "tones",
                    "state_key": "tone_selection",
                    "extract": "selected_options[].label",  // array extraction
                    "is_array": true
                },
                {
                    "display_key": "aesthetic_title",
                    "state_key": "selected_concept",
                    "extract": "aesthetic_title"
                }
            ]
        }

        Returns:
            Dictionary with status display data, or None if extraction fails
        """
        import re

        extracted = {}

        try:
            # Get status display config from workflow
            status_config = self.workflow.get('status_display_config', {})
            mappings = status_config.get('mappings', [])

            if not mappings:
                self.context.logger.debug("No status_display_config.mappings found in workflow")
                return None

            for mapping in mappings:
                display_key = mapping.get('display_key')
                state_key = mapping.get('state_key')
                extract_path = mapping.get('extract')
                fallback = mapping.get('fallback')
                is_array = mapping.get('is_array', False)

                if not display_key or not state_key:
                    continue

                if not self.state.has(state_key):
                    continue

                state_value = self.state.get(state_key)
                self.context.logger.debug(f"Extracting {display_key} from {state_key}: type={type(state_value)}")

                extracted_value = None

                # Handle dict extraction
                if isinstance(state_value, dict):
                    if extract_path:
                        # Check for array extraction pattern: "field[].subfield"
                        if '[].' in extract_path:
                            array_field, sub_field = extract_path.split('[].')
                            array_data = state_value.get(array_field, [])
                            if isinstance(array_data, list):
                                extracted_value = [
                                    item.get(sub_field) for item in array_data
                                    if isinstance(item, dict) and sub_field in item
                                ]
                        else:
                            # Simple nested field extraction
                            extracted_value = state_value.get(extract_path)
                    else:
                        # No extract path, use whole dict
                        extracted_value = state_value

                # Handle string extraction with fallback
                elif isinstance(state_value, str):
                    if fallback:
                        if fallback.startswith('split_before:'):
                            separator = fallback[len('split_before:'):]
                            extracted_value = state_value.split(separator)[0].strip()
                        elif fallback.startswith('regex:'):
                            pattern = fallback[len('regex:'):]
                            match = re.search(pattern, state_value)
                            if match:
                                extracted_value = match.group(1) if match.groups() else match.group(0)
                        elif fallback == 'as_is':
                            extracted_value = state_value
                    else:
                        extracted_value = state_value

                # Handle other types
                else:
                    extracted_value = state_value

                if extracted_value is not None:
                    extracted[display_key] = extracted_value
                    self.context.logger.debug(f"Extracted {display_key}: {extracted_value}")

            self.context.logger.debug(f"Total extracted fields: {list(extracted.keys())}")
            return extracted if extracted else None

        except Exception as e:
            import traceback
            self.context.logger.debug(f"Failed to extract status display from state: {e}")
            self.context.logger.debug(traceback.format_exc())
            return None

    def _check_and_resume(self) -> Optional[int]:
        """
        Check for saved workflow state and ask user if they want to resume

        Returns:
            Index of step to resume from, or None to start fresh
        """
        self.context.logger.debug(f"Checking for saved state at: {self.workflow_state_file}")

        saved_state = self._load_workflow_state()
        if not saved_state:
            self.context.logger.debug("No saved state found, starting fresh")
            return None

        completed_step = saved_state.get('completed_step_id', 'unknown')
        timestamp = saved_state.get('timestamp', 'unknown')
        next_step_index = saved_state.get('completed_step_index', -1) + 1

        steps = self.workflow.get('steps', [])

        # Check if workflow already completed all steps
        if next_step_index >= len(steps):
            self.context.logger.info("")
            self.context.logger.info("=" * 80)
            self.context.logger.info("WORKFLOW ALREADY COMPLETE")
            self.context.logger.info("=" * 80)
            self.context.logger.info(f"Last completed step: {completed_step}")
            self.context.logger.info(f"Completed at: {timestamp}")
            self.context.logger.info("")
            self.context.logger.info("All steps have been completed.")

            # Loop until valid input
            while True:
                self.context.logger.info("Type 'f' to start FRESH, or press Ctrl+C to exit: ")

                try:
                    user_input = self._get_input("> ").lower().strip()
                    self.context.logger.info("")

                    if user_input == 'f':
                        self.context.logger.info("Starting fresh workflow (saved state will be overwritten)")
                        # Clear retry history when starting fresh
                        self.retry_manager.history.clear()
                        # Clean up workspace files (keep logs)
                        self._cleanup_workspace_files()
                        self.context.logger.info("")
                        return None
                    else:
                        self.context.logger.info("Invalid input. Please type 'f' for fresh, or press Ctrl+C to exit.")
                        self.context.logger.info("")
                        continue

                except (KeyboardInterrupt, EOFError):
                    self.context.logger.info("")
                    self.context.logger.info("Exiting.")
                    self.context.logger.info("")
                    import sys
                    sys.exit(0)

        next_step_id = steps[next_step_index].get('step_id', 'unknown')

        self.context.logger.info("")
        self.context.logger.info("=" * 80)
        self.context.logger.info("SAVED WORKFLOW STATE DETECTED")
        self.context.logger.info("=" * 80)
        self.context.logger.info(f"Last completed step: {completed_step}")
        self.context.logger.info(f"Saved at: {timestamp}")
        self.context.logger.info(f"Next step would be: {next_step_id}")
        self.context.logger.info("")

        # Loop until valid input
        while True:
            self.context.logger.info("Type 'r' to RESUME, 'f' to start FRESH: ")

            try:
                user_input = self._get_input("> ").lower().strip()
                self.context.logger.info("")

                if user_input == 'f':
                    self.context.logger.info("Starting fresh workflow (saved state will be overwritten)")
                    # Clear retry history when starting fresh
                    self.retry_manager.history.clear()
                    # Clean up workspace files (keep logs)
                    self._cleanup_workspace_files()
                    self.context.logger.info("")
                    return None
                elif user_input == 'r':
                    # Store the full saved state for status display to use
                    self._loaded_state = saved_state

                    # Restore state - support both old flat format and new grouped format
                    state_by_step = saved_state.get('state_by_step', {})
                    if state_by_step:
                        # New grouped format
                        total_vars = 0
                        for step_id_key, step_vars in state_by_step.items():
                            for key, value in step_vars.items():
                                self.state.set(key, value)
                                self.state.state_step_mapping[key] = step_id_key
                                total_vars += 1
                        self.context.logger.info(f"Resuming from step: {next_step_id}")
                        self.context.logger.info(f"Restored {total_vars} state variables from {len(state_by_step)} steps")
                    else:
                        # Old flat format (backward compatibility)
                        state_data = saved_state.get('state', {})
                        for key, value in state_data.items():
                            self.state.set(key, value)
                        self.context.logger.info(f"Resuming from step: {next_step_id}")
                        self.context.logger.info(f"Restored {len(state_data)} state variables")

                    # Restore retry history if available
                    retry_history = saved_state.get('retry_history', {})
                    if retry_history:
                        self.retry_manager.history = retry_history
                        total_attempts = sum(len(attempts) for attempts in retry_history.values())
                        self.context.logger.info(f"Restored retry history: {len(retry_history)} modules, {total_attempts} total attempts")

                    self.context.logger.info("")
                    return next_step_index
                else:
                    self.context.logger.info("Invalid input. Please type 'r' to resume or 'f' for fresh.")
                    self.context.logger.info("")
                    continue

            except (KeyboardInterrupt, EOFError):
                self.context.logger.info("")
                self.context.logger.info("Starting fresh workflow")
                self.context.logger.info("")
                return None

    def _replace_step_templates(self, value: Any, step_number: int, step_id: str, total_steps: int) -> Any:
        """
        Replace template variables in strings with actual values.

        Supports:
        - {step_number}: 1-based step index
        - {step_id}: Step identifier
        - {total_steps}: Total number of steps

        Args:
            value: The value to process (can be str, dict, list, or other)
            step_number: Current step number (1-based)
            step_id: Current step ID
            total_steps: Total number of steps in workflow

        Returns:
            Value with templates replaced
        """
        if isinstance(value, str):
            # Replace all template variables
            return (value
                    .replace('{step_number}', str(step_number))
                    .replace('{step_id}', step_id)
                    .replace('{total_steps}', str(total_steps)))
        elif isinstance(value, dict):
            # Recursively process dictionary values
            return {k: self._replace_step_templates(v, step_number, step_id, total_steps)
                    for k, v in value.items()}
        elif isinstance(value, list):
            # Recursively process list items
            return [self._replace_step_templates(item, step_number, step_id, total_steps)
                    for item in value]
        else:
            # Return other types as-is
            return value

    def run(self) -> bool:
        """
        Execute the entire workflow

        Returns:
            True if workflow completed successfully, False otherwise
        """
        workflow_name = self.workflow.get('workflow', {}).get('name', 'unnamed')

        # Check for saved state and ask user about resuming
        resume_from_index = self._check_and_resume()

        # Initialize centralized status client if status_port is provided
        print(f"[DEBUG] workflow_manager.run(): status_port = {self.status_port}")
        if self.status_port:
            print(f"[DEBUG] Attempting to connect to status server on port {self.status_port}")
            try:
                import sys
                sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))))
                from status.status_client import StatusClientWrapper

                self.status_client = StatusClientWrapper(
                    status_port=self.status_port,
                    project_folder=self.project_folder,
                    workflow_name=workflow_name
                )
                print(f"[DEBUG] StatusClientWrapper created")

                # Try to connect to status server
                print(f"[DEBUG] Calling status_client.start()...")
                if self.status_client.start():
                    self.context.logger.info(f"Connected to status server on port {self.status_port}")
                    print(f"[DEBUG] Connected successfully! project_id={self.status_client.client.project_id}")
                    # Register status_client with StatusDisplay so updates get forwarded
                    from engine.workflow_status import get_status_display
                    local_display = get_status_display()
                    print(f"[DEBUG] Registering forwarder with StatusDisplay...")
                    local_display.set_status_client_forwarder(self.status_client)
                    print(f"[DEBUG] Forwarder registered")
                else:
                    print(f"[DEBUG] Connection failed")
                    self.context.logger.info(f"Status server not available on port {self.status_port}, continuing without status display")
                    self.status_client = None
            except Exception as e:
                print(f"[DEBUG] Exception during status client init: {e}")
                import traceback
                traceback.print_exc()
                self.context.logger.warning(f"Failed to initialize status client: {e}")
                self.status_client = None
        else:
            print(f"[DEBUG] No status_port provided, skipping status server connection")

        # Initialize status display (router is already started by run_workflow.py)
        # Load status display state on resume
        try:
            from engine.workflow_status import get_status_display

            router = self.context.router  # Use the router passed in via context
            display = get_status_display()

            # If resuming, always extract status display from state variables
            # (Don't trust saved 'status_display' - it may contain unresolved references)
            if resume_from_index is not None and hasattr(self, '_loaded_state'):
                if router:
                    router.write_info("Extracting status display data from state variables...")
                extracted_state = self._extract_status_display_from_state()
                if extracted_state:
                    display.load_state(extracted_state)
                    # If using centralized status client, load state into it as well
                    if self.status_client:
                        self.status_client.load_state(extracted_state)
                    if router:
                        router.write_info(f"Status display restored: {list(extracted_state.keys())}")
                else:
                    if router:
                        router.write_warning("No status display data found in state")
        except Exception as e:
            # Log the error but continue
            self.context.logger.warning(f"Status display initialization failed: {e}")
            import traceback
            self.context.logger.debug(traceback.format_exc())

        self.context.logger.info(f"\n{'='*80}")
        self.context.logger.info(f"Starting workflow: {workflow_name}")
        self.context.logger.info(f"{'='*80}\n")

        steps = self.workflow.get('steps', [])
        total_steps = len(steps)

        try:
            for step_index, step_config_orig in enumerate(steps):
                step_id = step_config_orig.get('step_id', 'unknown')
                step_number = step_index + 1  # 1-based numbering

                # Apply template replacement to the entire step config
                step_config = self._replace_step_templates(
                    step_config_orig,
                    step_number,
                    step_id,
                    total_steps
                )

                step_name = step_config.get('name', step_id)

                # Skip completed steps if resuming
                if resume_from_index is not None and step_index < resume_from_index:
                    self.context.logger.info(f"Skipping completed step: {step_id}")
                    continue

                # Note: Current step display is now handled by workflow JSON's explicit set_step calls
                # This avoids duplicate banner prints

                success = self._execute_step(step_config)
                if not success:
                    # Check if this is a jump_back request (not a failure)
                    self.context.logger.debug(f"Step returned False. Checking for jump_back flag: {self.state.has('_jump_back_step_id')}")
                    if self.state.has('_jump_back_step_id'):
                        target_step_id = self.state.get('_jump_back_step_id')
                        target_module_index = self.state.get('_jump_back_module_index')
                        target_module_name = self.state.get('_jump_back_target_module_name')
                        self.context.logger.debug(f"Jump back detected: target_step_id={target_step_id}, target_module_index={target_module_index}, target_module_name={target_module_name}")

                        # Clear the flags
                        self.state.delete('_jump_back_step_id')
                        self.state.delete('_jump_back_module_index')
                        self.state.delete('_jump_back_target_module_name')

                        # Find the target step index
                        target_step_index = None
                        for idx, step in enumerate(steps):
                            if step.get('step_id') == target_step_id:
                                target_step_index = idx
                                break

                        if target_step_index is None:
                            self.context.logger.error(f"Target step '{target_step_id}' not found")
                            return False

                        # Clear state from target point onwards
                        self.context.logger.info(f"Clearing state from {target_step_id} onwards...")

                        # Clear retry history for modules in target step and onwards
                        # EXCEPTION: Don't clear modules that come AFTER the target module in the same step
                        # This allows conversation history to persist when jumping back within a step
                        modules_to_clear = []
                        # target_module_name was already retrieved from state above
                        found_target = False

                        for step_idx in range(target_step_index, len(steps)):
                            step = steps[step_idx]
                            for module_config in step.get('modules', []):
                                module_id = module_config.get('module_id')
                                module_name = module_config.get('name')
                                current_module_key = module_name or module_id

                                # If this is the target step and we haven't found the target module yet
                                if step_idx == target_step_index and target_module_name:
                                    if current_module_key == target_module_name:
                                        found_target = True
                                    # Don't clear modules that come after the target in the same step
                                    if not found_target:
                                        continue

                                # Retry history is keyed by module name if available, otherwise module_id
                                if module_name:
                                    modules_to_clear.append(module_name)
                                elif module_id:
                                    modules_to_clear.append(module_id)

                        # Clear retry history for these modules
                        cleared_count = 0
                        for module_key in modules_to_clear:
                            if module_key in self.retry_manager.history:
                                del self.retry_manager.history[module_key]
                                cleared_count += 1

                        if cleared_count > 0:
                            self.context.logger.info(f"Cleared retry history for {cleared_count} modules from {target_step_id} onwards")

                        # Restart from target step with special module index
                        # Apply template replacement for jump back target
                        target_step_number = target_step_index + 1
                        step_config_orig = steps[target_step_index]
                        step_config = self._replace_step_templates(
                            step_config_orig,
                            target_step_number,
                            target_step_id,
                            total_steps
                        )
                        step_config['_start_from_module_index'] = target_module_index

                        try:
                            success = self._execute_step(step_config)
                        except Exception as e:
                            self.context.logger.error(f"Error during jump back execution: {e}")
                            import traceback
                            self.context.logger.error(traceback.format_exc())
                            success = False

                        # Remove the special flag
                        if '_start_from_module_index' in step_config:
                            del step_config['_start_from_module_index']

                        if not success:
                            # Check for nested jump back request
                            if self.state.has('_jump_back_step_id'):
                                # Nested jump back - restart the whole workflow
                                self.context.logger.info("Nested jump back detected, restarting workflow...")
                                return self.run()

                            self.context.logger.error(f"\n{'='*80}")
                            self.context.logger.error(f"Workflow failed after jump back to {target_step_id}, module {target_module_index}")
                            self.context.logger.error(f"{'='*80}\n")
                            return False

                        # Save state after jump back
                        self._save_workflow_state(target_step_index, target_step_id)

                        # Continue from the step after the target
                        for next_step_index in range(target_step_index + 1, len(steps)):
                            next_step_config = steps[next_step_index]
                            next_step_id = next_step_config.get('step_id', 'unknown')

                            success = self._execute_step(next_step_config)
                            if not success:
                                # Check again for nested jump backs
                                if self.state.has('_jump_back_step_id'):
                                    # Recursive jump back - restart the whole process
                                    return self.run()

                                self.context.logger.error(f"\n{'='*80}")
                                self.context.logger.error("Workflow failed")
                                self.context.logger.error(f"{'='*80}\n")
                                return False

                            self._save_workflow_state(next_step_index, next_step_id)

                        # All steps completed
                        self.context.logger.info(f"\n{'='*80}")
                        self.context.logger.info("Workflow completed successfully!")
                        self.context.logger.info(f"{'='*80}\n")
                        return True
                    else:
                        self.context.logger.error(f"\n{'='*80}")
                        self.context.logger.error("Workflow failed")
                        self.context.logger.error(f"{'='*80}\n")

                        # Note: Don't stop TextualRouter here - let run_workflow.py handle it
                        return False

                # Save workflow state after successful step completion
                self._save_workflow_state(step_index, step_id)

            self.context.logger.info(f"\n{'='*80}")
            self.context.logger.info("Workflow completed successfully!")
            self.context.logger.info(f"{'='*80}\n")

            # Note: TextualRouter will be stopped by run_workflow.py
            # Note: workflow_resume.json is preserved for manual cleanup
            # Delete it manually if you want a fresh start

            return True

        except KeyboardInterrupt:
            self.context.logger.info(f"\n{'='*80}")
            self.context.logger.info("Workflow cancelled by user (Ctrl+C)")
            self.context.logger.info(f"{'='*80}\n")
            self.context.logger.info("Progress has been saved. You can resume later with:")
            self.context.logger.info(f"  python modular/run_workflow.py --workflow-template <path> --project-folder {self.project_folder}")

            # Disconnect from status server with cancelled reason
            if self.status_client:
                try:
                    self.status_client.client.disconnect(reason="cancelled")
                except Exception:
                    pass

            return False

    # =========================================================================
    # Event Creation Helpers
    # =========================================================================

    def _event(
        self,
        event_type: EventType,
        message: str = "",
        level: MessageLevel = MessageLevel.INFO,
        **kwargs
    ) -> WorkflowEvent:
        """Create a workflow event with default context."""
        return WorkflowEvent(
            event_type=event_type,
            message=message,
            level=level,
            **kwargs
        )

    def _msg(self, message: str, level: MessageLevel = MessageLevel.INFO) -> WorkflowEvent:
        """Shorthand for creating a message event."""
        return self._event(EventType.MESSAGE, message=message, level=level)

    def _progress(self, current: int, total: int, step_name: str = "") -> WorkflowEvent:
        """Create a progress event."""
        return self._event(
            EventType.PROGRESS,
            message=f"Step {current}/{total}: {step_name}",
            current_step=current,
            total_steps=total,
            step_name=step_name
        )

    # =========================================================================
    # Generator-Based Execution (Event-Driven API)
    # =========================================================================

    def run_iter(self) -> Generator[WorkflowEvent, Optional[InteractionResponse], bool]:
        """
        Execute the workflow as a generator that yields events.

        This is the event-driven API for UI integration. The UI:
        1. Creates a WorkflowManager
        2. Calls run_iter() to get a generator
        3. Iterates over events, rendering each one
        4. When NEEDS_INPUT event is received, collects user input
        5. Sends response back via generator.send(response)
        6. Continues iteration until workflow completes

        Yields:
            WorkflowEvent: Events for UI to render (messages, progress, input requests)

        Returns:
            bool: True if workflow completed successfully

        Example:
            manager = WorkflowManager(...)
            gen = manager.run_iter()

            try:
                event = next(gen)
                while True:
                    if event.event_type == EventType.NEEDS_INPUT:
                        # Collect user input based on event.interaction_request
                        response = collect_user_input(event.interaction_request)
                        event = gen.send(response)
                    else:
                        # Render the event (message, progress, etc.)
                        render_event(event)
                        event = next(gen)
            except StopIteration as e:
                success = e.value  # True or False
        """
        workflow_name = self.workflow.get('workflow', {}).get('name', 'unnamed')

        yield self._msg(f"Starting workflow: {workflow_name}", MessageLevel.HEADER)

        # Check for saved state and handle resume
        yield self._msg("Checking for saved state...", MessageLevel.MUTED)
        resume_from_index = yield from self._check_and_resume_iter()

        # Initialize status client if needed
        if self.status_port:
            yield self._msg(f"Connecting to status server on port {self.status_port}...", MessageLevel.MUTED)
            connected = self._init_status_client(workflow_name)
            if connected:
                yield self._msg("Connected to status server", MessageLevel.SUCCESS)
            else:
                yield self._msg("Status server not available, continuing without", MessageLevel.WARNING)

        # Initialize status display on resume
        if resume_from_index is not None:
            yield from self._restore_status_display_iter()

        yield self._event(EventType.WORKFLOW_START, message=workflow_name)

        steps = self.workflow.get('steps', [])
        total_steps = len(steps)

        try:
            for step_index, step_config_orig in enumerate(steps):
                step_id = step_config_orig.get('step_id', 'unknown')
                step_number = step_index + 1

                # Apply template replacement
                step_config = self._replace_step_templates(
                    step_config_orig, step_number, step_id, total_steps
                )
                step_name = step_config.get('name', step_id)

                # Skip completed steps if resuming
                if resume_from_index is not None and step_index < resume_from_index:
                    yield self._msg(f"Skipping completed step: {step_id}", MessageLevel.MUTED)
                    continue

                yield self._progress(step_number, total_steps, step_name)

                # Execute step (yields events)
                success = yield from self._execute_step_iter(step_config)

                if not success:
                    # Check for jump_back request
                    if self.state.has('_jump_back_step_id'):
                        # Handle jump back (recursive call)
                        result = yield from self._handle_jump_back_iter(steps, total_steps)
                        return result
                    else:
                        yield self._event(
                            EventType.WORKFLOW_ERROR,
                            message="Workflow failed",
                            level=MessageLevel.ERROR
                        )
                        return False

                # Save state after successful step
                self._save_workflow_state(step_index, step_id)
                yield self._event(
                    EventType.DATA_SAVED,
                    message=f"Progress saved after {step_id}",
                    file_path=self.workflow_state_file,
                    data_type="state"
                )

            yield self._event(
                EventType.WORKFLOW_COMPLETE,
                message="Workflow completed successfully!",
                level=MessageLevel.SUCCESS
            )
            return True

        except KeyboardInterrupt:
            yield self._msg("Workflow cancelled by user", MessageLevel.WARNING)
            self.cleanup_status_client(success=False)
            return False

    def _check_and_resume_iter(self) -> Generator[WorkflowEvent, Optional[InteractionResponse], Optional[int]]:
        """
        Check for saved state and handle resume via events.

        Yields events for UI, yields NEEDS_INPUT for resume choice.
        Returns the step index to resume from, or None to start fresh.
        """
        saved_state = self._load_workflow_state()
        if not saved_state:
            yield self._msg("No saved state found, starting fresh", MessageLevel.MUTED)
            return None

        completed_step = saved_state.get('completed_step_id', 'unknown')
        timestamp = saved_state.get('timestamp', 'unknown')
        next_step_index = saved_state.get('completed_step_index', -1) + 1
        steps = self.workflow.get('steps', [])

        # Check if workflow already completed
        if next_step_index >= len(steps):
            yield self._msg("Workflow already complete", MessageLevel.HEADER)
            yield self._msg(f"Last completed: {completed_step} at {timestamp}", MessageLevel.INFO)

            # Create interaction request for fresh start choice
            from .module_interface import InteractionType
            request = InteractionRequest(
                interaction_type=InteractionType.CONFIRM,
                interaction_id="resume_complete_workflow",
                title="Workflow Complete",
                prompt="All steps have been completed. Start fresh?",
                yes_label="Start Fresh",
                no_label="Exit"
            )

            # Yield event and wait for response in single expression
            response = yield self._event(
                EventType.NEEDS_INPUT,
                interaction_request=request
            )

            if response and response.value:
                self.retry_manager.history.clear()
                self._cleanup_workspace_files()
                yield self._msg("Starting fresh workflow", MessageLevel.INFO)
                return None
            else:
                # User chose to exit
                import sys
                sys.exit(0)

        next_step_id = steps[next_step_index].get('step_id', 'unknown')

        yield self._msg("Saved workflow state detected", MessageLevel.HEADER)
        yield self._msg(f"Last completed: {completed_step}", MessageLevel.INFO)
        yield self._msg(f"Saved at: {timestamp}", MessageLevel.MUTED)
        yield self._msg(f"Next step: {next_step_id}", MessageLevel.INFO)

        # Create interaction request for resume choice
        from .module_interface import InteractionType, SelectOption
        request = InteractionRequest(
            interaction_type=InteractionType.SELECT_FROM_LIST,
            interaction_id="resume_choice",
            title="Resume or Start Fresh?",
            prompt="Choose how to proceed:",
            options=[
                SelectOption(id="resume", label="Resume", description=f"Continue from {next_step_id}"),
                SelectOption(id="fresh", label="Start Fresh", description="Delete saved state and restart")
            ],
            min_selections=1,
            max_selections=1
        )

        # Yield event and wait for response in single expression
        response = yield self._event(EventType.NEEDS_INPUT, interaction_request=request)

        if response and len(response.selected_indices) > 0:
            choice_idx = response.selected_indices[0]
            if choice_idx == 1:  # Fresh
                self.retry_manager.history.clear()
                self._cleanup_workspace_files()
                yield self._msg("Starting fresh workflow", MessageLevel.INFO)
                return None
            else:  # Resume
                self._loaded_state = saved_state
                self._restore_state_from_saved(saved_state)
                yield self._msg(f"Resuming from step: {next_step_id}", MessageLevel.SUCCESS)
                return next_step_index

        # Default to fresh start
        return None

    def _restore_state_from_saved(self, saved_state: Dict[str, Any]) -> None:
        """Restore state variables from saved workflow state."""
        state_by_step = saved_state.get('state_by_step', {})
        if state_by_step:
            for step_id_key, step_vars in state_by_step.items():
                for key, value in step_vars.items():
                    self.state.set(key, value)
                    self.state.state_step_mapping[key] = step_id_key
        else:
            # Old flat format
            state_data = saved_state.get('state', {})
            for key, value in state_data.items():
                self.state.set(key, value)

        # Restore retry history
        retry_history = saved_state.get('retry_history', {})
        if retry_history:
            self.retry_manager.history = retry_history

    def _restore_status_display_iter(self) -> Generator[WorkflowEvent, None, None]:
        """Restore status display from saved state."""
        try:
            from engine.workflow_status import get_status_display
            display = get_status_display()

            extracted_state = self._extract_status_display_from_state()
            if extracted_state:
                display.load_state(extracted_state)
                if self.status_client:
                    self.status_client.load_state(extracted_state)
                yield self._msg(f"Status display restored: {list(extracted_state.keys())}", MessageLevel.MUTED)
            else:
                yield self._msg("No status display data found in state", MessageLevel.WARNING)
        except Exception as e:
            yield self._msg(f"Status display restoration failed: {e}", MessageLevel.WARNING)

    def _init_status_client(self, workflow_name: str) -> bool:
        """Initialize status client connection. Returns True if connected."""
        try:
            import sys
            sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))))
            from status.status_client import StatusClientWrapper

            self.status_client = StatusClientWrapper(
                status_port=self.status_port,
                project_folder=self.project_folder,
                workflow_name=workflow_name
            )

            if self.status_client.start():
                from engine.workflow_status import get_status_display
                local_display = get_status_display()
                local_display.set_status_client_forwarder(self.status_client)
                return True

            self.status_client = None
            return False
        except Exception:
            self.status_client = None
            return False

    def _execute_step_iter(
        self,
        step_config: Dict[str, Any]
    ) -> Generator[WorkflowEvent, Optional[InteractionResponse], bool]:
        """
        Execute a single step, yielding events.

        This is a generator version of _execute_step that yields events
        instead of printing directly.
        """
        step_id = step_config.get('step_id', 'unknown')
        description = step_config.get('description', '')
        modules = step_config.get('modules', [])

        yield self._event(
            EventType.MODULE_START,
            message=f"Step: {step_id}",
            level=MessageLevel.HEADER,
            module_id=step_id,
            module_name=description
        )

        if description:
            yield self._msg(description, MessageLevel.MUTED)

        self.state.set_current_step(step_id)
        # Also set step_id on context for modules that need it (e.g., usage history)
        self.context.step_id = step_id

        module_outputs = {}
        module_name_to_index = self.module_name_map.get(step_id, {})
        start_from_module = step_config.get('_start_from_module_index', 0)

        i = start_from_module
        while i < len(modules):
            module_config = modules[i]
            module_id = module_config.get('module_id', 'unknown')

            yield self._msg(f"[Module {i}] {module_id}", MessageLevel.DEBUG)

            # Execute module (yields events for interactive modules)
            success, outputs = yield from self._execute_module_iter(module_config, module_outputs)

            if not success:
                yield self._event(
                    EventType.MODULE_ERROR,
                    message=f"Step '{step_id}' failed at module {i+1}",
                    level=MessageLevel.ERROR,
                    module_id=module_id
                )
                return False

            module_outputs.update(outputs)

            # Handle retry logic - jump back to target module when retry is requested
            retry_config = module_config.get('retryable', {})
            if retry_config.get('enabled', False) and outputs.get('retry_requested', False):
                target_module_name = retry_config.get('target_module_name')
                if target_module_name and target_module_name in module_name_to_index:
                    target_index = module_name_to_index[target_module_name]

                    # Get retry feedback and previous response for the target module
                    retry_feedback = outputs.get('retry_feedback', '')

                    # Get the previous API response so it can be included in the retry request
                    target_module_config = modules[target_index]
                    outputs_to_state = target_module_config.get('outputs_to_state', {})
                    prev_response = None
                    for output_key, state_key in outputs_to_state.items():
                        if output_key in ['response', 'response_text']:
                            prev_response = self.state.get(state_key)
                            break

                    # Store retry context in state for the API module to use
                    if prev_response:
                        self.state.set('_retry_previous_response', prev_response)
                    if retry_feedback:
                        self.state.set('_retry_feedback', retry_feedback)
                        yield self._msg(f"Retry with feedback: {retry_feedback[:50]}...", MessageLevel.INFO)
                    else:
                        yield self._msg(f"Retry requested, jumping back to '{target_module_name}'", MessageLevel.INFO)

                    i = target_index
                    continue  # Don't increment i, we're jumping back
                else:
                    yield self._msg(f"Retry requested but target module '{target_module_name}' not found", MessageLevel.WARNING)

            i += 1

        self.state.save_step_output(step_id, module_outputs)

        yield self._event(
            EventType.MODULE_COMPLETE,
            message=f"Step completed: {step_id}",
            level=MessageLevel.SUCCESS,
            module_id=step_id
        )

        return True

    def _execute_module_iter(
        self,
        module_config: Dict[str, Any],
        module_outputs: Dict[str, Any]
    ) -> Generator[WorkflowEvent, Optional[InteractionResponse], tuple[bool, Dict[str, Any]]]:
        """
        Execute a module, yielding events for interactive modules.

        For interactive modules, yields NEEDS_INPUT event and waits for response.
        """
        module_id = module_config.get('module_id')
        if not module_id:
            yield self._msg("Module config missing 'module_id'", MessageLevel.ERROR)
            return False, {}

        # Set current module name on context (for usage history, etc.)
        # Use 'name' from config if available, otherwise fall back to module_id
        module_name = module_config.get('name', module_id)
        self.context.current_module_name = module_name

        try:
            module = self.registry.get_module(module_id)
            raw_inputs = module_config.get('inputs', {}).copy()

            # Inject jump_back_options if present
            retryable = module_config.get('retryable', {})
            if retryable.get('enabled') and retryable.get('jump_back_options'):
                raw_inputs['jump_back_options'] = retryable['jump_back_options']

            resolved_inputs = self.resolver.resolve(raw_inputs, module_outputs)

            is_valid, error_msg = module.validate_inputs(resolved_inputs)
            if not is_valid:
                yield self._msg(f"Module '{module_id}' validation failed: {error_msg}", MessageLevel.ERROR)
                return False, {}

            # Check module type and execute accordingly
            if isinstance(module, InteractiveModule):
                # Interactive module - get request, yield for UI, execute with response
                interaction_request = module.get_interaction_request(resolved_inputs, self.context)

                # Yield the interaction request for UI and wait for response
                response = yield self._event(
                    EventType.NEEDS_INPUT,
                    interaction_request=interaction_request,
                    module_id=module_id
                )

                # Execute with user's response
                outputs = module.execute_with_response(resolved_inputs, self.context, response)
            else:
                # ExecutableModule - run synchronously
                outputs = module.execute(resolved_inputs, self.context)

            # Store resolved inputs for retry
            outputs[f'_resolved_inputs_{module_id}'] = resolved_inputs

            # Map outputs to state
            output_mapping = module_config.get('outputs_to_state', {})
            for module_output_key, state_key in output_mapping.items():
                value = self._get_nested_value(outputs, module_output_key)
                self.state.set(state_key, value)

            return True, outputs

        except KeyError as e:
            yield self._msg(f"Module '{module_id}' not found: {e}", MessageLevel.ERROR)
            return False, {}
        except Exception as e:
            yield self._msg(f"Module '{module_id}' execution failed: {e}", MessageLevel.ERROR)
            return False, {}

    def _handle_jump_back_iter(
        self,
        steps: list,
        total_steps: int
    ) -> Generator[WorkflowEvent, Optional[InteractionResponse], bool]:
        """Handle jump back request in event-driven mode."""
        target_step_id = self.state.get('_jump_back_step_id')
        target_module_index = self.state.get('_jump_back_module_index')

        # Clear flags
        self.state.delete('_jump_back_step_id')
        self.state.delete('_jump_back_module_index')
        self.state.delete('_jump_back_target_module_name')

        # Find target step
        target_step_index = None
        for idx, step in enumerate(steps):
            if step.get('step_id') == target_step_id:
                target_step_index = idx
                break

        if target_step_index is None:
            yield self._msg(f"Target step '{target_step_id}' not found", MessageLevel.ERROR)
            return False

        yield self._msg(f"Jumping back to {target_step_id}, Module {target_module_index + 1}", MessageLevel.HEADER)

        # Execute from target step
        step_config = self._replace_step_templates(
            steps[target_step_index],
            target_step_index + 1,
            target_step_id,
            total_steps
        )
        step_config['_start_from_module_index'] = target_module_index

        success = yield from self._execute_step_iter(step_config)
        if not success:
            return False

        self._save_workflow_state(target_step_index, target_step_id)

        # Continue with remaining steps
        for next_idx in range(target_step_index + 1, len(steps)):
            next_config = self._replace_step_templates(
                steps[next_idx],
                next_idx + 1,
                steps[next_idx].get('step_id'),
                total_steps
            )

            success = yield from self._execute_step_iter(next_config)
            if not success:
                if self.state.has('_jump_back_step_id'):
                    return (yield from self._handle_jump_back_iter(steps, total_steps))
                return False

            self._save_workflow_state(next_idx, steps[next_idx].get('step_id'))

        yield self._event(
            EventType.WORKFLOW_COMPLETE,
            message="Workflow completed successfully!",
            level=MessageLevel.SUCCESS
        )
        return True

    def _resolve_module_index(self, step_id: str, module_target) -> Optional[int]:
        """
        Resolve module_target (name or index) to index within specified step.
        Uses pre-built hashmap for O(1) name lookups.

        Args:
            step_id: The step ID containing the target module
            module_target: Either a module name (str) or index (int)

        Returns:
            Resolved module index, or None if not found
        """
        # Find the step config to get module count for validation
        step_config = None
        for step in self.workflow.get('steps', []):
            if step.get('step_id') == step_id:
                step_config = step
                break

        if not step_config:
            self.context.logger.error(f"Step '{step_id}' not found in workflow")
            return None

        modules = step_config.get('modules', [])

        # If already an index, validate and return
        if isinstance(module_target, int):
            if 0 <= module_target < len(modules):
                return module_target
            else:
                self.context.logger.error(
                    f"Module index {module_target} out of bounds for step '{step_id}' (has {len(modules)} modules)"
                )
                return None

        # If string, use hashmap for O(1) lookup
        if isinstance(module_target, str):
            step_map = self.module_name_map.get(step_id, {})
            if module_target in step_map:
                return step_map[module_target]

            self.context.logger.error(
                f"Module name '{module_target}' not found in step '{step_id}'"
            )
            return None

        self.context.logger.error(f"Invalid module_target type: {type(module_target)}")
        return None

    def _execute_step(self, step_config: Dict[str, Any]) -> bool:
        """
        Execute a single step (pipeline of modules) with inline retry support

        Args:
            step_config: Step configuration from workflow JSON

        Returns:
            True if step succeeded, False otherwise
        """
        step_id = step_config.get('step_id', 'unknown')
        description = step_config.get('description', '')
        modules = step_config.get('modules', [])

        self.context.logger.info(f"\n{'─'*80}")
        self.context.logger.info(f"Step: {step_id}")
        if description:
            self.context.logger.info(f"Description: {description}")
        self.context.logger.info(f"{'─'*80}\n")

        # Set current step for state tracking
        self.state.set_current_step(step_id)

        # Track module outputs within this step
        module_outputs = {}

        # Get module name → index mapping for this step from pre-built hashmap
        module_name_to_index = self.module_name_map.get(step_id, {})

        # Check if we should start from a specific module (for jump_back)
        start_from_module = step_config.get('_start_from_module_index', 0)

        # Use while loop instead of for loop to support jumping back for retry
        i = start_from_module
        while i < len(modules):
            module_config = modules[i]
            module_id = module_config.get('module_id', 'unknown')

            # Log module execution with index
            self.context.logger.debug(f"[Module {i}] {module_id}")
            if module_id == 'unknown':
                self.context.logger.error(f"Module {i} config: {module_config}")
                self.context.logger.error(f"Module {i} keys: {list(module_config.keys()) if isinstance(module_config, dict) else 'NOT A DICT'}")

            success, outputs = self._execute_module(module_config, module_outputs)
            if not success:
                self.context.logger.error(f"Step '{step_id}' failed at module {i+1}")
                return False

            # Debug: Check what outputs we got
            self.context.logger.debug(f"Module {i} outputs keys: {list(outputs.keys())}")
            if 'retry_requested' in outputs:
                self.context.logger.debug(f"retry_requested = {outputs['retry_requested']}")

            # Merge outputs into module_outputs for next modules
            module_outputs.update(outputs)

            # Check if this module is requesting a jump back to a previous step
            retry_config = module_config.get('retryable', {})
            self.context.logger.debug(f"Module {i} retry_config: {retry_config}")
            jump_back_options = retry_config.get('jump_back_options', {})

            if retry_config.get('enabled', False) and outputs.get('jump_back_requested', False):
                jump_back_target = outputs.get('jump_back_target')
                if jump_back_target and jump_back_target in jump_back_options:
                    jump_config = jump_back_options[jump_back_target]

                    # Support both new and legacy field names
                    target_step_id = jump_config.get('target_step_id', jump_config.get('step_id'))
                    module_target = jump_config.get('target_module_name', jump_config.get('module_index'))

                    if target_step_id is None:
                        self.context.logger.error("Jump back target missing step reference")
                        return False

                    if module_target is None:
                        self.context.logger.error("Jump back target missing module reference")
                        return False

                    # Resolve module_target to actual index
                    target_module_index = self._resolve_module_index(target_step_id, module_target)

                    if target_module_index is None:
                        return False  # Error already logged

                    self.context.logger.debug(
                        f"Resolved jump_back target '{module_target}' in step '{target_step_id}' "
                        f"→ module index {target_module_index}"
                    )

                    # Check if this is an intra-step jump (target is within current step)
                    if target_step_id == step_id:
                        # Intra-step jump: use inline loop mechanism (same as retry)
                        self.context.logger.info("")
                        self.context.logger.info("=" * 80)
                        self.context.logger.info(f"Looping back to Module {target_module_index + 1} ({module_target})")
                        self.context.logger.info("=" * 80)
                        self.context.logger.info("")

                        # Clear outputs from target module onwards to ensure fresh re-execution
                        for clear_idx in range(target_module_index, len(modules)):
                            clear_module = modules[clear_idx]
                            clear_output_mapping = clear_module.get('outputs_to_state', {})
                            for state_key in clear_output_mapping.values():
                                if self.state.has(state_key):
                                    self.state.delete(state_key)

                        # Jump back using inline loop (same as retry mechanism)
                        i = target_module_index
                        continue

                    # Inter-step jump: use the step restart handler
                    self.context.logger.info("")
                    self.context.logger.info("=" * 80)
                    self.context.logger.info(f"Jumping back to {target_step_id}, Module {target_module_index + 1}")
                    self.context.logger.info("=" * 80)
                    self.context.logger.info("")

                    # Set a flag to restart from specific point
                    self.context.logger.debug(f"Setting jump_back flags: target_step_id={target_step_id}, target_module_index={target_module_index}, target_module_name={module_target}")
                    self.state.set('_jump_back_step_id', target_step_id)
                    self.state.set('_jump_back_module_index', target_module_index)
                    self.state.set('_jump_back_target_module_name', module_target)
                    self.context.logger.debug(f"Jump_back flags set. State has flag: {self.state.has('_jump_back_step_id')}")

                    # Exit current step to trigger restart
                    self.context.logger.debug("Returning False to trigger jump back handler")
                    return False

            # Check if this module is requesting retry of a previous module
            if retry_config.get('enabled', False) and outputs.get('retry_requested', False):
                self.context.logger.debug(f"Retry requested at module {i}, retry_config: {retry_config}")

                # Support both new and legacy field names
                module_target = retry_config.get('target_module_name', retry_config.get('retry_module_index'))
                self.context.logger.debug(f"module_target: {module_target}")

                if module_target is None:
                    self.context.logger.error("Retry requested but no retry target specified")
                    return False

                # Resolve module_target to index (supports both name and index)
                if isinstance(module_target, str):
                    # Name-based lookup
                    if module_target not in module_name_to_index:
                        self.context.logger.error(
                            f"Retry target module name '{module_target}' not found in step"
                        )
                        return False
                    resolved_retry_index = module_name_to_index[module_target]
                else:
                    # Index-based (backward compatible)
                    resolved_retry_index = int(module_target)

                # Validate index bounds
                if resolved_retry_index < 0 or resolved_retry_index >= len(modules):
                    self.context.logger.error(f"Invalid retry index: {resolved_retry_index}")
                    return False

                self.context.logger.debug(
                    f"Resolved retry target '{module_target}' → module index {resolved_retry_index}"
                )

                target_module_config = modules[resolved_retry_index]
                target_module_id = target_module_config.get('module_id')
                self.context.logger.debug(f"Target module: {resolved_retry_index} - {target_module_id}")

                # Get retry parameters
                modifiable_params = retry_config.get('modifiable_params', [])
                max_retries = retry_config.get('max_retries', None)  # None = unlimited

                # Resolve target module inputs first (needed for model filtering)
                target_inputs = target_module_config.get('inputs', {})
                resolved_target_inputs = self.resolver.resolve(target_inputs, module_outputs)

                # Filter parameters based on current model
                # Extract model from ai_config hierarchy
                ai_config_module = resolved_target_inputs.get('ai_config', {})
                ai_config_global = self.context.services.get('ai_config', {})
                merged_ai_config = {**ai_config_global, **ai_config_module}
                current_model = merged_ai_config.get('model', '')

                filtered_params = []
                for param in modifiable_params:
                    # Skip temperature for o1 models (they don't support it)
                    if param == 'temperature' and current_model.startswith('o1'):
                        continue
                    filtered_params.append(param)
                modifiable_params = filtered_params

                # Get feedback configuration
                feedback_config = retry_config.get('feedback', {})
                feedback_enabled = feedback_config.get('enabled', False)

                # Record the attempt that just happened (before asking for retry)
                # Get the outputs from the most recent execution

                # Find the target module's outputs in module_outputs
                # We need to get the response from the API call
                target_outputs = {}
                for key, value in module_outputs.items():
                    if key.startswith(target_module_id) or 'response' in key:
                        target_outputs[key] = value

                # Get the actual resolved inputs that were used during execution
                resolved_inputs_key = f'_resolved_inputs_{target_module_id}'
                actual_resolved_inputs = module_outputs.get(resolved_inputs_key)

                # Debug: log what we found
                if actual_resolved_inputs is not None:
                    self.context.logger.debug(f"Found actual resolved inputs for {target_module_id}")
                    if 'messages' in actual_resolved_inputs:
                        self.context.logger.debug(f"Messages array has {len(actual_resolved_inputs['messages'])} messages")
                else:
                    self.context.logger.debug(f"No actual resolved inputs found for {target_module_id}, using re-resolved inputs")

                # Use actual resolved inputs if available, otherwise fall back to re-resolving
                inputs_to_record = actual_resolved_inputs if actual_resolved_inputs is not None else resolved_target_inputs

                # Get current attempt number BEFORE recording
                attempt_number = len(self.retry_manager.history.get(target_module_id, [])) + 1

                # Record this attempt
                self.retry_manager.record_attempt(target_module_id, attempt_number, inputs_to_record, target_outputs)

                # Check max retries if specified
                if max_retries is not None and attempt_number >= max_retries:
                    self.context.logger.warning(f"Maximum retries ({max_retries}) reached")
                    return False

                # Show retry options
                self.context.logger.info("")
                self.context.logger.info("=" * 80)
                self.context.logger.info(f"Retry requested for [Module {resolved_retry_index}] {target_module_id}")
                self.context.logger.info(f"Attempt #{attempt_number}")

                # Display history if not first attempt
                if attempt_number > 1:
                    self.retry_manager._display_history(target_module_id, modifiable_params)

                self.context.logger.info("")
                self.context.logger.info("Modify parameters for regeneration:")
                self.context.logger.info("")

                # Parameter descriptions
                param_descriptions = {
                    'temperature': 'AI creativity (0.0=focused, 2.0=creative)',
                    'prompt': 'The full prompt text',
                    'model': 'AI model to use',
                    'max_tokens': 'Maximum response length'
                }

                option_num = 1
                for param in modifiable_params:
                    desc = param_descriptions.get(param, '')
                    if desc:
                        self.context.logger.info(f"  {option_num}. {param} - {desc}")
                    else:
                        self.context.logger.info(f"  {option_num}. {param}")
                    option_num += 1
                
                # Add feedback option if enabled
                feedback_option_num = None
                if feedback_enabled:
                    feedback_option_num = option_num
                    feedback_label = feedback_config.get('display_label', 'Add feedback/guidance')
                    self.context.logger.info(f"  {option_num}. feedback - {feedback_label}")
                    option_num += 1
                
                done_option_num = option_num
                self.context.logger.info("")
                self.context.logger.info(f"Press Enter to continue, or select option (1-{done_option_num-1}):")

                # Collect parameter modifications
                modified_params = {}
                feedback_text = None
                
                while True:
                    try:
                        selection = self._get_input("> ")
                        self.context.logger.debug(f"Retry menu selection: '{selection}'")

                        # Empty input (just Enter) means Done
                        if not selection:
                            self.context.logger.debug("Empty selection, breaking retry loop")
                            break
                        
                        # Check if it's feedback option
                        if feedback_enabled and feedback_option_num and selection == str(feedback_option_num):
                            # Check if this is group-based feedback
                            is_group_based = feedback_config.get('group_based', False)

                            if is_group_based:
                                # Get retry groups from module outputs
                                retry_groups = outputs.get('retry_groups', [])
                                if not retry_groups:
                                    self.context.logger.warning("No retry groups specified")
                                    continue

                                # Get jump_back_options from retry config
                                jump_back_options = retry_config.get('jump_back_options', {})

                                # Show per-group feedback menu
                                import json
                                group_feedback = {}

                                # Store retry groups list for template
                                self.state.set('_retry_groups', retry_groups)

                                # Build and display feedback menu
                                self.context.logger.info("")
                                self.context.logger.info("=" * 60)
                                self.context.logger.info("Feedback Options:")
                                self.context.logger.info("")

                                # Option numbers for each group
                                group_option_start = 1
                                for idx, group_name in enumerate(retry_groups):
                                    self.context.logger.info(f"  {group_option_start + idx}. {group_name.upper()} - Add feedback for this group")

                                # Jump back options after groups
                                jump_back_option_start = group_option_start + len(retry_groups)
                                jump_back_keys = list(jump_back_options.keys())
                                for idx, jump_key in enumerate(jump_back_keys):
                                    jump_config = jump_back_options[jump_key]
                                    description = jump_config.get('description', jump_key)
                                    self.context.logger.info(f"  {jump_back_option_start + idx}. {description}")

                                self.context.logger.info("")
                                self.context.logger.info("  r. Retry all groups (regenerate without feedback)")
                                self.context.logger.info("")
                                self.context.logger.info("Press Enter to continue with current feedback, or select option:")

                                # Collect feedback in a loop until user presses Enter
                                while True:
                                    try:
                                        fb_selection = self._get_input("> ")

                                        # Empty input means continue
                                        if not fb_selection:
                                            break

                                        # 'r' means retry all without additional feedback
                                        if fb_selection.lower() == 'r':
                                            self.context.logger.info("Retrying all groups without additional feedback")
                                            break

                                        try:
                                            opt_num = int(fb_selection)

                                            # Check if it's a group option
                                            if group_option_start <= opt_num < jump_back_option_start:
                                                group_idx = opt_num - group_option_start
                                                if group_idx < len(retry_groups):
                                                    group_name = retry_groups[group_idx]
                                                    self.context.logger.info("")
                                                    self.context.logger.info(f"Enter feedback for {group_name.upper()}:")
                                                    self.context.logger.info("(What should change? What to avoid? What to focus on?)")
                                                    self.context.logger.info("(Press Esc+Enter to submit, or Ctrl+D to submit)")
                                                    fb_text = self._get_multiline_input("> ")
                                                    if fb_text:
                                                        group_feedback[group_name] = fb_text
                                                        self.context.logger.info(f"Feedback recorded for {group_name.upper()}")
                                                    self.context.logger.info("")
                                                    continue

                                            # Check if it's a jump back option
                                            elif jump_back_option_start <= opt_num < jump_back_option_start + len(jump_back_keys):
                                                jump_idx = opt_num - jump_back_option_start
                                                jump_key = jump_back_keys[jump_idx]
                                                jump_config = jump_back_options[jump_key]

                                                # Store the jump back target in state
                                                target_step = jump_config.get('target_step_id')
                                                target_module = jump_config.get('target_module_name')

                                                self.context.logger.info(f"Jumping back to: {jump_config.get('description', jump_key)}")

                                                # Set jump back state and return to trigger the jump
                                                self.state.set('_jump_back_requested', True)
                                                self.state.set('_jump_back_target_step', target_step)
                                                self.state.set('_jump_back_target_module', target_module)

                                                return True  # Return to allow workflow to handle jump

                                            else:
                                                self.context.logger.warning("Invalid selection")

                                        except ValueError:
                                            self.context.logger.warning("Please enter a number, 'r', or press Enter to continue")

                                    except (EOFError, KeyboardInterrupt):
                                        break

                                # Store group feedback as JSON for template use
                                if group_feedback:
                                    feedback_text = json.dumps(group_feedback)
                                    groups_with_feedback = ', '.join([g.upper() for g in group_feedback.keys()])
                                    self.context.logger.info(f"Proceeding with feedback for: {groups_with_feedback}")
                                else:
                                    feedback_text = None
                                    self.context.logger.info("Proceeding without additional feedback")

                                self.context.logger.info("")
                            else:
                                # Regular feedback
                                self.context.logger.info("")
                                self.context.logger.info("Enter your feedback/guidance for the AI:")
                                self.context.logger.info("(What should change? What to avoid? What to focus on?)")
                                self.context.logger.info("(Press Esc+Enter to submit, or Ctrl+D to submit)")
                                feedback_text = self._get_multiline_input("> ")
                                if feedback_text:
                                    self.context.logger.info(f"Feedback recorded: {feedback_text}")
                                    self.context.logger.info("")
                            continue

                        try:
                            option_idx = int(selection)
                            param_idx = option_idx - 1
                            if 0 <= param_idx < len(modifiable_params):
                                param_name = modifiable_params[param_idx]

                                # Get current value
                                current_value = self.retry_manager._get_current_value(target_module_id, param_name)
                                if current_value is None:
                                    # Get from original config
                                    current_value = target_module_config.get('inputs', {}).get(param_name, '')

                                self.context.logger.info(f"Current value for '{param_name}': {current_value}")
                                new_value = self._get_input(f"Enter new value: ")

                                # Try to parse as number or keep as string
                                try:
                                    if '.' in new_value:
                                        new_value = float(new_value)
                                    else:
                                        new_value = int(new_value)
                                except ValueError:
                                    pass  # Keep as string

                                modified_params[param_name] = new_value
                                self.context.logger.info(f"Set {param_name} = {new_value}")
                                self.context.logger.info("")
                            else:
                                self.context.logger.warning("Invalid selection")
                        except ValueError:
                            self.context.logger.warning("Please enter a number or press Enter to continue")
                    except (EOFError, KeyboardInterrupt):
                        return False

                if not modified_params and not feedback_text:
                    self.context.logger.warning("No parameters modified and no feedback provided, using same values")

                # Get retry history (used for feedback formatting and conversation building)
                history = self.retry_manager.history.get(target_module_id, [])

                # Handle feedback accumulation
                if feedback_enabled and feedback_text:
                    template_variable = feedback_config.get('template_variable', 'retry_feedback')
                    # Note: We no longer use template-based retry for group-based feedback
                    # Group-based retry now uses messages-based approach (see lines 640+)
                    # This keeps the feedback for legacy non-group-based template retry only
                    is_group_based = feedback_config.get('group_based', False)

                    if not is_group_based:
                        # Regular feedback accumulation
                        feedback_key = f'_retry_feedback_{target_module_id}'
                        accumulated_feedback = self.state.get(feedback_key, [])
                        accumulated_feedback.append(feedback_text)

                        # Store back to state
                        self.state.set(feedback_key, accumulated_feedback)

                        # Format for template
                        if len(accumulated_feedback) == 1:
                            feedback_formatted = f"\nUser feedback: {accumulated_feedback[0]}\n"
                        else:
                            feedback_formatted = "\nUser feedback from previous attempts:\n"
                            for idx, fb in enumerate(accumulated_feedback, 1):
                                feedback_formatted += f"- Attempt {idx}: {fb}\n"
                        self.state.set(template_variable, feedback_formatted)

                # Update target module's inputs with modifications
                if 'inputs' not in target_module_config:
                    target_module_config['inputs'] = {}

                for param_name, new_value in modified_params.items():
                    target_module_config['inputs'][param_name] = new_value

                # Build conversation history from previous attempts
                # (history already retrieved earlier for feedback formatting)
                is_group_based = feedback_config.get('group_based', False) if feedback_enabled else False

                # Build messages if we have history OR feedback (don't skip first retry!)
                if history or (feedback_enabled and feedback_text):
                    messages = []

                    self.context.logger.debug(f"Building conversation history from {len(history)} previous attempts")

                    # Add each previous attempt as user + assistant message pair
                    for attempt in history:
                        attempt_inputs = attempt.get('params', {})
                        attempt_outputs = attempt.get('outputs', {})

                        # Extract user content from input (handles string, list, or dict formats)
                        user_content = self._extract_text_content(attempt_inputs.get('input', ''))

                        messages.append({"role": "user", "content": user_content})

                        # Get the response from this attempt
                        # Prefer response_text (string) for assistant messages to avoid dict content
                        response = attempt_outputs.get('response_text')
                        if not response:
                            # Fallback to response field for backward compatibility
                            for key, value in attempt_outputs.items():
                                if 'response' in key.lower():
                                    response = value
                                    break

                        if response:
                            # Ensure response is a string for OpenAI API
                            if isinstance(response, dict):
                                import json
                                response = json.dumps(response, ensure_ascii=False)
                            messages.append({"role": "assistant", "content": response})

                    # Add the new user message with feedback (if any)
                    # Check if response_format requires JSON mention
                    response_format = resolved_target_inputs.get('response_format', {})
                    needs_json_mention = (
                        isinstance(response_format, dict) and
                        response_format.get('type') == 'json_object'
                    )

                    if is_group_based and feedback_text:
                        # Format group-based feedback as a clear user message
                        import json
                        try:
                            group_feedback = json.loads(feedback_text)
                            retry_groups = self.state.get('_retry_groups', [])

                            # Build clear instructions for which groups to regenerate
                            retry_message = "Please regenerate the following groups with the feedback provided:\n\n"

                            for group_name, fb in group_feedback.items():
                                retry_message += f"{group_name.upper()} GROUP:\n"
                                retry_message += f"Feedback: {fb}\n\n"

                            # Add instruction to keep other groups unchanged
                            # Get all available groups from state (set by review modules)
                            # Uses generic '_current_groups' set by the review module
                            all_groups = self.state.get('_current_groups') or []

                            if not all_groups:
                                self.context.logger.warning("Could not determine all available groups, skipping unchanged groups message")

                            unchanged_groups = [g for g in all_groups if g not in retry_groups]
                            if unchanged_groups:
                                retry_message += f"Keep the following groups EXACTLY as they were in your previous response (no changes):\n"
                                for group_name in unchanged_groups:
                                    retry_message += f"- {group_name.upper()}\n"

                        except json.JSONDecodeError:
                            retry_message = "Please regenerate with the provided modifications."
                    elif feedback_text:
                        retry_message = feedback_text
                    else:
                        # If no feedback, check if there's a custom retry message in config
                        custom_retry_message = retry_config.get('no_feedback_message')
                        if custom_retry_message:
                            retry_message = custom_retry_message
                        else:
                            # Default generic retry request
                            retry_message = "Please try again with the modifications."

                    # Add the feedback/retry message
                    messages.append({"role": "user", "content": retry_message})

                    # Add JSON format instruction as a separate system message if needed
                    # For /chat/completions API, remind about the schema from the original prompt
                    if needs_json_mention and 'json' not in retry_message.lower():
                        # Check if this is /chat/completions API (api_endpoint defaults to 'completions')
                        api_endpoint = resolved_target_inputs.get('api_endpoint', 'completions')

                        if api_endpoint == 'completions':
                            # For /chat/completions, add strong reminder about JSON schema from original prompt
                            json_reminder = (
                                "IMPORTANT: Your response MUST be valid JSON matching the exact schema "
                                "provided in the original prompt above. Do not include any explanatory text, "
                                "markdown code fences, or other formatting. Return only the raw JSON object."
                            )
                            messages.append({"role": "system", "content": json_reminder})
                        else:
                            # For /responses API, use simpler reminder (has instructions parameter)
                            if is_group_based and feedback_text:
                                messages.append({"role": "user", "content": "Please respond in JSON format with the same structure as before."})
                            else:
                                messages.append({"role": "user", "content": "Please respond in JSON format."})

                    # Inject messages array into target module inputs as 'input'
                    target_module_config['inputs']['input'] = messages

                    # Remove old 'messages' or 'prompt' from inputs if they exist
                    if 'messages' in target_module_config['inputs']:
                        del target_module_config['inputs']['messages']
                    if 'prompt' in target_module_config['inputs']:
                        del target_module_config['inputs']['prompt']

                    self.context.logger.debug(f"Built conversation history with {len(messages)} messages")

                # Clear state from resolved_retry_index onwards
                for idx in range(resolved_retry_index, i + 1):
                    mod_config = modules[idx]
                    output_mapping = mod_config.get('outputs_to_state', {})
                    for state_key in output_mapping.values():
                        if self.state.has(state_key):
                            self.state.delete(state_key)

                # Jump back to retry_module_index to re-execute
                self.context.logger.info("")
                self.context.logger.info(f"Retrying from module {resolved_retry_index + 1}...")
                self.context.logger.info("=" * 80)
                self.context.logger.info("")

                i = resolved_retry_index
                continue

            # Move to next module
            i += 1

        # Save all module outputs as step output
        self.state.save_step_output(step_id, module_outputs)

        return True

    def _execute_module(
        self,
        module_config: Dict[str, Any],
        module_outputs: Dict[str, Any]
    ) -> tuple[bool, Dict[str, Any]]:
        """
        Execute a single module

        Args:
            module_config: Module configuration from workflow JSON
            module_outputs: Outputs from previous modules in this step

        Returns:
            Tuple of (success, output_dict)
        """
        module_id = module_config.get('module_id')
        if not module_id:
            self.context.logger.error("Module config missing 'module_id'")
            return False, {}

        return self._execute_module_once(module_id, module_config, module_outputs)

    def _execute_module_once(
        self,
        module_id: str,
        module_config: Dict[str, Any],
        module_outputs: Dict[str, Any],
        interaction_response: Optional[InteractionResponse] = None
    ) -> tuple[bool, Dict[str, Any]]:
        """
        Execute a module once (used by both retry and non-retry paths)

        Args:
            module_id: Module identifier
            module_config: Module configuration
            module_outputs: Outputs from previous modules
            interaction_response: Optional pre-provided response for interactive modules

        Returns:
            Tuple of (success, output_dict)
        """
        try:
            # Get module from registry
            module = self.registry.get_module(module_id)

            # Resolve inputs
            raw_inputs = module_config.get('inputs', {}).copy()

            # Inject jump_back_options if they exist in retryable config
            retryable = module_config.get('retryable', {})
            if retryable.get('enabled') and retryable.get('jump_back_options'):
                raw_inputs['jump_back_options'] = retryable['jump_back_options']

            resolved_inputs = self.resolver.resolve(raw_inputs, module_outputs)

            # Validate inputs
            is_valid, error_msg = module.validate_inputs(resolved_inputs)
            if not is_valid:
                self.context.logger.error(f"Module '{module_id}' validation failed: {error_msg}")
                return False, {}

            # Execute module - check if it requires interaction
            self.context.logger.debug(f"Executing module: {module_id}")

            if isinstance(module, InteractiveModule):
                # Interactive module - use two-phase execution
                if interaction_response is not None:
                    # Response provided (API mode resume or pre-collected)
                    outputs = module.execute_with_response(resolved_inputs, self.context, interaction_response)
                elif self.interaction_handler is None:
                    # No handler provided - cannot execute interactive module
                    raise ModuleExecutionError(
                        module_id,
                        "Interactive module requires an interaction handler",
                        None
                    )
                else:
                    # Need to collect interaction via handler
                    interaction_request = module.get_interaction_request(resolved_inputs, self.context)

                    # Use interaction handler to get response
                    response = self.interaction_handler.handle(interaction_request)

                    # Check for API mode awaiting input
                    if self.api_mode and response.value == "__AWAITING_INPUT__":
                        # Store context for later resume
                        self.pending_interaction = interaction_request
                        self.pending_module_context = {
                            'module_id': module_id,
                            'module_config': module_config,
                            'module_outputs': module_outputs,
                            'resolved_inputs': resolved_inputs
                        }
                        # Return special marker
                        return True, {'__awaiting_interaction__': True}

                    # Execute with collected response
                    outputs = module.execute_with_response(resolved_inputs, self.context, response)
            else:
                # ExecutableModule - direct execution
                outputs = module.execute(resolved_inputs, self.context)

            # Store resolved inputs in outputs for retry history
            # Use a module-specific key that won't conflict with other modules
            outputs[f'_resolved_inputs_{module_id}'] = resolved_inputs

            # Map outputs to state
            output_mapping = module_config.get('outputs_to_state', {})
            for module_output_key, state_key in output_mapping.items():
                # Get value from module outputs (support nested paths)
                value = self._get_nested_value(outputs, module_output_key)
                self.state.set(state_key, value)

            return True, outputs

        except KeyError as e:
            self.context.logger.error(f"Module '{module_id}' not found: {e}")
            return False, {}
        except Exception as e:
            self.context.logger.error(f"Module '{module_id}' execution failed: {e}")
            return False, {}

    def _execute_module_with_resolved_inputs(
        self,
        module_id: str,
        module_config: Dict[str, Any],
        resolved_inputs: Dict[str, Any],
        interaction_response: InteractionResponse
    ) -> tuple[bool, Dict[str, Any]]:
        """
        Execute an interactive module with pre-resolved inputs.

        This is used when resuming an interactive module in API mode.
        The inputs were already resolved when the interaction was first requested,
        so we use those stored inputs directly instead of re-resolving.

        Args:
            module_id: Module identifier
            module_config: Module configuration
            resolved_inputs: Pre-resolved inputs from initial execution
            interaction_response: User's response to the interaction

        Returns:
            Tuple of (success, output_dict)
        """
        try:
            # Get module from registry
            module = self.registry.get_module(module_id)

            # Validate inputs (they should still be valid)
            is_valid, error_msg = module.validate_inputs(resolved_inputs)
            if not is_valid:
                self.context.logger.error(f"Module '{module_id}' validation failed: {error_msg}")
                return False, {}

            # Execute module with the stored resolved inputs and provided response
            self.context.logger.debug(f"Resuming interactive module: {module_id}")

            if isinstance(module, InteractiveModule):
                outputs = module.execute_with_response(resolved_inputs, self.context, interaction_response)
            else:
                # This shouldn't happen - only interactive modules should use this path
                self.context.logger.error(f"Module '{module_id}' is not an InteractiveModule")
                return False, {}

            # Store resolved inputs in outputs for retry history
            outputs[f'_resolved_inputs_{module_id}'] = resolved_inputs

            # Map outputs to state
            output_mapping = module_config.get('outputs_to_state', {})
            for module_output_key, state_key in output_mapping.items():
                value = self._get_nested_value(outputs, module_output_key)
                self.state.set(state_key, value)

            return True, outputs

        except KeyError as e:
            self.context.logger.error(f"Module '{module_id}' not found: {e}")
            return False, {}
        except Exception as e:
            self.context.logger.error(f"Module '{module_id}' execution failed: {e}")
            return False, {}


    # =========================================================================
    # API Mode Methods - For web API integration
    # =========================================================================

    def get_pending_interaction(self) -> Optional[Dict[str, Any]]:
        """
        Get the pending interaction request (API mode).

        When running in API mode, interactive modules pause execution and
        return control to the caller. This method returns the interaction
        request that needs user input.

        Returns:
            Dictionary with interaction request data, or None if no pending interaction
        """
        if not self.pending_interaction:
            return None

        # Convert InteractionRequest to dict for JSON serialization
        req = self.pending_interaction
        return {
            'interaction_type': req.interaction_type.value,
            'interaction_id': req.interaction_id,
            'title': req.title,
            'prompt': req.prompt,
            'description': req.description,
            'options': [
                {
                    'id': opt.id,
                    'label': opt.label,
                    'description': opt.description,
                    'metadata': opt.metadata
                }
                for opt in req.options
            ],
            'min_selections': req.min_selections,
            'max_selections': req.max_selections,
            'allow_custom': req.allow_custom,
            'default_selection': req.default_selection,
            'groups': req.groups,
            'display_data': req.display_data,
            'multiline': req.multiline,
            'placeholder': req.placeholder,
            'default_value': req.default_value,
            'allow_empty': req.allow_empty,
            'yes_label': req.yes_label,
            'no_label': req.no_label,
            'default_confirm': req.default_confirm,
            'extra_options': [
                {
                    'id': opt.id,
                    'label': opt.label,
                    'description': opt.description,
                    'metadata': opt.metadata
                }
                for opt in req.extra_options
            ],
            'context': req.context
        }

    def submit_interaction_response(self, response_data: Dict[str, Any]) -> tuple[bool, Dict[str, Any]]:
        """
        Submit a response to a pending interaction (API mode).

        Args:
            response_data: Dictionary containing the user's response:
                - interaction_id: Must match pending interaction
                - value: Response value (varies by type)
                - selected_indices: For selection types
                - selected_options: For selection types (list of option dicts)
                - custom_value: For custom input
                - cancelled: True if user cancelled
                - retry_requested: True if retry was requested
                - retry_groups: List of groups to retry
                - jump_back_requested: True if jump back requested
                - jump_back_target: Target for jump back

        Returns:
            Tuple of (success, output_dict) from module execution
        """
        if not self.pending_interaction or not self.pending_module_context:
            return False, {'error': 'No pending interaction'}

        # Validate interaction_id matches
        if response_data.get('interaction_id') != self.pending_interaction.interaction_id:
            return False, {'error': 'Interaction ID mismatch'}

        # Build InteractionResponse from data
        response = InteractionResponse(
            interaction_id=response_data.get('interaction_id', ''),
            value=response_data.get('value'),
            selected_indices=response_data.get('selected_indices', []),
            selected_options=response_data.get('selected_options', []),
            custom_value=response_data.get('custom_value'),
            cancelled=response_data.get('cancelled', False),
            retry_requested=response_data.get('retry_requested', False),
            retry_groups=response_data.get('retry_groups', []),
            jump_back_requested=response_data.get('jump_back_requested', False),
            jump_back_target=response_data.get('jump_back_target', '')
        )

        # Clear pending state
        ctx = self.pending_module_context
        self.pending_interaction = None
        self.pending_module_context = None

        # Resume module execution with response
        # Use stored resolved_inputs if available to avoid re-resolution issues
        stored_resolved_inputs = ctx.get('resolved_inputs')
        if stored_resolved_inputs is not None:
            return self._execute_module_with_resolved_inputs(
                ctx['module_id'],
                ctx['module_config'],
                stored_resolved_inputs,
                response
            )
        else:
            # Fallback to re-resolution (shouldn't happen normally)
            return self._execute_module_once(
                ctx['module_id'],
                ctx['module_config'],
                ctx['module_outputs'],
                interaction_response=response
            )

    def has_pending_interaction(self) -> bool:
        """Check if there's a pending interaction waiting for response."""
        return self.pending_interaction is not None

    # =========================================================================
    # Utility Methods
    # =========================================================================

    def _get_nested_value(self, obj: Dict[str, Any], path: str) -> Any:
        """
        Get value from nested dictionary using dot-separated path

        Args:
            obj: Dictionary to navigate
            path: Dot-separated path (e.g., 'user.address.city')

        Returns:
            Value at path, or entire obj if path is empty
        """
        if not path:
            return obj

        parts = path.split('.')
        current = obj

        for part in parts:
            if isinstance(current, dict):
                current = current.get(part)
            else:
                return None

            if current is None:
                return None

        return current

    def _extract_text_content(self, data) -> str:
        """Extract text from various input formats (string, list, dict)."""
        if not data:
            return '[No input found]'
        if isinstance(data, str):
            return data
        if isinstance(data, list):
            parts = [self._extract_text_content(item) for item in data]
            return '\n\n'.join(p for p in parts if p and p != '[No input found]')
        if isinstance(data, dict):
            # Try common text fields
            for key in ('content', 'text'):
                if key in data:
                    return self._extract_text_content(data[key])
            return str(data)
        return str(data)
