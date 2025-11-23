"""
Workflow state management

Mixin for WorkflowProcessor class.
Contains methods: _load_or_get_workflow_state, _save_workflow_state, _get_current_aesthetics, _get_rejected_ideas
NO LOGIC CHANGES - exact copy of original code
"""

from typing import Dict, List, Optional, Any

class WorkflowStateMixin:
    """Mixin class containing workflow state management."""

    def _load_or_get_workflow_state(self) -> dict:
        """Load existing workflow state or get it from user."""
        state_file = os.path.join(self.ws_folder, "workflow_state.json")

        # Try to load existing state
        if os.path.exists(state_file):
            try:
                with open(state_file, 'r', encoding='utf-8') as f:
                    state = json.load(f)
                    # Extract duration value for display (handle both object and number formats)
                    duration = state.get('duration')
                    duration_display = duration.get('value') if isinstance(duration, dict) else duration

                    self.logger.info(f"\n{'='*80}")
                    self.logger.info(f"📂 Loaded workflow state from {state_file}")
                    self.logger.info(f"   Duration: {duration_display} seconds")
                    if 'previous_aesthetics' in state and state['previous_aesthetics']:
                        self.logger.info(f"   Excluded aesthetics: {', '.join(state['previous_aesthetics'])}")
                    self.logger.info(f"   (Delete this file to reset workflow state)")
                    self.logger.info(f"{'='*80}\n")
                    return state
            except Exception as e:
                self.logger.warning(f"Could not load workflow state: {e}")

        # No existing state - get from user
        state = {}

        # Extract duration values for display
        duration_options = self.workflow['durations']
        if isinstance(duration_options[0], dict):
            # New format: array of objects with value and sentences_per_paragraph
            duration_values = [d['value'] for d in duration_options]
        else:
            # Legacy format: array of numbers
            duration_values = duration_options

        self.logger.info(f"\nAvailable durations: {duration_values}")
        while True:
            try:
                duration_value = int(input("Select duration (in seconds): "))
                if duration_value in duration_values:
                    # Find and store the full duration object
                    if isinstance(duration_options[0], dict):
                        duration_obj = next(d for d in duration_options if d['value'] == duration_value)
                        state['duration'] = duration_obj
                    else:
                        state['duration'] = duration_value
                    break
                self.logger.warning(f"Invalid duration. Please choose from: {duration_values}")
            except ValueError:
                self.logger.error("Please enter a valid number")

        # Initialize previous_aesthetics and previous_rejected_ideas if not present
        if 'previous_aesthetics' not in state:
            state['previous_aesthetics'] = []
        if 'previous_rejected_ideas' not in state:
            state['previous_rejected_ideas'] = []

        # Save state
        try:
            with open(state_file, 'w', encoding='utf-8') as f:
                json.dump(state, f, indent=2, ensure_ascii=False)
            self.logger.debug(f"Saved workflow state to {state_file}")
        except Exception as e:
            self.logger.warning(f"Could not save workflow state: {e}")

        return state


    def _save_workflow_state(self, state: dict) -> None:
        """Save workflow state to file."""
        state_file = os.path.join(self.ws_folder, "workflow_state.json")
        try:
            with open(state_file, 'w', encoding='utf-8') as f:
                json.dump(state, f, indent=2, ensure_ascii=False)
            self.logger.debug(f"Saved workflow state to {state_file}")
        except Exception as e:
            self.logger.warning(f"Could not save workflow state: {e}")


    def _get_current_aesthetics(self) -> list:
        """Extract aesthetics from step1 output for exclusion in retry."""
        try:
            step1_output = self._load_step_output('step1')
            selected_idea = step1_output.get('final_output', {}).get('selected_idea', {})

            # Extract aesthetic_title from selected_idea
            if 'aesthetic_title' in selected_idea:
                aesthetic_title = selected_idea['aesthetic_title']
                if aesthetic_title:
                    return [aesthetic_title]

            # Fallback: try selected_concept structure
            selected_concept = step1_output.get('final_output', {}).get('selected_concept', {})
            if 'aesthetic_title' in selected_concept:
                aesthetic_title = selected_concept['aesthetic_title']
                if aesthetic_title:
                    return [aesthetic_title]

            return []
        except Exception as e:
            self.logger.warning(f"Could not extract aesthetics from step1: {e}")
            return []


    def _get_rejected_ideas(self) -> list:
        """Extract all rejected ideas (not selected) from step1 output."""
        try:
            step1_output = self._load_step_output('step1')
            all_ideas = step1_output.get('final_output', {}).get('ideas', [])
            selected_idea = step1_output.get('final_output', {}).get('selected_idea', {})

            if not all_ideas or not selected_idea:
                return []

            # Get the selected idea's label
            selected_label = selected_idea.get('label', '')

            # Extract rejected ideas (all ideas except the selected one)
            rejected = []
            for idea in all_ideas:
                idea_label = idea.get('label', '')
                if idea_label and idea_label != selected_label:
                    # Store label and description for better exclusion
                    rejected.append({
                        'label': idea_label,
                        'description': idea.get('description', '')[:100]  # First 100 chars
                    })

            return rejected
        except Exception as e:
            self.logger.warning(f"Could not extract rejected ideas from step1: {e}")
            return []


