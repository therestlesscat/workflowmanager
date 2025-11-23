"""
Step output loading and construction

Mixin for WorkflowProcessor class.
Contains methods: _load_step_output, _resolve_reference, _set_nested_value, _construct_step_output
NO LOGIC CHANGES - exact copy of original code
"""

from typing import Dict, List, Optional, Any

class OutputManagerMixin:
    """Mixin class containing step output loading and construction."""

    def _load_step_output(self, step_id: str) -> dict:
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


    def _resolve_reference(self, ref_spec: dict, current_step_id: str = None) -> any:
        """Resolve a $ref reference to a previous step's output or current step's execution output."""
        if not isinstance(ref_spec, dict) or '$ref' not in ref_spec:
            return ref_spec

        ref = ref_spec['$ref']

        # Handle both formats:
        # 1. Structured: {"step": "step1", "path": "final_output.user_inputs.duration"}
        # 2. Shorthand string: "step1.final_output.user_inputs.duration"
        if isinstance(ref, str):
            # Parse shorthand format: "step1.final_output.user_inputs.duration"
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

        if not step_id or not path:
            self.logger.error(f"Invalid $ref format: {ref}")
            raise ValueError(f"$ref must have 'step' and 'path' fields: {ref}")

        # Check if this is a reference to a previous execution within the current step
        if execution_index is not None and step_id == current_step_id:
            # This is an intra-step reference - look in user_inputs for the execution output
            # The output from execution_index should be in user_inputs['api_response']
            # assuming it was just executed
            if 'api_response' in self.user_inputs:
                value = self._get_nested_value(self.user_inputs['api_response'], path)
                if value is not None:
                    return value
                else:
                    self.logger.warning(f"Could not resolve intra-step reference: execution_index={execution_index}, path={path}")
                    self.logger.debug(f"Available api_response keys: {self.user_inputs.get('api_response', {}).keys() if isinstance(self.user_inputs.get('api_response'), dict) else 'N/A'}")
                    return None
            else:
                self.logger.warning(f"No api_response found for intra-step reference: execution_index={execution_index}, path={path}")
                return None
        else:
            # Load the referenced step's output from file
            step_output = self._load_step_output(step_id)

            # Extract the value using the path
            value = self._get_nested_value(step_output, path)

            if value is None:
                self.logger.warning(f"Could not resolve reference: step={step_id}, path={path}")

            return value


    def _set_nested_value(self, data: dict, path: str, value: any) -> None:
        """Set a value in nested dictionary using dot notation path."""
        keys = path.split('.')
        current = data

        # Navigate to the parent of the target key
        for key in keys[:-1]:
            if key not in current:
                current[key] = {}
            current = current[key]

        # Set the final value
        current[keys[-1]] = value


    def _construct_step_output(self, step, skip_validation: bool = False) -> dict:
        """Constructs the step output according to the output contract using explicit mapping."""
        if 'output_contract' not in step:
            return {}

        if 'output_mapping' not in step:
            self.logger.warning("No output_mapping found in step. Using empty output.")
            return {}

        output_data = {}
        mapping = step['output_mapping']

        # Process each mapping entry
        for output_path, source_path in mapping.items():
            # Get value from user_inputs using source path
            value = self._get_nested_value(self.user_inputs, source_path)

            if value is not None:
                # Set value in output using output path
                self._set_nested_value(output_data, output_path, value)
                self.logger.debug(f"Mapped '{source_path}' -> '{output_path}': {type(value).__name__}")
            else:
                # Only warn if not skipping validation (incremental saves may have missing data)
                if not skip_validation:
                    self.logger.warning(f"Could not find value for source path: {source_path}")

        # Validate against the contract (skip for incremental saves with partial data)
        if not skip_validation:
            contract = step['output_contract']['final_output']
            self._validate_output_against_contract(output_data, contract)

        # Build result with final_output
        result = {
            "final_output": output_data
        }

        # Preserve refinement_history if it exists in the existing file (step2, step3, step6)
        step_id = step.get('step_id')
        if step_id in ['step2', 'step3', 'step6']:
            try:
                existing_output = self._load_step_output(step_id)
                if 'refinement_history' in existing_output:
                    result['refinement_history'] = existing_output['refinement_history']
                    self.logger.debug(f"Preserved refinement_history with {len(existing_output['refinement_history'])} iterations")
            except:
                # File doesn't exist yet or can't be loaded, that's okay
                pass

        return result
        

