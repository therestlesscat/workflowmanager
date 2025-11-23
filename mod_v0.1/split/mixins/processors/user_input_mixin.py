"""
User input processing

Mixin for WorkflowProcessor class.
Contains methods: _get_user_selection, _process_user_input_step
NO LOGIC CHANGES - exact copy of original code
"""

from typing import Dict, List, Optional, Any

class UserInputMixin:
    """Mixin class containing user input processing."""

    def _get_user_selection(self, options: List[Dict], prompt: str, is_multiple: bool = False) -> Any:
        """Get user selection from displayed options."""
        self._display_options_table(options, is_multiple)

        while True:
            try:
                if is_multiple:
                    selections = input(f"\nSelect numbers for {prompt} (separated by commas or spaces): ")
                    # Replace commas with spaces, then split by whitespace to handle both separators
                    selections = selections.replace(',', ' ')
                    indices = [int(x.strip()) - 1 for x in selections.split() if x.strip()]
                    selected = [options[i]['label'] for i in indices]
                else:
                    selection = int(input(f"\nSelect number for {prompt}: ")) - 1
                    selected = options[selection]['label']
                return selected
            except (ValueError, IndexError):
                self.logger.error("Invalid selection. Please try again.")


    def _process_user_input_step(self, step: Dict) -> None:
        """Process a user input step."""
        self.logger.info(f"\nStep: {step['goal']}")

        # Check if we have saved user selections from mode 2 restart
        state_file = os.path.join(self.ws_folder, "workflow_state.json")
        saved_selections = None
        if os.path.exists(state_file):
            try:
                with open(state_file, 'r', encoding='utf-8') as f:
                    state = json.load(f)
                    saved_selections = state.get('saved_user_selections')
                    if saved_selections:
                        self.logger.info(f"\n{'─'*80}")
                        self.logger.info("📋 Using saved selections from previous workflow")
                        self.logger.info(f"{'─'*80}")
            except Exception as e:
                self.logger.debug(f"Could not load saved selections: {e}")

        # If we have saved selections, use them instead of asking
        if saved_selections:
            for param_name in step['user_input_parameters'].keys():
                if param_name in saved_selections and saved_selections[param_name]:
                    value = saved_selections[param_name]
                    self.user_inputs[param_name] = value
                    self.user_inputs['user_inputs'] = self.user_inputs.get('user_inputs', {})
                    self.user_inputs['user_inputs'][param_name] = value
                    self.user_inputs[f"user_selected_{param_name}"] = value
                    self.logger.info(f"   ✓ {param_name}: {value if not isinstance(value, list) else f'{len(value)} items'}")

            # Clear saved selections from state after using them
            try:
                with open(state_file, 'r', encoding='utf-8') as f:
                    state = json.load(f)
                if 'saved_user_selections' in state:
                    del state['saved_user_selections']
                    with open(state_file, 'w', encoding='utf-8') as f:
                        json.dump(state, f, indent=2, ensure_ascii=False)
                    self.logger.debug("Cleared saved_user_selections from state")
            except Exception as e:
                self.logger.warning(f"Could not clear saved selections: {e}")

            return  # Skip normal user input prompts

        for param_name, param_details in step['user_input_parameters'].items():
            if isinstance(param_details, list):  # Array parameters (like clarifiers)
                selections = []
                for field in param_details:
                    selected = self._get_user_selection(
                        field['options'],
                        field['parameter']
                    )
                    selections.append(selected)
                self.user_inputs[param_name] = selections
            else:  # Single/multiple selection parameters
                is_multiple = param_details.get('is_multiple', False)
                selected = self._get_user_selection(
                    param_details['options'],
                    param_name,
                    is_multiple
                )
                self.user_inputs[param_name] = selected

            # Debug log the stored values
            self.logger.debug(f"Stored input '{param_name}': {self.user_inputs[param_name]}")
            
            # Store values directly in user_inputs with the contract structure
            self.user_inputs['user_inputs'] = self.user_inputs.get('user_inputs', {})
            self.user_inputs['user_inputs'][param_name] = selected if not isinstance(param_details, list) else selections
            self.logger.debug(f"Stored input '{param_name}': {self.user_inputs['user_inputs'][param_name]}")
            
            # Also store with user_selected_ prefix for prompt template usage
            storage_key = f"user_selected_{param_name}"
            self.user_inputs[storage_key] = selected if not isinstance(param_details, list) else selections


