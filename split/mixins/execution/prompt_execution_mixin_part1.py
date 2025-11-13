"""
Prompt execution

Mixin for WorkflowProcessor class.
Contains methods: _process_prompt_execution_step, _parse_json_response
NO LOGIC CHANGES - exact copy of original code
"""

from typing import Dict, List, Optional, Any

class PromptExecutionMixin:
    """Mixin class containing prompt execution."""

    def _process_prompt_execution_step(self, execution: Dict, step: Optional[Dict] = None, output_file: Optional[str] = None) -> None:
        """Process a prompt execution step with support for reruns."""
        self.logger.info(f"\nExecuting: {execution['goal']}")

        # Extract step_id from step
        step_id = step.get('step_id') if step else None

        # Check if selection is required for this execution
        needs_selection = execution.get('selection_required', False)

        # Track state for reruns
        rerun_count = 0
        previous_results = []
        rerun_feedback = None

        # Loop to handle reruns
        while True:
            # Construct the prompt (may be modified for reruns)
            if rerun_count == 0:
                prompt = self._construct_prompt(execution, step_id=step_id)
            else:
                prompt = self._construct_rerun_prompt(execution, previous_results, rerun_feedback, step_id=step_id)

            # Prepare messages for API call
            # Check if this is a per-model prompt (structured JSON request)
            is_json_structured = '_per_model_metadata' in self.user_inputs or 'models' in execution.get('prompt_structure', {})

            if is_json_structured:
                system_message = "You are an AI that processes JSON requests to generate or refine image generation prompts. Parse the JSON request and respond with a JSON object containing the requested prompts."
            else:
                system_message = "You are an AI that helps generate creative content based on user selections. Always respond with valid JSON format."

            # Check if this execution requires image input
            prompt_structure = execution.get('prompt_structure', {})
            image_input_key = prompt_structure.get('image_input')

            # Construct user message (with or without image)
            if image_input_key:
                # Resolve the image path from the template variable
                image_path_template = image_input_key.strip('{}')

                # First check if this is mapped in dynamic_input
                dynamic_input = execution.get('dynamic_input', {})
                if image_path_template in dynamic_input:
                    # Get the mapped key (e.g., "{user_selected_image_path}" or {"$ref": "step3.final_output.image_path"})
                    mapped_value = dynamic_input[image_path_template]
                    if isinstance(mapped_value, dict) and '$ref' in mapped_value:
                        # Resolve the $ref
                        image_path = self._resolve_reference(mapped_value, current_step_id=step_id)
                        self.logger.debug(f"Resolved image path from $ref: {image_path}")
                    elif isinstance(mapped_value, str):
                        mapped_key = mapped_value.strip('{}')
                        image_path = self.user_inputs.get(mapped_key)
                    else:
                        image_path = self.user_inputs.get(image_path_template)
                else:
                    image_path = self.user_inputs.get(image_path_template)

                if not image_path:
                    raise ValueError(f"Image path not found for key: {image_path_template}")

                self.logger.info(f"Analyzing image: {image_path}")

                # Encode image to base64
                base64_str, image_format = self._encode_image_to_base64(image_path)

                # Construct multimodal user message
                user_message = {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/{image_format};base64,{base64_str}"
                            }
                        }
                    ]
                }
            else:
                # Simple text-only message
                user_message = {"role": "user", "content": prompt}

            messages = [
                {"role": "system", "content": system_message},
                user_message
            ]

            # Check if this execution specifies custom AI config
            execution_ai_config = execution.get('ai_config')

            if execution_ai_config:
                # Create provider with merged config (supports ai_config override)
                temp_provider = self._create_provider_with_config(execution)

                # Make API call with temporary provider
                response_format = self._get_response_format_schema(execution)
                content_str = temp_provider.call_api(messages, response_format=response_format, cancel_event=None)
            else:
                # Use default provider
                response_format = self._get_response_format_schema(execution)
                content_str = self.ai_provider.call_api(messages, response_format=response_format, cancel_event=None)

            # Parse and display response
            try:
                # Parse JSON response
                content = self._parse_json_response(content_str)

                # Store the entire response
                self.user_inputs['api_response'] = content

                # IMPORTANT: Store in execution array immediately to preserve data even if later steps fail
                if step:
                    # Find the execution index for this execution
                    exec_index = None
                    for i, ex in enumerate(step.get('execution', [])):
                        if ex.get('type') == 'prompt_execution' and ex.get('goal') == execution.get('goal'):
                            exec_index = i
                            break

                    if exec_index is not None:
                        # Initialize execution array if needed
                        if 'execution' not in self.user_inputs:
                            self.user_inputs['execution'] = []

                        # Extend array to accommodate this index
                        while len(self.user_inputs['execution']) <= exec_index:
                            self.user_inputs['execution'].append(None)

                        # Store the response
                        self.user_inputs['execution'][exec_index] = content
                        self.logger.debug(f"Stored execution {exec_index} output immediately after API response")

                        # Try to save incrementally (don't fail if validation fails)
                        if output_file and 'output_contract' in step:
                            try:
                                step_output = self._construct_step_output(step, skip_validation=True)
                                with open(output_file, 'w', encoding='utf-8') as f:
                                    json.dump(step_output, f, indent=2, ensure_ascii=False)
                                self.logger.debug(f"💾 Saved execution {exec_index} output to file")
                            except Exception as e:
                                self.logger.warning(f"Could not save execution output: {str(e)}")

                # Special handling for prompts (step 2) - display and offer refinement
                if 'prompts' in content:
                    self._display_prompts_formatted(content['prompts'])

                    # Save output immediately after prompts are generated
                    if step and output_file:
                        try:
                            step_output = self._construct_step_output(step)
                            with open(output_file, 'w', encoding='utf-8') as f:
                                json.dump(step_output, f, indent=2, ensure_ascii=False)
                            self.logger.info(f"\n✅ Step output saved to {output_file}")

                            # Clear cache so next load gets fresh data from file
                            if 'step2' in self.step_outputs_cache:
                                del self.step_outputs_cache['step2']
                        except Exception as e:
                            self.logger.error(f"Error saving step output: {str(e)}")
                            raise

                    # Always offer refinement after generating prompts (loop until satisfied)
                    while True:
                        self.logger.info("\nWould you like to refine any prompts?")
                        refine = input("Press 'r' to refine, or Enter to continue: ").strip().lower()
                        if refine == 'r':
                            # Load the current step output
                            step_output = self._load_step_output('step2')

                            # Use the new history-based refinement
                            refine_result = self._refine_step2_prompts(step_output)
                            if refine_result:
                                # Refinement was performed, reload and display
                                self.logger.info("\n✓ Prompts updated successfully!")
                                updated_step_output = self._load_step_output('step2')
                                updated_prompts = updated_step_output.get('final_output', {}).get('prompts', {})
                                self._display_prompts_formatted(updated_prompts, title="UPDATED PROMPTS")

                                # Update content with new prompts
                                content['prompts'] = updated_prompts
                                self.user_inputs['api_response'] = content
                                # Loop back to ask again
                            else:
                                # User cancelled refinement
                                break
                        else:
                            # User is satisfied, exit refinement loop
                            break

                # Special handling for video prompts (step 3) - display and offer refinement
                elif 'motion_2_0' in content or 'midjourney_animate' in content:
                    # Check if this was a rerun after validation
                    was_validation_rerun = 'validation_rerun_feedback' in self.user_inputs

                    # Display video prompts
                    motion_2_0 = content.get('motion_2_0', {})
                    midjourney = content.get('midjourney_animate', {})

                    if motion_2_0:
                        self.logger.info(f"\n{'─'*80}")
                        self.logger.info("📹 MOTION 2.0 PROMPTS")
                        self.logger.info(f"{'─'*80}")
                        for key, value in motion_2_0.items():
                            char_count = len(value) if isinstance(value, str) else 0
                            self.logger.info(f"\n{key.replace('_', ' ').title()} ({char_count} characters):")
                            self.logger.info(f"{'─'*80}")
                            self.logger.info(value)

                    # Clear validation rerun feedback if this was a rerun
                    if was_validation_rerun:
                        del self.user_inputs['validation_rerun_feedback']
                        if 'validation_selected_prompts' in self.user_inputs:
                            del self.user_inputs['validation_selected_prompts']
                        # Clear original and shortened prompts for fresh validation
                        if 'original_motion_2_0' in self.user_inputs:
                            del self.user_inputs['original_motion_2_0']
                        if 'shortened_motion_2_0' in self.user_inputs:
                            del self.user_inputs['shortened_motion_2_0']
                        self.logger.debug("Cleared validation rerun feedback and previous validation data")

                    if midjourney:
                        self.logger.info(f"\n{'─'*80}")
                        self.logger.info("🎬 MIDJOURNEY ANIMATE PROMPTS")
                        self.logger.info(f"{'─'*80}")
                        for key, value in midjourney.items():
                            char_count = len(value) if isinstance(value, str) else 0
                            self.logger.info(f"\n{key.replace('_', ' ').title()} ({char_count} characters):")
                            self.logger.info(f"{'─'*80}")
                            self.logger.info(value)

                    # Don't save output here if there are more executions to run
                    # The step output will be saved after all executions complete (including validation)
                    # Only offer refinement if we've already completed all executions
                    # Check if there are more executions after this one
                    current_exec_index = None
                    if step:
                        for i, ex in enumerate(step.get('execution', [])):
                            if ex.get('type') == 'prompt_execution' and ex.get('goal') == execution.get('goal'):
                                current_exec_index = i
                                break

                    has_more_executions = False
                    if step and current_exec_index is not None:
                        remaining_execs = step.get('execution', [])[current_exec_index + 1:]
                        has_more_executions = len(remaining_execs) > 0
                        self.logger.debug(f"Current execution index: {current_exec_index}, has more executions: {has_more_executions}")

                    # Only offer refinement if all executions are complete
                    if has_more_executions:
                        self.logger.debug("Skipping refinement prompt - more executions remaining")
                        return  # Continue to next execution

                    # Save output immediately after video prompts are generated (only if no more executions)
                    if step and output_file:
                        try:
                            step_output = self._construct_step_output(step)
                            with open(output_file, 'w', encoding='utf-8') as f:
                                json.dump(step_output, f, indent=2, ensure_ascii=False)
                            self.logger.info(f"\n✅ Step output saved to {output_file}")

                            # Clear cache so next load gets fresh data from file
                            if 'step3' in self.step_outputs_cache:
                                del self.step_outputs_cache['step3']
                        except Exception as e:
                            self.logger.error(f"Error saving step output: {str(e)}")
                            raise

                    # Always offer refinement after generating video prompts (loop until satisfied)
                    while True:
                        self.logger.info("\nWould you like to refine any video prompts?")
                        refine = input("Press 'r' to refine, or Enter to continue: ").strip().lower()
                        if refine == 'r':
                            # Load the current step output
                            step_output = self._load_step_output('step3')

                            # Use the new history-based refinement
                            success, refined_types = self._refine_step3_prompts(step_output)
                            if success:
                                # Refinement was performed, reload and display ONLY the refined prompts
                                self.logger.info("\n✓ Video prompts updated successfully!")
                                updated_step_output = self._load_step_output('step3')
                                updated_motion = updated_step_output.get('final_output', {}).get('motion_2_0', {})
                                updated_midjourney = updated_step_output.get('final_output', {}).get('midjourney_animate', {})

                                # Display ONLY the prompts that were refined
                                if 'motion_2_0' in refined_types and updated_motion:
                                    self.logger.info(f"\n{'─'*80}")
                                    self.logger.info("📹 UPDATED MOTION 2.0 PROMPTS")
                                    self.logger.info(f"{'─'*80}")
                                    for key, value in updated_motion.items():
                                        char_count = len(value) if isinstance(value, str) else 0
                                        self.logger.info(f"\n{key.replace('_', ' ').title()} ({char_count} characters):")
                                        self.logger.info(f"{'─'*80}")
                                        self.logger.info(value)

                                if 'midjourney_animate' in refined_types and updated_midjourney:
                                    self.logger.info(f"\n{'─'*80}")
                                    self.logger.info("🎬 UPDATED MIDJOURNEY ANIMATE PROMPTS")
                                    self.logger.info(f"{'─'*80}")
                                    for key, value in updated_midjourney.items():
                                        char_count = len(value) if isinstance(value, str) else 0
                                        self.logger.info(f"\n{key.replace('_', ' ').title()} ({char_count} characters):")
                                        self.logger.info(f"{'─'*80}")
                                        self.logger.info(value)

                                # Update content with new prompts
                                content['motion_2_0'] = updated_motion
                                content['midjourney_animate'] = updated_midjourney
                                self.user_inputs['api_response'] = content
                                # Loop back to ask again
                            else:
                                # User cancelled refinement
                                break
                        else:
                            # User is satisfied, exit refinement loop
                            break

                # Special handling for text_sets (step 4) - display and ask for paragraph selection
                elif 'text_sets' in content:
                    # Track refinement history for Step 4
                    refinement_history = []
                    max_reruns = 5
                    rerun_count = 0

                    # Loop to allow rerunning with feedback
                    while rerun_count <= max_reruns:
                        text_sets = content['text_sets']

                        # Collect all paragraphs from all sets
                        all_addressed = []
                        all_non_addressed = []

                        for text_set in text_sets:
                            set_id = text_set.get('set_id', 'unknown')
                            paragraphs = text_set.get('paragraphs', [])

                            for para in paragraphs:
                                # Add set_id to paragraph for tracking
                                para_with_set = para.copy()
                                para_with_set['source_set_id'] = set_id

                                if para.get('type') == 'addressed':
                                    all_addressed.append(para_with_set)
                                else:
                                    all_non_addressed.append(para_with_set)

                        # Combine all paragraphs for display
                        all_paragraphs = all_addressed + all_non_addressed

                        # Display all paragraphs with simple numbering
                        self.logger.info(f"\n{'='*80}")
                        if rerun_count == 0:
                            self.logger.info("📝 GENERATED PARAGRAPHS")
                        else:
                            self.logger.info(f"📝 REGENERATED PARAGRAPHS (Iteration {rerun_count})")
                        self.logger.info(f"{'='*80}\n")

                        for idx, para in enumerate(all_paragraphs, 1):
                            set_id = para.get('source_set_id', 'unknown')
                            para_type = para.get('type', 'unknown')
                            type_label = "ADDRESSED" if para_type == 'addressed' else "NON-ADDRESSED"
                            sentences = para.get('sentences', [])

                            self.logger.info(f"{'─'*80}")
                            self.logger.info(f"  [{idx}] {type_label} - From {set_id.upper()}")
                            self.logger.info(f"{'─'*80}")
                            for sentence in sentences:
                                self.logger.info(f"    {sentence}")
                            self.logger.info("")

                        # Ask user to select 1 paragraph or rerun
                        self.logger.info(f"\n{'='*80}")
                        self.logger.info("Select 1 paragraph:")
                        self.logger.info(f"{'='*80}")

                        selected_idx = None
                        should_rerun = False

                        while selected_idx is None and not should_rerun:
                            try:
                                # Always offer 'r' option for Step 4
                                if step and step.get('step_id') == 'step4':
                                    selection = input(f"\nEnter paragraph number (1-{len(all_paragraphs)}) or 'r' to rerun with feedback: ").strip().lower()
                                else:
                                    selection = input(f"\nEnter paragraph number (1-{len(all_paragraphs)}): ").strip()

                                if selection == 'r' and step and step.get('step_id') == 'step4':
                                    # User wants to rerun with feedback
                                    if rerun_count >= max_reruns:
                                        self.logger.warning(f"Maximum reruns ({max_reruns}) reached. Please select a paragraph.")
                                        continue

                                    should_rerun = True
