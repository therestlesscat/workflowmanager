"""
Validation step processing

Mixin for WorkflowProcessor class.
Contains methods: _process_validation_step
NO LOGIC CHANGES - exact copy of original code
"""

from typing import Dict, List, Optional, Any

class ValidationMixin:
    """Mixin class containing validation step processing."""

    def _process_validation_step(self, execution: Dict, step: Optional[Dict] = None, output_file: Optional[str] = None, exec_index: int = 0) -> None:
        """Process a validation step to check Motion 2.0 prompt lengths and shorten if necessary."""
        self.logger.info(f"\nExecuting: {execution['goal']}")

        # Get validation config
        validation_config = execution.get('validation_config', {})
        target_prompts = validation_config.get('target_prompts', {})

        if not target_prompts:
            self.logger.warning("No target_prompts specified in validation_config")
            return

        # Get the Motion 2.0 prompts from execution[2] (previous execution)
        # The prompts are stored in the execution array, not directly in user_inputs
        motion_2_0_prompts = {}

        self.logger.debug(f"Validation at exec_index={exec_index}")
        self.logger.debug(f"Looking for motion_2_0 in execution[{exec_index - 1}]")

        # Try to get from user_inputs first (in case of rerun)
        if 'motion_2_0' in self.user_inputs:
            motion_2_0_prompts = self.user_inputs.get('motion_2_0', {})
            self.logger.debug("Found motion_2_0 in user_inputs")
        # Otherwise get from execution array (first time through)
        elif 'execution' in self.user_inputs:
            self.logger.debug(f"execution array length: {len(self.user_inputs['execution'])}")
            if len(self.user_inputs['execution']) > exec_index - 1:
                prev_execution_output = self.user_inputs['execution'][exec_index - 1]
                self.logger.debug(f"execution[{exec_index - 1}] keys: {prev_execution_output.keys() if prev_execution_output else 'None'}")
                if prev_execution_output and 'motion_2_0' in prev_execution_output:
                    motion_2_0_prompts = prev_execution_output['motion_2_0']
                    # Store in user_inputs for easier access
                    self.user_inputs['motion_2_0'] = motion_2_0_prompts
                    self.logger.debug("Found motion_2_0 in execution array")
            else:
                self.logger.debug(f"execution array too short: {len(self.user_inputs['execution'])} <= {exec_index - 1}")

        if not motion_2_0_prompts:
            self.logger.warning("No motion_2_0 prompts found in execution output")
            self.logger.warning(f"Debug: exec_index={exec_index}, 'execution' in user_inputs={('execution' in self.user_inputs)}")
            if 'execution' in self.user_inputs:
                self.logger.warning(f"Debug: execution array length={len(self.user_inputs['execution'])}")
            return

        # Check each prompt length
        prompts_to_shorten = {}
        self.logger.info(f"\n{'='*80}")
        self.logger.info("📏 VALIDATING MOTION 2.0 PROMPT LENGTHS")
        self.logger.info(f"{'='*80}\n")

        for prompt_key, max_length in target_prompts.items():
            # Extract the actual key from the path (e.g., "motion_2_0.detailed_technical" -> "detailed_technical")
            actual_key = prompt_key.split('.')[-1]

            current_prompt = motion_2_0_prompts.get(actual_key, '')
            current_length = len(current_prompt)

            self.logger.info(f"{actual_key}:")
            self.logger.info(f"  Current length: {current_length} characters")
            self.logger.info(f"  Max length: {max_length} characters")

            if current_length > max_length:
                chars_over = current_length - max_length
                self.logger.info(f"  ⚠️  EXCEEDS LIMIT by {chars_over} characters")
                prompts_to_shorten[actual_key] = {
                    'prompt': current_prompt,
                    'current_length': current_length,
                    'max_length': max_length,
                    'chars_over': chars_over
                }
            else:
                self.logger.info(f"  ✅ Within limit")

            self.logger.info("")

        # If no prompts need shortening, we still want to show prompts and ask for rerun
        if not prompts_to_shorten:
            self.logger.info("✅ All prompts are within their length limits!\n")
            # Don't return - continue to show prompts and ask for rerun
            shortened_prompts = motion_2_0_prompts.copy()  # Use originals as "shortened"
            # Store originals even though we didn't shorten (needed for validation history)
            if 'original_motion_2_0' not in self.user_inputs:
                self.user_inputs['original_motion_2_0'] = motion_2_0_prompts.copy()
        else:

            # Store originals before shortening
            if 'original_motion_2_0' not in self.user_inputs:
                self.user_inputs['original_motion_2_0'] = motion_2_0_prompts.copy()

            # Shorten each prompt that exceeds the limit
            self.logger.info(f"{'='*80}")
            self.logger.info("✂️  SHORTENING PROMPTS USING GPT-4O-MINI")
            self.logger.info(f"{'='*80}\n")

            shortened_prompts = {}
            prompt_structure = execution.get('prompt_structure', {})

            for prompt_key, prompt_data in prompts_to_shorten.items():
                self.logger.info(f"Shortening {prompt_key}...")

                # Build the prompt for AI
                static_prompt = prompt_structure.get('static_prompt', '')
                dynamic_prompt_template = prompt_structure.get('dynamic_prompt', '')

                # Replace placeholders in dynamic prompt
                dynamic_prompt = dynamic_prompt_template.format(
                prompt_type=prompt_key,
                current_length=prompt_data['current_length'],
                max_length=prompt_data['max_length'],
                chars_over=prompt_data['chars_over'],
                original_prompt=prompt_data['prompt']
                )

                full_prompt = f"{static_prompt}\n\n{dynamic_prompt}"

                # Call AI with provider configured from execution (supports ai_config override)
                temp_provider = self._create_provider_with_config(execution)
                messages = [{"role": "user", "content": full_prompt}]

                # Build response format schema manually for validation
                output_format = prompt_structure.get('output_format', {})

                # Build a simple schema from output_format
                properties = {}
                for key, value in output_format.items():
                    if isinstance(value, str):
                        properties[key] = {"type": value}
                    elif isinstance(value, dict):
                        properties[key] = value

                response_format = {
                "type": "json_schema",
                "json_schema": {
                    "name": f"validation_{prompt_key}",
                    "strict": True,
                    "schema": {
                        "type": "object",
                        "properties": properties,
                        "required": list(properties.keys()),
                        "additionalProperties": False
                    }
                }
                }

                # Call API
                content_str = temp_provider.call_api(messages, response_format=response_format, cancel_event=None)

                # Parse response
                import json
                response_data = json.loads(content_str)
                shortened_prompt = response_data.get('shortened_prompt', '')

                shortened_length = len(shortened_prompt)
                self.logger.info(f"  Original: {prompt_data['current_length']} chars")
                self.logger.info(f"  Shortened: {shortened_length} chars")
                self.logger.info(f"  Reduction: {prompt_data['current_length'] - shortened_length} chars")

                if shortened_length > prompt_data['max_length']:
                    self.logger.warning(f"  ⚠️  Still {shortened_length - prompt_data['max_length']} chars over limit!")
                else:
                    self.logger.info(f"  ✅ Now within limit (buffer: {prompt_data['max_length'] - shortened_length} chars)")

                self.logger.info(f"\n  Result:\n  {shortened_prompt[:200]}..." if len(shortened_prompt) > 200 else f"\n  Result:\n  {shortened_prompt}")

                shortened_prompts[prompt_key] = shortened_prompt
                self.logger.info("")

        # Store shortened prompts separately (don't replace originals)
        self.user_inputs['shortened_motion_2_0'] = shortened_prompts.copy()

        # Note: original_motion_2_0 is already stored, and motion_2_0 remains unchanged

        # Display comparison summary with full shortened prompts
        self.logger.info(f"{'='*80}")
        self.logger.info("📊 VALIDATION SUMMARY")
        self.logger.info(f"{'='*80}\n")

        for prompt_key in shortened_prompts.keys():
            original = self.user_inputs['original_motion_2_0'][prompt_key]
            shortened = shortened_prompts[prompt_key]
            self.logger.info(f"{prompt_key}:")
            self.logger.info(f"  Original: {len(original)} characters")
            self.logger.info(f"  Shortened: {len(shortened)} characters")
            self.logger.info(f"  Saved: {len(original) - len(shortened)} characters")
            self.logger.info(f"\n  📝 Shortened Prompt:\n")
            self.logger.info(f"  {shortened}\n")

        # Store validation in history (both original and shortened)
        validation_history_entry = {
            'timestamp': datetime.now().isoformat(),
            'original_prompts': self.user_inputs['original_motion_2_0'].copy(),
            'shortened_prompts': shortened_prompts.copy(),
            'length_savings': {k: len(self.user_inputs['original_motion_2_0'][k]) - len(shortened_prompts[k]) for k in shortened_prompts.keys()}
            }

        # Load or create validation history
        if step and output_file:
            try:
                with open(output_file, 'r', encoding='utf-8') as f:
                    step_output = json.load(f)
                validation_history = step_output.get('validation_history', [])
            except:
                validation_history = []
        else:
            validation_history = []

        validation_history.append(validation_history_entry)

        # Ask if user wants to rerun prompt generation
        self.logger.info(f"{'='*80}")
        rerun = input("\nDo you want to rerun the prompt generation? (y/n): ").strip().lower()

        if rerun in ['y', 'yes']:
        # User wants to regenerate - first ask which prompts to refine
            self.logger.info(f"\n{'='*80}")
            self.logger.info("SELECT PROMPTS TO REFINE")
            self.logger.info(f"{'='*80}\n")

            # Build list of available prompts
            available_prompts = list(shortened_prompts.keys())
            for i, prompt_key in enumerate(available_prompts, 1):
                original = self.user_inputs['original_motion_2_0'][prompt_key]
                shortened = shortened_prompts[prompt_key]
                self.logger.info(f"{i}. {prompt_key}")
                self.logger.info(f"   Original: {len(original)} chars")
                self.logger.info(f"   Shortened: {len(shortened)} chars")

            # Get selection
            selected_prompts = None
            while selected_prompts is None:
                self.logger.info(f"\n{'─'*80}")
                selection_input = input("Enter numbers to refine (e.g., '1,2' or '1 2' or 'all'), or 'c' to cancel: ").strip().lower()

                if selection_input == 'c':
                    self.logger.info("\nCancelled rerun, keeping current prompts")
                    # Save validation history before returning
                    if step and output_file:
                        try:
                            with open(output_file, 'r', encoding='utf-8') as f:
                                step_output = json.load(f)
                            step_output['validation_history'] = validation_history
                            with open(output_file, 'w', encoding='utf-8') as f:
                                json.dump(step_output, f, indent=2, ensure_ascii=False)
                        except Exception as e:
                            self.logger.warning(f"Could not save validation history: {e}")
                    return

                if selection_input == 'all':
                    selected_prompts = available_prompts.copy()
                else:
                    try:
                        # Accept both comma and space separated
                        if ',' in selection_input:
                            parts = selection_input.split(',')
                        else:
                            parts = selection_input.split()

                        indices = [int(x.strip()) for x in parts]

                        # Validate
                        valid = True
                        for idx in indices:
                            if idx < 1 or idx > len(available_prompts):
                                self.logger.error(f"Invalid index: {idx}. Must be between 1 and {len(available_prompts)}")
                                valid = False
                                break

                        if not valid:
                            continue

                        selected_prompts = [available_prompts[idx - 1] for idx in indices]
                    except ValueError:
                        self.logger.error("Invalid input format. Please enter numbers separated by commas or spaces (e.g., '1,2' or '1 2')")
                        selected_prompts = None

            # Display selected shortened prompts
            self.logger.info(f"\n{'='*80}")
            self.logger.info("SELECTED SHORTENED PROMPTS")
            self.logger.info(f"{'='*80}\n")

            for prompt_key in selected_prompts:
                shortened = shortened_prompts[prompt_key]
                self.logger.info(f"{prompt_key}:")
                self.logger.info(f"{'─'*80}")
                self.logger.info(shortened)
                self.logger.info("")

            # Get feedback for regeneration
            self.logger.info(f"{'─'*80}")
            feedback = self._get_multiline_input("\nProvide feedback for regenerating the selected prompts (Press Enter on empty line when done):\n").strip()

            if not feedback:
                self.logger.info("\nNo feedback provided, keeping current prompts")
                # Save validation history before returning
                if step and output_file:
                    try:
                        with open(output_file, 'r', encoding='utf-8') as f:
                            step_output = json.load(f)
                        step_output['validation_history'] = validation_history
                        with open(output_file, 'w', encoding='utf-8') as f:
                            json.dump(step_output, f, indent=2, ensure_ascii=False)
                    except Exception as e:
                        self.logger.warning(f"Could not save validation history: {e}")
                return

            # Store feedback and selected prompts for use in rerun
            self.user_inputs['validation_rerun_feedback'] = feedback
            self.user_inputs['validation_selected_prompts'] = selected_prompts

            # Update history entry with rerun feedback
            validation_history[-1]['rerun_requested'] = True
            validation_history[-1]['rerun_feedback'] = feedback
            validation_history[-1]['selected_prompts'] = selected_prompts

            # Save validation history before rerunning
            if step and output_file:
                try:
                    with open(output_file, 'r', encoding='utf-8') as f:
                        step_output = json.load(f)
                    step_output['validation_history'] = validation_history
                    with open(output_file, 'w', encoding='utf-8') as f:
                        json.dump(step_output, f, indent=2, ensure_ascii=False)
                    self.logger.debug("Saved validation history before rerun")
                except Exception as e:
                    self.logger.warning(f"Could not save validation history: {e}")

            # Signal to workflow to restart from step3 prompt generation
            self.logger.info("\n🔄 Regenerating prompts from step3 with your feedback...")

            # Clear current motion_2_0 to trigger regeneration (preserve original and shortened for history)
            if 'motion_2_0' in self.user_inputs:
                del self.user_inputs['motion_2_0']

            # Raise exception to restart from step3
            raise ValidationRerunRequested("User requested regeneration from step3 with feedback")
        else:
            # User is satisfied - save validation history
            if step and output_file:
                try:
                    with open(output_file, 'r', encoding='utf-8') as f:
                        step_output = json.load(f)
                    step_output['validation_history'] = validation_history
                    with open(output_file, 'w', encoding='utf-8') as f:
                        json.dump(step_output, f, indent=2, ensure_ascii=False)
                    self.logger.debug("Saved validation history")
                except Exception as e:
                    self.logger.warning(f"Could not save validation history: {e}")


