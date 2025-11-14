"""
Workflow Manager - Orchestrates module execution based on JSON workflow definition
"""

import json
import os
from typing import Dict, Any, Optional
from .module_interface import Module
from .module_registry import ModuleRegistry
from .state_manager import StateManager
from .parameter_resolver import ParameterResolver
from .execution_context import ExecutionContext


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
        services: Optional[Dict[str, Any]] = None
    ):
        """
        Initialize workflow manager

        Args:
            workflow_path: Path to workflow JSON file
            state_path: Optional path to persist state
            services: Optional dictionary of services to provide to modules
        """
        self.workflow_path = workflow_path
        self.workflow = self._load_workflow(workflow_path)

        # Initialize core components
        self.state = StateManager(state_path)
        self.resolver = ParameterResolver(self.state)
        self.registry = ModuleRegistry()
        self.context = ExecutionContext(
            state_manager=self.state,
            parameter_resolver=self.resolver,
            services=services or {},
            config=self.workflow.get('config', {})
        )

        # Register modules (would be auto-discovered in full implementation)
        self.registry.discover_modules()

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
            return json.load(f)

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

    def run(self) -> bool:
        """
        Execute the entire workflow

        Returns:
            True if workflow completed successfully, False otherwise
        """
        workflow_name = self.workflow.get('workflow', {}).get('name', 'unnamed')
        self.context.logger.info(f"\n{'='*80}")
        self.context.logger.info(f"Starting workflow: {workflow_name}")
        self.context.logger.info(f"{'='*80}\n")

        steps = self.workflow.get('steps', [])

        for step_config in steps:
            success = self._execute_step(step_config)
            if not success:
                self.context.logger.error(f"\n{'='*80}")
                self.context.logger.error("Workflow failed")
                self.context.logger.error(f"{'='*80}\n")
                return False

        self.context.logger.info(f"\n{'='*80}")
        self.context.logger.info("Workflow completed successfully!")
        self.context.logger.info(f"{'='*80}\n")

        return True

    def _execute_step(self, step_config: Dict[str, Any]) -> bool:
        """
        Execute a single step (pipeline of modules)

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

        # Track module outputs within this step
        module_outputs = {}

        for i, module_config in enumerate(modules):
            success, outputs = self._execute_module(module_config, module_outputs)
            if not success:
                self.context.logger.error(f"Step '{step_id}' failed at module {i+1}")
                return False

            # Merge outputs into module_outputs for next modules
            module_outputs.update(outputs)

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

        try:
            # Get module from registry
            module = self.registry.get_module(module_id)

            # Resolve inputs
            raw_inputs = module_config.get('inputs', {})
            resolved_inputs = self.resolver.resolve(raw_inputs, module_outputs)

            # Validate inputs
            is_valid, error_msg = module.validate_inputs(resolved_inputs)
            if not is_valid:
                self.context.logger.error(f"Module '{module_id}' validation failed: {error_msg}")
                return False, {}

            # Execute module
            self.context.logger.debug(f"Executing module: {module_id}")
            outputs = module.execute(resolved_inputs, self.context)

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
