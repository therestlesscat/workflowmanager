"""
Step 6: Music Generation (REFACTORED)

Generates music direction options and ElevenLabs music prompts with dual refinement methods:
1. Re-select different music option
2. Refine prompts with feedback

REFACTORED to use core modules:
- PromptEngine for prompt construction
- APIExecutor for API calls and schema building
- SelectionHelper for user selections
- DisplayFormatter for output formatting
- RefinementMixin for refinement workflow

Original: workflow_processor.py:1476-1819, 2813-2982
"""

from typing import Dict, Optional
import os
import json
from .base_step import BaseStep
from core.prompt_engine import PromptEngine
from core.api_executor import APIExecutor
from core.selection_helper import SelectionHelper
from core.display_formatter import DisplayFormatter
from core.refinement_mixin import RefinementMixin


class Step6(BaseStep):
    """Step 6: Music Generation with dual refinement support."""

    def __init__(self, *args, ask_for_refinement: bool = False, **kwargs):
        """
        Initialize Step6.

        Args:
            ask_for_refinement: If True, offer refinement options
            *args, **kwargs: Passed to BaseStep
        """
        super().__init__(*args, **kwargs)
        self.ask_for_refinement = ask_for_refinement

        # Initialize core modules
        self.prompt_engine = PromptEngine(
            resolve_reference_fn=self.resolve_reference,
            user_inputs=self.user_inputs
        )
        self.api_executor = APIExecutor(
            ai_provider=self.ai_provider,
            cancel_event=getattr(self, 'cancel_event', None)
        )
        self.selection = SelectionHelper(logger=self.logger)
        self.display = DisplayFormatter(logger=self.logger)
        self.refinement = RefinementMixin(
            selection_helper=self.selection,
            display_formatter=self.display,
            prompt_engine=self.prompt_engine,
            api_executor=self.api_executor,
            logger=self.logger
        )

    def execute(self) -> bool:
        """
        Execute Step 6: Generate music prompts.

        Returns:
            bool: True if step completed successfully
        """
        self.display.print_header("STEP 6: MUSIC GENERATION")

        # Execute each step
        for exec_idx, execution in enumerate(self.step_config['execution']):
            if exec_idx == 0:
                # Music direction options
                self._generate_music_options(execution)
            elif exec_idx == 1:
                # ElevenLabs music prompts
                self._generate_music_prompts(execution, exec_idx)

        return True

    # Refactored using PromptEngine and APIExecutor
    # Copied from workflow_processor.py:1476-1550
    def _generate_music_options(self, execution: Dict) -> None:
        """Generate and select music direction options."""
        goal = execution.get('goal', '')
        self.logger.info(f"\n{goal}")

        # Build prompt using PromptEngine
        prompt = self.prompt_engine.build_prompt(execution, current_step_id=self.step_id)

        # Build response format using APIExecutor
        response_format = self._get_music_options_schema()

        # Execute API call
        system_message = "You are an AI that helps generate creative content based on user selections. Always respond with valid JSON format."

        content = self.api_executor.execute(
            prompt=prompt,
            system_message=system_message,
            response_format=response_format
        )

        # Store
        self.user_inputs['api_response'] = content

        if 'execution' not in self.user_inputs:
            self.user_inputs['execution'] = []
        self.user_inputs['execution'].append(content)

        # Display and select
        if 'dynamic_options' in content:
            self._select_music_option(content['dynamic_options'])

    # Refactored using PromptEngine and APIExecutor
    # Copied from workflow_processor.py:1552-1650
    def _generate_music_prompts(self, execution: Dict, exec_idx: int) -> None:
        """Generate ElevenLabs music prompts."""
        goal = execution.get('goal', '')
        self.logger.info(f"\n{goal}")

        # Build prompt using PromptEngine
        prompt = self.prompt_engine.build_prompt(execution, current_step_id=self.step_id)

        # Build response format using APIExecutor
        response_format = self._get_music_prompts_schema()

        # Execute API call
        system_message = "You are an AI that helps generate creative content based on user selections. Always respond with valid JSON format."

        content = self.api_executor.execute(
            prompt=prompt,
            system_message=system_message,
            response_format=response_format
        )

        # Store
        self.user_inputs['api_response'] = content

        while len(self.user_inputs['execution']) <= exec_idx:
            self.user_inputs['execution'].append(None)
        self.user_inputs['execution'][exec_idx] = content

        # Display prompts using DisplayFormatter
        if 'track_title' in content:
            self.display.print_music_prompts(
                track_title=content['track_title'],
                technical=content['elevenlabs_prompt_technical'],
                theatrical=content['elevenlabs_prompt_theatrical']
            )

            # Save output
            step_output = self.construct_step_output()
            self.save_step_output(step_output, clear_cache=True)

            # Always offer refinement options after generating music prompts
            while True:
                method = self._get_refinement_method()
                if method == 'reselect':
                    if self._reselect_music():
                        # Reload and display new prompts
                        step_output = self.load_step_output('step6')
                        final_output = step_output.get('final_output', {})
                        self.display.print_music_prompts(
                            track_title=final_output.get('track_title', ''),
                            technical=final_output.get('elevenlabs_prompt_technical', ''),
                            theatrical=final_output.get('elevenlabs_prompt_theatrical', '')
                        )
                elif method == 'refine':
                    step_output = self.load_step_output('step6')
                    if self._refine_prompts(step_output):
                        self.display.print_success("Music prompts updated successfully!")
                        step_output = self.load_step_output('step6')
                        final_output = step_output.get('final_output', {})
                        self.display.print_music_prompts(
                            track_title=final_output.get('track_title', ''),
                            technical=final_output.get('elevenlabs_prompt_technical', ''),
                            theatrical=final_output.get('elevenlabs_prompt_theatrical', '')
                        )
                else:
                    break

    # Simplified using APIExecutor.build_nested_schema
    def _get_music_options_schema(self) -> Dict:
        """Get schema for music options."""
        return self.api_executor.build_nested_schema(
            schema_name="music_options_response",
            root_properties={
                "dynamic_options": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "description": {"type": "string"}
                        },
                        "required": ["name", "description"],
                        "additionalProperties": False
                    }
                }
            },
            root_required=["dynamic_options"]
        )

    # Simplified using APIExecutor.build_simple_schema
    def _get_music_prompts_schema(self) -> Dict:
        """Get schema for music prompts."""
        return self.api_executor.build_simple_schema(
            schema_name="elevenlabs_prompts_response",
            properties={
                "track_title": {"type": "string"},
                "elevenlabs_prompt_technical": {"type": "string"},
                "elevenlabs_prompt_theatrical": {"type": "string"}
            },
            required=["track_title", "elevenlabs_prompt_technical", "elevenlabs_prompt_theatrical"]
        )

    # Refactored using SelectionHelper and DisplayFormatter
    # Copied from workflow_processor.py:2305-2357
    def _select_music_option(self, dynamic_options: list) -> None:
        """Display music options and get selection."""
        # Base music options (hardcoded 1-5)
        base_options = [
            {"name": "Lo-Fi Warm Horizon", "description": "Soft vinyl hum, slow swing rhythm, cozy nostalgia."},
            {"name": "Soft Piano Glow", "description": "Felt piano resonance with slow decay and warm emotional clarity."},
            {"name": "Acoustic Gentle Brightness", "description": "Finger-picked guitar, open-air mix, hopeful calm."},
            {"name": "Ambient Reflection", "description": "Airy pads, slow harmonic movement, delicate chimes."},
            {"name": "Minimal Strings of Hope", "description": "Light cello and violin blend, gradual emotional rise."}
        ]

        # Display all options
        self.logger.info(f"\n{'='*80}")
        self.logger.info("🎵 MUSIC DIRECTION OPTIONS")
        self.logger.info(f"{'='*80}\n")

        self.logger.info("BASE OPTIONS (1-5):\n")
        for idx, option in enumerate(base_options, 1):
            self.logger.info(f"{idx}. {option['name']}")
            self.logger.info(f"   {option['description']}\n")

        self.logger.info(f"{'─'*80}\n")
        self.logger.info("DYNAMIC PROJECT OPTIONS (6-10):\n")

        # Limit dynamic options to first 5
        display_dynamic = dynamic_options[:5]
        for idx, option in enumerate(display_dynamic, 6):
            self.logger.info(f"{idx}. {option['name']}")
            self.logger.info(f"   {option['description']}\n")

        # Ask user to select
        self.logger.info(f"{'='*80}")
        selected_idx = None
        while selected_idx is None:
            try:
                selection = input("\nPlease select a music direction (1-10): ").strip()
                idx = int(selection)
                if 1 <= idx <= 10:
                    selected_idx = idx
                    # Get selected option details
                    if idx <= 5:
                        selected_option = base_options[idx - 1]
                    else:
                        selected_option = display_dynamic[idx - 6]

                    self.logger.info(f"\n✓ Selected: {idx}. {selected_option['name']}")

                    # Calculate audio duration based on video duration
                    # Duration might be stored as dict with 'value' key
                    duration_data = self.user_inputs.get('duration', 30)
                    if isinstance(duration_data, dict):
                        video_duration = duration_data.get('value', 30)
                    else:
                        video_duration = duration_data

                    duration_map = {15: 20, 30: 40, 60: 60}
                    audio_duration = duration_map.get(video_duration, 40)

                    # Store selection in user_inputs
                    self.user_inputs['selected_option_number'] = idx
                    self.user_inputs['selected_option_name'] = selected_option['name']
                    self.user_inputs['selected_option_description'] = selected_option['description']
                    self.user_inputs['audio_duration'] = audio_duration
                    break
                else:
                    self.logger.error("Please enter a number between 1 and 10")
            except (ValueError, KeyError):
                self.logger.error("Invalid input. Please enter a number between 1 and 10")

    # Copied from workflow_processor.py:1476-1504
    def _get_refinement_method(self) -> Optional[str]:
        """Ask user which refinement method they want."""
        self.logger.info("\nWhat would you like to do?")
        self.logger.info("  1. Choose a different music direction option")
        self.logger.info("  2. Refine current prompts with feedback")

        while True:
            choice = input("\nYour choice (1 or 2), or Enter to continue: ").strip()
            if choice == '':
                return None
            elif choice == '1':
                return 'reselect'
            elif choice == '2':
                return 'refine'
            else:
                self.logger.error("Please enter 1, 2, or press Enter to continue")

    # Copied from workflow_processor.py:1506-1601
    def _reselect_music(self) -> bool:
        """Re-select a different music option and regenerate prompts."""
        # Get execution[0] to regenerate options (or use cached)
        execution_0 = self.step_config['execution'][0]
        options = self.user_inputs.get('execution', [None])[0]

        if not options or 'dynamic_options' not in options:
            self.logger.error("No music options available to reselect")
            return False

        # Re-select from existing options
        self._select_music_option(options['dynamic_options'])

        # Re-run execution[1] to generate new prompts
        execution_1 = self.step_config['execution'][1]
        self._generate_music_prompts(execution_1, 1)

        return True

    # Heavily refactored using RefinementMixin.refine_with_full_feedback
    # Original: workflow_processor.py:1603-1816
    def _refine_prompts(self, step_output: Dict) -> bool:
        """Refine music prompts with user feedback."""
        final_output = step_output.get('final_output', {})
        current_data = {
            'track_title': final_output.get('track_title', ''),
            'elevenlabs_prompt_technical': final_output.get('elevenlabs_prompt_technical', ''),
            'elevenlabs_prompt_theatrical': final_output.get('elevenlabs_prompt_theatrical', '')
        }

        if not current_data['elevenlabs_prompt_technical'] or not current_data['elevenlabs_prompt_theatrical']:
            self.display.print_error("No music prompts found to refine")
            return False

        # Get refinement history
        refinement_history = self.refinement.get_refinement_history(step_output)

        # Build response format
        response_format = self._get_music_prompts_schema()

        # Use RefinementMixin.refine_with_full_feedback
        result = self.refinement.refine_with_full_feedback(
            current_data=current_data,
            refinement_history=refinement_history,
            task_description="Music Generation Prompts",
            feedback_prompt="Provide feedback on how to improve these music prompts:",
            system_message="You are an AI that refines music generation prompts for ElevenLabs based on user feedback. You will see the full history of changes and must generate improved prompts that incorporate the requested modifications.",
            response_format=response_format
        )

        if not result:
            return False

        # Update step output with refined data
        final_output.update(result['data'])
        step_output['final_output'] = final_output

        # Add history entry
        self.refinement.add_history_entry(step_output, result['history_entry'])

        # Save updated output
        output_file = os.path.join(self.ws_folder, "step_step6_output.json")
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(step_output, f, indent=2, ensure_ascii=False)

        # Clear cache
        if 'step6' in self.step_outputs_cache:
            del self.step_outputs_cache['step6']

        return True
