"""
Base class for workflow steps.

Provides common functionality for all workflow steps including:
- Step output construction and validation
- Reference resolution
- File I/O operations
- Refinement support
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List
import json
import os
from datetime import datetime


class BaseStep(ABC):
    """Abstract base class for all workflow steps."""

    def __init__(
        self,
        step_id: str,
        step_config: Dict,
        workflow: Dict,
        user_inputs: Dict,
        step_outputs_cache: Dict,
        ws_folder: str,
        project_folder: str,
        ai_provider: Any,
        logger: Any
    ):
        """
        Initialize the step.

        Args:
            step_id: Step identifier (e.g., 'step2')
            step_config: Step configuration from workflow
            workflow: Full workflow definition
            user_inputs: Shared user inputs dictionary
            step_outputs_cache: Shared step outputs cache
            ws_folder: Workspace folder path
            project_folder: Project folder path
            ai_provider: AI provider instance (OpenAI/Claude)
            logger: Logger instance
        """
        self.step_id = step_id
        self.step_config = step_config
        self.workflow = workflow
        self.user_inputs = user_inputs
        self.step_outputs_cache = step_outputs_cache
        self.ws_folder = ws_folder
        self.project_folder = project_folder
        self.ai_provider = ai_provider
        self.logger = logger

    @abstractmethod
    def execute(self) -> bool:
        """
        Execute this step.

        Returns:
            bool: True if step completed successfully, False otherwise
        """
        pass

    # Copied from workflow_processor.py:3588-3608
    def load_step_output(self, step_id: str) -> Dict:
        """Load a step's output from its saved JSON file."""
        # Check cache first
        if step_id in self.step_outputs_cache:
            self.logger.debug(f"Using cached output for {step_id}")
            return self.step_outputs_cache[step_id]

        # Load from file
        output_file = os.path.join(self.ws_folder, f"step_{step_id}_output.json")
        try:
            with open(output_file, 'r', encoding='utf-8') as f:
                output = json.load(f)
                self.step_outputs_cache[step_id] = output
                self.logger.debug(f"Loaded output from {output_file}")
                return output
        except FileNotFoundError:
            self.logger.error(f"Step output file not found: {output_file}")
            raise ValueError(f"Cannot find output for step '{step_id}'. Make sure the step has been executed.")
        except json.JSONDecodeError as e:
            self.logger.error(f"Invalid JSON in {output_file}: {e}")
            raise

    # Copied from workflow_processor.py:3610-3708 (simplified)
    def resolve_reference(self, ref_spec: dict, current_step_id: str = None) -> any:
        """Resolve a $ref reference to a previous step's output or current step's execution output."""
        if not isinstance(ref_spec, dict) or '$ref' not in ref_spec:
            return ref_spec

        ref = ref_spec['$ref']

        # Handle both formats:
        # 1. Structured: {"step": "step1", "path": "final_output.user_inputs.duration"}
        # 2. Shorthand string: "step1.final_output.user_inputs.duration"
        if isinstance(ref, str):
            # Parse shorthand format
            parts = ref.split('.', 1)
            if len(parts) < 2:
                self.logger.error(f"Invalid $ref shorthand format: {ref}")
                raise ValueError(f"$ref shorthand must be in format 'stepX.path': {ref}")
            step_id = parts[0]
            path = parts[1]
            execution_index = None
        elif isinstance(ref, dict):
            # Structured format
            step_id = ref.get('step')
            path = ref.get('path')
            execution_index = ref.get('execution_index')
        else:
            self.logger.error(f"Invalid $ref type: {type(ref)}")
            raise ValueError(f"$ref must be a string or dict: {ref}")

        # Check for intra-step reference
        if current_step_id and step_id == current_step_id:
            # Reference to current step's execution output
            if execution_index is not None and 'execution' in self.user_inputs:
                if execution_index < len(self.user_inputs['execution']):
                    data = self.user_inputs['execution'][execution_index]
                    return self._get_nested_value(data, path)
            self.logger.warning(
                f"Intra-step reference to {step_id} execution[{execution_index}] "
                f"not found. This may resolve later."
            )
            return None

        # Load step output
        step_output = self.load_step_output(step_id)

        # Navigate the path
        return self._get_nested_value(step_output, path)

    # Copied from workflow_processor.py:3773-3795
    def _get_nested_value(self, data: dict, path: str) -> any:
        """Get a nested value from a dictionary using dot notation and array brackets."""
        import re

        keys = path.split('.')
        value = data

        for key in keys:
            # Check if key contains array bracket notation (e.g., "animation_plan[0]")
            array_match = re.match(r'^(.+?)\[(\d+)\]$', key)

            if array_match:
                # Extract the key name and index
                key_name = array_match.group(1)
                index = int(array_match.group(2))

                # First navigate to the key
                if isinstance(value, dict):
                    if key_name in value:
                        value = value[key_name]
                    else:
                        raise ValueError(f"Path '{path}' not found at key '{key_name}'")
                else:
                    raise ValueError(f"Cannot navigate path '{path}' through non-dict at '{key_name}'")

                # Then access the array index
                if isinstance(value, list):
                    try:
                        value = value[index]
                    except IndexError:
                        raise ValueError(f"Array index {index} out of range in path '{path}'")
                else:
                    raise ValueError(f"Expected array at '{key_name}' but got {type(value).__name__}")

            elif isinstance(value, dict):
                if key in value:
                    value = value[key]
                else:
                    raise ValueError(f"Path '{path}' not found at key '{key}'")
            elif isinstance(value, list):
                try:
                    index = int(key)
                    value = value[index]
                except (ValueError, IndexError):
                    raise ValueError(f"Invalid list index '{key}' in path '{path}'")
            else:
                raise ValueError(f"Cannot navigate path '{path}' through non-dict/list at '{key}'")

        return value

    # Copied from workflow_processor.py:3633-3732
    def construct_step_output(self, skip_validation: bool = False) -> Dict:
        """
        Construct step output according to output_contract.

        Args:
            skip_validation: If True, skip contract validation (for incremental saves)

        Returns:
            Dict with final_output structure
        """
        if 'output_contract' not in self.step_config:
            raise ValueError(f"Step {self.step_id} has no output_contract")

        contract = self.step_config['output_contract']
        # output_mapping is at step_config level, not inside output_contract
        output_mapping = self.step_config.get('output_mapping', {})

        # Build output according to mapping
        output_data = {}
        self.logger.debug(f"\n=== DEBUG: Processing output_mapping ({len(output_mapping)} mappings) ===")
        for output_path, source_path in output_mapping.items():
            self.logger.debug(f"  Mapping: '{source_path}' -> '{output_path}'")

            # Resolve source value
            if isinstance(source_path, dict) and '$ref' in source_path:
                # It's a reference
                self.logger.debug(f"    Type: Reference")
                value = self.resolve_reference(source_path, current_step_id=self.step_id)
            elif isinstance(source_path, str) and source_path.startswith('execution['):
                # Direct execution reference
                self.logger.debug(f"    Type: Execution reference")
                value = self._get_nested_value(self.user_inputs, source_path)
            else:
                # Check if value exists in user_inputs
                if isinstance(source_path, str):
                    source_key = source_path.strip('{}')

                    # Check if it's a nested path (contains '.')
                    if '.' in source_key:
                        self.logger.debug(f"    Type: Nested lookup for path: '{source_key}'")
                        try:
                            value = self._get_nested_value(self.user_inputs, source_key)
                            self.logger.debug(f"    Found nested value: {value is not None}")
                        except (ValueError, KeyError, TypeError):
                            self.logger.debug(f"    Nested path not found")
                            value = None
                    else:
                        self.logger.debug(f"    Type: Direct lookup for key: '{source_key}'")
                        value = self.user_inputs.get(source_key)
                        self.logger.debug(f"    Found in user_inputs: {value is not None}")
                else:
                    self.logger.debug(f"    Type: Unknown (source_path is not string)")
                    value = None

            if value is not None:
                # Set value in output using output path
                self._set_nested_value(output_data, output_path, value)
                value_repr = repr(value)[:100] if not isinstance(value, dict) else f"<dict with {len(value)} keys>"
                self.logger.debug(f"    ✓ Mapped successfully: {value_repr}")
            else:
                # Only warn if not skipping validation
                self.logger.warning(f"    ✗ Value is None, skipping")
                if not skip_validation:
                    self.logger.warning(f"Could not find value for source path: {source_path}")

        # Validate against the contract (skip for incremental saves)
        if not skip_validation:
            # DEBUG: Log the constructed output before validation
            self.logger.debug("\n=== DEBUG: Constructed output_data before validation ===")
            self.logger.debug(f"output_data keys: {list(output_data.keys())}")
            for key in output_data.keys():
                value = output_data[key]
                if isinstance(value, dict):
                    self.logger.debug(f"  {key}: <dict with keys: {list(value.keys())}>")
                else:
                    value_repr = repr(value)[:100]
                    self.logger.debug(f"  {key}: {value_repr}")

            final_output_contract = contract['final_output']
            self._validate_output_against_contract(output_data, final_output_contract)

        # Build result with final_output
        result = {"final_output": output_data}

        # Preserve refinement_history if it exists for steps 2, 3, 4, 6
        if self.step_id in ['step2', 'step3', 'step4', 'step6']:
            # Check if refinement_history is in user_inputs (just created) or in existing output (from file)
            if 'refinement_history' in self.user_inputs:
                result['refinement_history'] = self.user_inputs['refinement_history']
                self.logger.debug(f"Added refinement_history with {len(self.user_inputs['refinement_history'])} iterations")
            else:
                # Try to preserve from existing output file
                try:
                    existing_output = self.load_step_output(self.step_id)
                    if 'refinement_history' in existing_output:
                        result['refinement_history'] = existing_output['refinement_history']
                        self.logger.debug(f"Preserved refinement_history with {len(existing_output['refinement_history'])} iterations")
                except:
                    # File doesn't exist yet or can't be loaded, that's okay
                    pass

        return result

    # Copied from workflow_processor.py:3734-3747
    def _validate_output_against_contract(self, output: dict, contract: dict) -> None:
        """Validates the output against the contract schema."""
        required = contract.get('required', [])
        self.logger.debug(f"\n=== DEBUG: Validating required fields: {required} ===")
        self.logger.debug(f"Output keys available: {list(output.keys())}")
        for field in required:
            if field not in output:
                self.logger.error(f"❌ Missing required field: {field}")
                self.logger.error(f"   Available keys in output: {list(output.keys())}")
                raise ValueError(f"Missing required field: {field}")
            else:
                self.logger.info(f"✓ Found required field: {field}")

            # Validate nested objects
            if isinstance(contract['properties'][field], dict):
                if contract['properties'][field].get('required'):
                    self._validate_output_against_contract(
                        output[field],
                        contract['properties'][field]
                    )

    # Copied from workflow_processor.py:3749-3776
    def _set_nested_value(self, data: dict, path: str, value: any) -> None:
        """Set a nested value in a dictionary using dot notation."""
        keys = path.split('.')
        current = data

        for i, key in enumerate(keys[:-1]):
            if key not in current:
                current[key] = {}
            current = current[key]

        # Set the final value
        current[keys[-1]] = value

    def save_step_output(self, step_output: Dict, clear_cache: bool = True) -> None:
        """
        Save step output to file and optionally clear cache.

        Args:
            step_output: The output data to save
            clear_cache: If True, clear this step from cache after saving
        """
        output_file = os.path.join(self.ws_folder, f"step_{self.step_id}_output.json")
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(step_output, f, indent=2, ensure_ascii=False)

        # Verify what was written
        file_size = os.path.getsize(output_file)
        self.logger.info(f"\n✅ Step output saved to {output_file} ({file_size} bytes)")

        if 'final_output' in step_output:
            self.logger.info(f"   Saved data contains: {list(step_output['final_output'].keys())}")

        # Clear cache so next load gets fresh data
        if clear_cache and self.step_id in self.step_outputs_cache:
            del self.step_outputs_cache[self.step_id]
