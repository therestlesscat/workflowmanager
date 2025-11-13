"""
Main workflow execution

Mixin for WorkflowProcessor class.
Contains methods: process_workflow
NO LOGIC CHANGES - exact copy of original code
"""

from typing import Dict, List, Optional, Any

class WorkflowExecutorMixin:
    """Mixin class containing main workflow execution."""

    def process_workflow(self) -> None:
        """Process all steps in the workflow with satisfaction retry loop."""
        # Create project folder and ws subfolder if they don't exist
        os.makedirs(self.project_folder, exist_ok=True)
        os.makedirs(self.ws_folder, exist_ok=True)

        # Load or get workflow state (duration, etc.)
        workflow_state = self._load_or_get_workflow_state()

        # Store duration value in user_inputs (for step1 output compatibility)
        # Keep full duration object in workflow_state for metadata like sentences_per_paragraph
        duration = workflow_state['duration']
        if isinstance(duration, dict):
            self.user_inputs['duration'] = duration['value']
            self.user_inputs['_duration_object'] = duration  # Store full object for later use
        else:
            self.user_inputs['duration'] = duration

        # Main satisfaction loop - continue until user is satisfied
        while True:
            # Build previous aesthetics and rejected ideas instruction for step1
            exclusion_parts = []

            # Add previous aesthetics (with title + description)
            if 'previous_aesthetics' in workflow_state and workflow_state['previous_aesthetics']:
                aesthetic_exclusions = []
                for aesthetic in workflow_state['previous_aesthetics']:
                    if isinstance(aesthetic, dict):
                        title = aesthetic.get('aesthetic_title', '')
                        description = aesthetic.get('aesthetic_description', '')
                        if description:
                            aesthetic_exclusions.append(f'"{title}": {description}')
                        else:
                            aesthetic_exclusions.append(f'"{title}"')
                    else:
                        # Legacy string format
                        aesthetic_exclusions.append(f'"{aesthetic}"')

                if aesthetic_exclusions:
                    excluded_aesthetics = ', '.join(aesthetic_exclusions)
                    exclusion_parts.append(f"DO NOT generate these aesthetics (used in previous attempts): {excluded_aesthetics}")

            # Add previous rejected ideas
            if 'previous_rejected_ideas' in workflow_state and workflow_state['previous_rejected_ideas']:
                rejected_summaries = []
                for idea in workflow_state['previous_rejected_ideas']:
                    label = idea.get('label', '')
                    desc = idea.get('description', '')
                    if label:
                        rejected_summaries.append(f'"{label}" ({desc})')

                if rejected_summaries:
                    excluded_ideas = '\n- '.join(rejected_summaries)
                    exclusion_parts.append(f"DO NOT generate ideas similar to these previously rejected concepts:\n- {excluded_ideas}")

            # Combine all exclusions or use default message
            if exclusion_parts:
                self.user_inputs['previous_aesthetics_instruction'] = '\n\n'.join(exclusion_parts) + '\n\nGenerate completely different and fresh concepts that are distinct from all of the above.'
            else:
                self.user_inputs['previous_aesthetics_instruction'] = "This is the first generation - no aesthetics or ideas to exclude."

            # Process each step
            for step in self.workflow['steps']:
                step_id = step.get('step_id', 'unknown')
                step_output = None

                # Check if output file already exists
                output_file = os.path.join(self.ws_folder, f"step_{step_id}_output.json")
                if os.path.exists(output_file):
                    # Load the existing output into cache for reference by later steps
                    try:
                        step_output = self._load_step_output(step_id)
                        self.logger.debug(f"Loaded existing output for {step_id} into cache")
                    except Exception as e:
                        self.logger.warning(f"Could not load existing output for {step_id}: {e}")

                    # Check if this is step3 with incomplete validation
                    skip_validation_incomplete = False
                    has_video_prompts = step_output and 'final_output' in step_output and (
                        step_output.get('final_output', {}).get('motion_2_0') or
                        step_output.get('final_output', {}).get('midjourney_animate')
                    )
                    if step_id == 'step3' and has_video_prompts:
                        has_original_motion = 'original_motion_2_0' in step_output.get('final_output', {})
                        if not has_original_motion:
                            # Validation incomplete - don't skip this step
                            self.logger.info(f"\n{'='*80}")
                            self.logger.info(f"🔄 Detected incomplete validation for {step_id}")
                            self.logger.info(f"   Video prompts were generated but validation didn't complete")
                            self.logger.info(f"   Resuming step to complete validation...")
                            self.logger.info(f"{'='*80}\n")
                            skip_validation_incomplete = True

                    # Only enter skip logic if validation is not incomplete
                    if not skip_validation_incomplete and self._is_selection_incomplete(step_id, step_output):
                        if self._complete_incomplete_selection(step_id, step, step_output, output_file):
                            # Selection completed successfully, continue to next step
                            continue
                        else:
                            # Failed to complete selection, may need to regenerate
                            self.logger.warning(f"Failed to complete selection for {step_id}, will regenerate")
                            # Fall through to regenerate the step

                    # Check if this is a prompts step and refinement is enabled
                    has_prompts = step_output and 'final_output' in step_output and 'prompts' in step_output.get('final_output', {})
                    if not skip_validation_incomplete and self.ask_for_refinement and has_prompts:
                        self.logger.info(f"\n{'='*80}")
                        self.logger.info(f"🔄 Resuming {step_id} for refinement")
                        self.logger.info(f"   File: {output_file}")
                        self.logger.info(f"{'='*80}\n")

                        # Load prompts from saved output
                        prompts = step_output['final_output']['prompts']
                        self.user_inputs['api_response'] = {'prompts': prompts}

                        # Reconstruct metadata for refinement
                        # Find the prompt_execution in step
                        prompt_execution = next((ex for ex in step['execution'] if ex['type'] == 'prompt_execution'), None)
                        if prompt_execution and 'models' in prompt_execution.get('prompt_structure', {}):
                            # Resolve dynamic_input $refs
                            dynamic_input = prompt_execution.get('dynamic_input', {})
                            resolved_dynamic_input = {}
                            for key, value in dynamic_input.items():
                                if isinstance(value, dict) and '$ref' in value:
                                    resolved_value = self._resolve_reference(value, current_step_id=step_id)
                                    resolved_dynamic_input[key] = resolved_value
                                else:
                                    resolved_dynamic_input[key] = value

                            # Store metadata for refinement
                            self.user_inputs['_per_model_metadata'] = {
                                'prompt_structure': prompt_execution['prompt_structure'],
                                'resolved_dynamic_input': resolved_dynamic_input
                            }
                            self.logger.debug("Reconstructed per-model metadata for refinement")

                        # Display existing prompts
                        self._display_prompts_formatted(prompts)

                        # Enter refinement loop using history-based refinement
                        while True:
                            self.logger.info("\nWould you like to refine any prompts?")
                            refine = input("Press 'r' to refine, or Enter to continue: ").strip().lower()
                            if refine == 'r':
                                # Use the new history-based refinement
                                refine_result = self._refine_step2_prompts(step_output)
                                if refine_result:
                                    # Refinement was performed, reload and display
                                    self.logger.info("\n✓ Prompts updated successfully!")
                                    step_output = self._load_step_output(step_id)
                                    prompts = step_output['final_output']['prompts']
                                    self._display_prompts_formatted(prompts, title="UPDATED PROMPTS")

                                    # Update stored response
                                    self.user_inputs['api_response'] = {'prompts': prompts}
                                    # Loop back to ask again
                                else:
                                    # User cancelled refinement
                                    break
                            else:
                                # User is satisfied, exit refinement loop
                                break

                        continue  # Skip to next step after refinement

                    # Check if this is step3 with video prompts and refinement is enabled
                    # (has_video_prompts already defined above)
                    if not skip_validation_incomplete and step_id == 'step3' and self.ask_for_refinement and has_video_prompts:
                        self.logger.info(f"\n{'='*80}")
                        self.logger.info(f"🔄 Resuming {step_id} for refinement")
                        self.logger.info(f"   File: {output_file}")
                        self.logger.info(f"{'='*80}\n")

                        # Load video prompts from saved output
                        motion_2_0 = step_output['final_output'].get('motion_2_0', {})
                        midjourney_animate = step_output['final_output'].get('midjourney_animate', {})

                        # Also load image analysis for refinement context
                        image_analysis = step_output['final_output'].get('image_analysis', {})
                        if image_analysis:
                            if 'execution' not in self.user_inputs:
                                self.user_inputs['execution'] = []
                            while len(self.user_inputs['execution']) <= 1:
                                self.user_inputs['execution'].append(None)
                            self.user_inputs['execution'][1] = image_analysis
                            self.logger.debug("Loaded execution[1] (image_analysis) for refinement context")

                        # Display existing prompts with character counts
                        if motion_2_0:
                            self.logger.info(f"\n{'─'*80}")
                            self.logger.info("📹 MOTION 2.0 PROMPTS")
                            self.logger.info(f"{'─'*80}")
                            for key, value in motion_2_0.items():
                                char_count = len(value) if isinstance(value, str) else 0
                                self.logger.info(f"\n{key}: ({char_count} chars)")
                                self.logger.info(value)

                        if midjourney_animate:
                            self.logger.info(f"\n{'─'*80}")
                            self.logger.info("🎬 MIDJOURNEY ANIMATE PROMPTS")
                            self.logger.info(f"{'─'*80}")
                            for key, value in midjourney_animate.items():
                                char_count = len(value) if isinstance(value, str) else 0
                                self.logger.info(f"\n{key}: ({char_count} chars)")
                                self.logger.info(value)

                        # Enter refinement loop using history-based refinement
                        while True:
                            self.logger.info("\nWould you like to refine any video prompts?")
                            refine = input("Press 'r' to refine, or Enter to continue: ").strip().lower()
                            if refine == 'r':
                                # Use the new history-based refinement
                                success, refined_types = self._refine_step3_prompts(step_output)
                                if success:
                                    # Refinement was performed, reload and display ONLY the refined prompts
                                    self.logger.info("\n✓ Video prompts updated successfully!")
                                    step_output = self._load_step_output(step_id)
                                    motion_2_0 = step_output['final_output'].get('motion_2_0', {})
                                    midjourney_animate = step_output['final_output'].get('midjourney_animate', {})

                                    # Display ONLY the prompts that were refined
                                    if 'motion_2_0' in refined_types and motion_2_0:
                                        self.logger.info(f"\n{'─'*80}")
                                        self.logger.info("📹 UPDATED MOTION 2.0 PROMPTS")
                                        self.logger.info(f"{'─'*80}")
                                        for key, value in motion_2_0.items():
                                            char_count = len(value) if isinstance(value, str) else 0
                                            self.logger.info(f"\n{key}: ({char_count} chars)")
                                            self.logger.info(value)

                                    if 'midjourney_animate' in refined_types and midjourney_animate:
                                        self.logger.info(f"\n{'─'*80}")
                                        self.logger.info("🎬 UPDATED MIDJOURNEY ANIMATE PROMPTS")
                                        self.logger.info(f"{'─'*80}")
                                        for key, value in midjourney_animate.items():
                                            char_count = len(value) if isinstance(value, str) else 0
                                            self.logger.info(f"\n{key}: ({char_count} chars)")
                                            self.logger.info(value)
                                    # Loop back to ask again
                                else:
                                    # User cancelled refinement
                                    break
                            else:
                                # User is satisfied, exit refinement loop
                                break

                        continue  # Skip to next step after refinement

                    # Normal skip behavior for all other cases
                    if not skip_validation_incomplete:
                        # Normal skip behavior
                        self.logger.info(f"\n{'='*80}")
                        self.logger.info(f"⏭️  Skipping {step_id} - output file already exists")
                        self.logger.info(f"   File: {output_file}")
                        self.logger.info(f"   (Delete this file to re-run the step)")
                        self.logger.info(f"{'='*80}\n")

                        # Display summary of completed step
                        self._display_step_summary(step_id, step_output)

                        # Flag to track if we should regenerate instead of skip
                        should_regenerate = False

                        # Special handling for step2: Ask if user wants to refine prompts (only if flag is enabled)
                        if step_id == 'step2' and self.ask_for_refinement:
                            self.logger.info("\nWould you like to refine any prompts?")
                            regenerate = input("Press 'r' to refine, or Enter to continue: ").strip().lower()
                            if regenerate == 'r':
                                # Offer incremental refinement
                                refine_result = self._refine_step2_prompts(step_output)
                                if refine_result:
                                    # Refinement was performed, step output was updated
                                    self.logger.info("\n✓ Prompts updated successfully!")
                                    # Display the updated prompts
                                    self._display_step_summary(step_id, self._load_step_output(step_id))
                                    # Ask again if they want to continue refining
                                    continue_refining = input("\nRefine again? (r = refine again, Enter = continue to next step): ").strip().lower()
                                    if continue_refining == 'r':
                                        # Loop back by not setting should_regenerate
                                        continue  # Go back to the start of the for loop for this step
                                    else:
                                        self.logger.info("\n✓ Continuing to next step...")
                                        continue  # Skip to next step
                                else:
                                    # User cancelled refinement
                                    self.logger.info("\n✓ Continuing to next step...")
                                    continue
                            else:
                                self.logger.info("\n✓ Continuing to next step...")
                                continue  # Skip to next step

                        # Special handling for step6: Offer music refinement options (only if flag is enabled)
                        if step_id == 'step6' and self.ask_for_refinement:
                            # Get the step definition
                            step_def = next((s for s in self.workflow['steps'] if s['step_id'] == step_id), None)
                            if step_def:
                                while True:
                                    method = self._refine_step6_method(step_output, step_def)
                                    if method == 'reselect':
                                        # Re-select music option and regenerate
                                        reselect_result = self._reselect_step6_music(step_output, step_def)
                                        if reselect_result:
                                            # Reload and display
                                            self.logger.info("\n✓ New music prompts generated!")
                                            self._display_step_summary(step_id, self._load_step_output(step_id))
                                            # Loop back to ask again
                                    elif method == 'refine':
                                        # Refine with feedback
                                        refine_result = self._refine_step6_prompts(step_output)
                                        if refine_result:
                                            self.logger.info("\n✓ Music prompts updated successfully!")
                                            self._display_step_summary(step_id, self._load_step_output(step_id))
                                            # Loop back to ask again
                                    else:
