"""
Step 6 music prompt refinement

Mixin for WorkflowProcessor class.
Contains methods: _get_multiline_input, _refine_step6_method, _reselect_step6_music, _refine_step6_prompts
NO LOGIC CHANGES - exact copy of original code
"""

from typing import Dict, List, Optional, Any

class Step6RefinementMixin:
    """Mixin class containing step 6 music prompt refinement."""

    def _get_multiline_input(self, prompt: str) -> str:
        """Get multiline input from user. User presses Enter on an empty line to submit.

        Args:
            prompt: The prompt to display to the user

        Returns:
            The complete multiline input as a single string
        """
        print(prompt)
        print("(Press Enter on an empty line to submit)")
        print()

        lines = []
        while True:
            line = input("> ")
            if line == "":
                # Empty line submitted
                if len(lines) == 0:
                    # First line is empty - return empty string (cancel)
                    return ""
                else:
                    # Have content, submit it
                    break
            else:
                # Non-empty line, add it
                lines.append(line)

        return "\n".join(lines)


    def _refine_step6_method(self, step_output: Dict, step: Dict) -> str:
        """Ask user which refinement method they want for step6.

        Returns:
            'reselect' for choosing a different music option
            'refine' for refining prompts with feedback
            None for cancel/continue
        """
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
                self.logger.error("Invalid choice. Please enter 1, 2, or press Enter")


    def _reselect_step6_music(self, step_output: Dict, step: Dict) -> bool:
        """Allow user to select a different music direction and regenerate prompts.

        Args:
            step_output: Current step6 output data
            step: The step definition

        Returns:
            True if re-selection was performed, False if cancelled
        """
        final_output = step_output.get('final_output', {})
        dynamic_options = final_output.get('dynamic_options', [])

        if not dynamic_options:
            self.logger.error("No dynamic music options found")
            return False

        # Display options
        base_options = [
            {"name": "Lo-Fi Warm Horizon", "description": "Soft vinyl hum, slow swing rhythm, cozy nostalgia."},
            {"name": "Soft Piano Glow", "description": "Felt piano resonance with slow decay and warm emotional clarity."},
            {"name": "Acoustic Gentle Brightness", "description": "Finger-picked guitar, open-air mix, hopeful calm."},
            {"name": "Ambient Reflection", "description": "Airy pads, slow harmonic movement, delicate chimes."},
            {"name": "Minimal Strings of Hope", "description": "Light cello and violin blend, gradual emotional rise."}
        ]

        self.logger.info(f"\n{'='*80}")
        self.logger.info("🎵 MUSIC DIRECTION OPTIONS")
        self.logger.info(f"{'='*80}\n")

        self.logger.info("BASE OPTIONS (1-5):\n")
        for idx, option in enumerate(base_options, 1):
            self.logger.info(f"{idx}. {option['name']}")
            self.logger.info(f"   {option['description']}\n")

        self.logger.info(f"{'─'*80}\n")
        self.logger.info("DYNAMIC PROJECT OPTIONS (6-10):\n")
        for idx, option in enumerate(dynamic_options, 6):
            self.logger.info(f"{idx}. {option['name']}")
            self.logger.info(f"   {option['description']}\n")

        # Show current selection
        current_selection = final_output.get('selected_option_number', 'N/A')
        self.logger.info(f"{'='*80}")
        self.logger.info(f"Current selection: #{current_selection}")

        # Ask user to select
        selected_idx = None
        while selected_idx is None:
            try:
                selection = input("\nSelect a music direction (1-10), or 'c' to cancel: ").strip().lower()
                if selection == 'c':
                    return False

                idx = int(selection)
                if 1 <= idx <= 10:
                    selected_idx = idx
                    # Get selected option details
                    if idx <= 5:
                        selected_option = base_options[idx - 1]
                    else:
                        selected_option = dynamic_options[idx - 6]

                    self.logger.info(f"\n✓ Selected: {idx}. {selected_option['name']}")

                    # Calculate audio duration based on video duration
                    video_duration = self.user_inputs.get('duration', 30)
                    duration_map = {15: 20, 30: 40, 60: 60}
                    audio_duration = duration_map.get(video_duration, 40)

                    # Store selection in user_inputs
                    self.user_inputs['selected_option_number'] = idx
                    self.user_inputs['selected_option_name'] = selected_option['name']
                    self.user_inputs['selected_option_description'] = selected_option['description']
                    self.user_inputs['audio_duration'] = audio_duration

                else:
                    self.logger.warning("Please enter a number between 1 and 10")
            except ValueError:
                self.logger.warning("Please enter a valid number or 'c' to cancel")

        # Find execution[1] to regenerate prompts
        execution_1 = None
        if 'execution' in step and len(step['execution']) > 1:
            execution_1 = step['execution'][1]

        if not execution_1:
            self.logger.error("Could not find execution[1] to regenerate prompts")
            return False

        # Regenerate prompts with new selection
        self.logger.info(f"\n{'='*80}")
        self.logger.info("🔄 GENERATING NEW MUSIC PROMPTS...")
        self.logger.info(f"{'='*80}\n")

        try:
            # Run execution[1] to generate new prompts
            self._process_prompt_execution_step(execution_1, step, os.path.join(self.ws_folder, "step_step6_output.json"))
            return True
        except Exception as e:
            self.logger.error(f"Error regenerating prompts: {e}")
            return False


    def _refine_step6_prompts(self, step_output: Dict) -> bool:
        """Refine ElevenLabs music prompts with user feedback.

        Args:
            step_output: Current step6 output data

        Returns:
            True if refinement was performed, False if cancelled
        """
        final_output = step_output.get('final_output', {})
        current_technical = final_output.get('elevenlabs_prompt_technical', '')
        current_theatrical = final_output.get('elevenlabs_prompt_theatrical', '')
        current_title = final_output.get('track_title', '')

        if not current_technical or not current_theatrical:
            self.logger.error("No music prompts found to refine")
            return False

        # Display current prompts
        self.logger.info(f"\n{'='*80}")
        self.logger.info("CURRENT MUSIC PROMPTS")
        self.logger.info(f"{'='*80}\n")

        self.logger.info(f"Track Title: {current_title}\n")

        self.logger.info("Technical Prompt:")
        self.logger.info(f"{current_technical[:300]}...\n")

        self.logger.info("Theatrical Prompt:")
        self.logger.info(f"{current_theatrical[:300]}...\n")

        # Get feedback
        self.logger.info(f"{'─'*80}")
        feedback = self._get_multiline_input("\nWhat changes do you want for these music prompts? (Press Enter on empty line to cancel)").strip()

        if not feedback:
            self.logger.info("\nNo feedback provided, cancelling refinement")
            return False

        # Load refinement history
        refinement_history = step_output.get('refinement_history', [])

        # Generate refined prompts
        self.logger.info(f"\n{'='*80}")
        self.logger.info("🔄 GENERATING REFINED MUSIC PROMPTS...")
        self.logger.info(f"{'='*80}\n")

        refined_prompts = self._call_step6_refinement(
            current_technical=current_technical,
            current_theatrical=current_theatrical,
            current_title=current_title,
            feedback=feedback,
            refinement_history=refinement_history
        )

        if not refined_prompts:
            self.logger.error("Failed to generate refined prompts")
            return False

        # Update prompts
        updated_technical = refined_prompts.get('elevenlabs_prompt_technical', current_technical)
        updated_theatrical = refined_prompts.get('elevenlabs_prompt_theatrical', current_theatrical)
        updated_title = refined_prompts.get('track_title', current_title)

        # Store refinement in history
        history_entry = {
            'iteration': len(refinement_history) + 1,
            'timestamp': datetime.now().isoformat(),
            'feedback': feedback,
            'previous_prompts': {
                'track_title': current_title,
                'elevenlabs_prompt_technical': current_technical,
                'elevenlabs_prompt_theatrical': current_theatrical
            },
            'refined_prompts': refined_prompts
        }
        refinement_history.append(history_entry)

        # Update step output
        final_output['track_title'] = updated_title
        final_output['elevenlabs_prompt_technical'] = updated_technical
        final_output['elevenlabs_prompt_theatrical'] = updated_theatrical
        step_output['final_output'] = final_output
        step_output['refinement_history'] = refinement_history

        # Save
        output_file = os.path.join(self.ws_folder, "step_step6_output.json")
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(step_output, f, indent=2, ensure_ascii=False)

        # Clear cache
        if 'step6' in self.step_outputs_cache:
            del self.step_outputs_cache['step6']

        return True


