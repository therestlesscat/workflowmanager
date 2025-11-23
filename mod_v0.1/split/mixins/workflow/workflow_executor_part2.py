"""
Main workflow execution - Part 2

Mixin for WorkflowProcessor class.
Contains methods: process_workflow (continued)
NO LOGIC CHANGES - exact copy of original code
"""

from typing import Dict, List, Optional, Any

class WorkflowExecutorPart2:
    """Mixin class containing main workflow execution (part 2)."""

                                        # User chose to continue
                                        break
                            # Continue to next step
                            self.logger.info("\n✓ Continuing to next step...")
                            continue
                        # Special handling for step7: Display color themes table even when loading from file
                        if step_id == 'step7':
                            try:
                                step_output = self._load_step_output(step_id)
                                themes = step_output.get('final_output', {}).get('themes', [])
                                placement = step_output.get('final_output', {}).get('placement', 'unknown')
                                if themes:
                                    # Load placement into user_inputs for display
                                    self.user_inputs['placement'] = placement
                                    # Display the color themes table (without selection)
                                    self._display_and_select_color_themes({'themes': themes}, allow_selection=False)
                                    # Show selected combination
                                    selected_combo_number = step_output.get('final_output', {}).get('selected_combo_number')
                                    selected_theme_name = step_output.get('final_output', {}).get('selected_theme_name')
                                    if selected_combo_number and selected_theme_name:
                                        self.logger.info(f"\n✓ Previously selected: #{selected_combo_number} from {selected_theme_name}\n")
                            except Exception as e:
                                self.logger.warning(f"Could not display step7 color themes: {e}")
                        # Skip to next step unless we're regenerating
                        if not should_regenerate:
                            continue  # Skip to next step
                # Special handling for step3 (Image → Video) with partial resume capability
                start_from_execution = 0
                if step_id == 'step3' and os.path.exists(output_file):
                    try:
                        step_output = self._load_step_output(step_id)
                        # Check if executions 0 (file_input) and 1 (image_analysis) are complete
                        has_image_path = step_output.get('final_output', {}).get('image_path')
                        has_image_analysis = step_output.get('final_output', {}).get('image_analysis')
                        has_video_prompts = step_output.get('final_output', {}).get('motion_2_0') or step_output.get('final_output', {}).get('midjourney_animate')
                        if has_image_path and has_image_analysis:
                            self.logger.info(f"\n{'='*80}")
                            self.logger.info(f"🔄 Resuming {step_id} - image analysis already complete")
                            self.logger.info(f"   File: {output_file}")
                            self.logger.info(f"{'='*80}\n")
                            # Load existing data into user_inputs
                            self.user_inputs['user_selected_image_path'] = has_image_path
                            self.user_inputs['api_response'] = has_image_analysis
                            # Store in execution array for reference resolution
                            if 'execution' not in self.user_inputs:
                                self.user_inputs['execution'] = []
                            while len(self.user_inputs['execution']) <= 1:
                                self.user_inputs['execution'].append(None)
                            self.user_inputs['execution'][1] = has_image_analysis
                            self.logger.debug("Loaded execution[1] from saved output")
                            # If video prompts exist, check if validation has been completed
                            if has_video_prompts:
                                # Load the motion_2_0 prompts into execution array for validation access
                                motion_2_0 = step_output['final_output'].get('motion_2_0', {})
                                if motion_2_0:
                                    # Store in execution array for validation to access
                                    if 'execution' not in self.user_inputs:
                                        self.user_inputs['execution'] = []
                                    while len(self.user_inputs['execution']) <= 2:
                                        self.user_inputs['execution'].append(None)
                                    self.user_inputs['execution'][2] = step_output['final_output']
                                    self.logger.debug("Loaded execution[2] from saved output for validation")
                                # Check if validation has been completed
                                has_original_motion = 'original_motion_2_0' in step_output.get('final_output', {})
                                if not has_original_motion:
                                    # Validation hasn't been completed yet - resume from execution 3
                                    self.logger.info(f"\n{'='*80}")
                                    self.logger.info(f"🔄 Resuming {step_id} - validation incomplete")
                                    self.logger.info(f"   Video prompts were generated but validation step didn't complete")
                                    self.logger.info(f"   Continuing from execution 3 (validation)")
                                    self.logger.info(f"{'='*80}\n")
                                    start_from_execution = 3
                                    # Don't continue here - let the execution loop run
                                else:
                                    # Validation is complete
                                    if self.ask_for_refinement:
                                        # Offer refinement
                                        self.logger.info("Video prompts already generated and validated.")
                                        # Display existing prompts
                                        midjourney = step_output['final_output'].get('midjourney_animate', {})
                                        if motion_2_0:
                                            self.logger.info(f"\n{'─'*80}")
                                            self.logger.info("📹 MOTION 2.0 PROMPTS")
                                            self.logger.info(f"{'─'*80}")
                                            for key, value in motion_2_0.items():
                                                self.logger.info(f"\n{key}:")
                                                self.logger.info(value)
                                        if midjourney:
                                            self.logger.info(f"\n{'─'*80}")
                                            self.logger.info("🎬 MIDJOURNEY ANIMATE PROMPTS")
                                            self.logger.info(f"{'─'*80}")
                                            for key, value in midjourney.items():
                                                self.logger.info(f"\n{key}:")
                                                self.logger.info(value)
                                        retry = input("\nWould you like to regenerate the video prompts? (y/n): ").strip().lower()
                                        if retry == 'y':
                                            # Start from execution 2 (video prompt generation)
                                            start_from_execution = 2
                                        else:
                                            # User is satisfied, skip entire step
                                            self.logger.info("Keeping existing video prompts.")
                                            continue
                                    else:
                                        # Validation complete and no refinement requested
                                        self.logger.info("Keeping existing video prompts.")
                                        continue
                            else:
                                # Image analysis exists but no video prompts yet, start from execution 2
                                start_from_execution = 2
                    except Exception as e:
                        self.logger.warning(f"Could not resume from partial step output: {e}")
                        # Fall through to process from beginning
                # Ask if user is ready to proceed (only for new steps, not when loading existing)
                if not os.path.exists(output_file):
                    self.logger.info(f"\n{'='*80}")
                    self.logger.info(f"Ready to proceed to {step_id}?")
                    self.logger.info(f"{'='*80}")
                    while True:
                        ready = input("\nPress Enter to continue, or 'q' to quit: ").strip().lower()
                        if ready == 'q':
                            self.logger.info("\n👋 Exiting workflow...")
                            return
                        elif ready == '':
                            break
                        else:
                            self.logger.warning("Please press Enter to continue or 'q' to quit")
                # Process all executions in the step
                self.logger.info(f"\n{'='*80}")
                self.logger.info(f"▶️  Processing {step_id}")
                self.logger.info(f"{'='*80}\n")
                # Special handling for step4: calculate sentences_per_paragraph from duration
                if step_id == 'step4':
                    duration_obj = self.user_inputs.get('_duration_object')
                    if duration_obj and isinstance(duration_obj, dict) and 'sentences_per_paragraph' in duration_obj:
                        self.user_inputs['sentences_per_paragraph'] = duration_obj['sentences_per_paragraph']
                        self.logger.debug(f"Set sentences_per_paragraph={duration_obj['sentences_per_paragraph']} from duration object")
                    else:
                        # Legacy fallback: calculate from duration value
                        duration_value = self.user_inputs.get('duration')
                        sentence_map = {15: 2, 30: 3, 60: 4}
                        self.user_inputs['sentences_per_paragraph'] = sentence_map.get(duration_value, 3)
                        self.logger.debug(f"Calculated sentences_per_paragraph={self.user_inputs['sentences_per_paragraph']} from legacy duration={duration_value}")
                # Special handling for step6: extract paragraph text from step4 selected_paragraph
                if step_id == 'step6':
                    # Load step4 output to get selected_paragraph
                    try:
                        step4_output = self._load_step_output('step4')
                        selected_paragraph = step4_output.get('final_output', {}).get('selected_paragraph', {})
                        if selected_paragraph and 'sentences' in selected_paragraph:
                            # Join sentences into a single text string
                            sentences = selected_paragraph['sentences']
                            paragraph_text = ' '.join(sentences)
                            self.user_inputs['selected_paragraph_text'] = paragraph_text
                            self.logger.debug(f"Extracted paragraph text from step4: {len(paragraph_text)} characters")
                    except Exception as e:
                        self.logger.warning(f"Could not extract paragraph text from step4: {e}")
                        self.user_inputs['selected_paragraph_text'] = ""
                # Special handling for step7: ask for text placement before execution
                if step_id == 'step7' and 'placement' not in self.user_inputs:
                    self.logger.info(f"\n{'='*80}")
                    self.logger.info("📍 TEXT PLACEMENT SELECTION")
                    self.logger.info(f"{'='*80}\n")
                    self.logger.info("Where will the text overlay appear in the video?\n")
                    self.logger.info("1. Top    - Upper third of the image")
                    self.logger.info("2. Middle - Center region of the image")
                    self.logger.info("3. Bottom - Lower third of the image\n")
                    placement = None
                    while placement is None:
                        try:
                            selection = input("Please select text placement (1-3): ").strip()
                            idx = int(selection)
                            if idx == 1:
                                placement = "top"
                            elif idx == 2:
                                placement = "middle"
                            elif idx == 3:
                                placement = "bottom"
                            else:
                                self.logger.warning("Please enter 1, 2, or 3")
                                continue
                            self.logger.info(f"\n✓ Selected: {placement.upper()} region\n")
                            self.user_inputs['placement'] = placement
                        except ValueError:
                            self.logger.warning("Please enter a valid number (1-3)")
                # Wrap execution loop in while to support validation rerun
                exec_restart = True
                while exec_restart:
                    exec_restart = False  # Reset flag
                    for exec_index, execution in enumerate(step['execution']):
                        # Skip executions if resuming from a later point
                        if exec_index < start_from_execution:
                            self.logger.debug(f"Skipping execution {exec_index} (resuming from {start_from_execution})")
                            continue
                        try:
                            # Process the execution based on its type
                            if execution['type'] == 'user_input':
                                self._process_user_input_step(execution)
                            elif execution['type'] == 'file_input':
                                self._process_file_input_step(execution)
                            elif execution['type'] == 'prompt_execution':
                                self._process_prompt_execution_step(execution, step, output_file)
                                # Note: Execution output storage and incremental save now happens inside
                                # _process_prompt_execution_step immediately after API response
                            elif execution['type'] == 'file_export':
                                self._process_file_export_step(execution, step, output_file)
                            elif execution['type'] == 'validation':
                                self._process_validation_step(execution, step, output_file, exec_index)
                        except ValidationRerunRequested as e:
                            # User requested regeneration after validation
                            # Find the prompt_execution that generates video prompts (execution 2 in step3)
                            prompt_gen_index = None
                            for i, ex in enumerate(step['execution']):
                                if ex.get('type') == 'prompt_execution' and 'motion_2_0' in ex.get('prompt_structure', {}):
                                    prompt_gen_index = i
                                    break
                            if prompt_gen_index is None:
                                self.logger.error("Could not find video prompt generation execution")
                                raise
                            self.logger.info(f"\n🔄 Restarting from execution {prompt_gen_index} (video prompt generation)...")
                            # Set start_from_execution to the found index and break to restart execution loop
                            start_from_execution = prompt_gen_index
                            # Restart the execution loop from the prompt generation execution
                            exec_restart = True
                            break
                        except KeyboardInterrupt:
                            # User pressed Ctrl+C - cancel the workflow
                            self.logger.info(f"\n\n{'='*80}")
                            self.logger.info("⚠️  Workflow interrupted by user (Ctrl+C)")
                            self.logger.info(f"{'='*80}\n")
                            raise
                        except Exception as e:
                            self.logger.error(f"Error processing execution: {str(e)}")
                            raise
                # After all executions, validate and save final step output
                if 'output_contract' in step:
                    try:
                        step_output = self._construct_step_output(step)
                        with open(output_file, 'w', encoding='utf-8') as f:
                            json.dump(step_output, f, indent=2, ensure_ascii=False)
                        self.logger.info(f"\n✅ Step output saved to {output_file}")
                    except Exception as e:
                        self.logger.error(f"Error constructing step output: {str(e)}")
                        raise
            # All steps completed
            self.logger.info(f"\n{'='*80}")
            self.logger.info("🎉 All workflow steps completed!")
            self.logger.info(f"{'='*80}")
            # Check if the last step executed is the final step in workflow
            last_step_id = self.workflow['steps'][-1].get('step_id', '')
            is_final_step = (step_id == last_step_id)
            # Skip satisfaction question if we're on the final step
            if is_final_step:
                self.logger.info("\n✅ Workflow completed successfully!")
                break  # Exit the satisfaction loop
            # Ask if user is satisfied (for non-final steps)
            satisfied = input("\nAre you satisfied with this workflow? (y/n): ").strip().lower()
            if satisfied in ['y', 'yes']:
                self.logger.info("\n✅ Workflow completed successfully!")
                break  # Exit the satisfaction loop
            # User not satisfied - backup and restart
            self.logger.info("\n🔄 Starting workflow restart process...")
            # Backup current workflow
            self._backup_workflow()
            # Select restart mode
            mode = self._select_restart_mode()
            if mode == 1:
                # Brand new - delete everything including state
                self.logger.info("\n🗑️  Deleting all workflow files (including state)...")
                self._delete_workflow_files(keep_state=False)
                # Reload state (will ask for duration again)
                self.logger.info("\n🔄 Restarting with fresh settings...")
                workflow_state = self._load_or_get_workflow_state()
                # Store duration value in user_inputs (extract from object if needed)
                duration = workflow_state['duration']
                if isinstance(duration, dict):
                    self.user_inputs['duration'] = duration['value']
                    self.user_inputs['_duration_object'] = duration
                else:
                    self.user_inputs['duration'] = duration
