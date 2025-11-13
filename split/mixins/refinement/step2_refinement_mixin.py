"""
Step 2 prompt refinement

Mixin for WorkflowProcessor class.
Contains methods: _is_selection_incomplete, _refine_step2_prompts, _call_step2_refinement
NO LOGIC CHANGES - exact copy of original code
"""

from typing import Dict, List, Optional, Any

class Step2RefinementMixin:
    """Mixin class containing step 2 prompt refinement."""

    def _is_selection_incomplete(self, step_id: str, step_output: Dict) -> bool:
        """Check if a step has generated data but selection hasn't been completed.

        Args:
            step_id: The step ID (e.g., 'step1', 'step4', etc.)
            step_output: The loaded step output data

        Returns:
            True if selection is needed but incomplete, False otherwise
        """
        if not step_output or 'final_output' not in step_output:
            return False

        final_output = step_output['final_output']

        # Check each step type that requires selection
        if step_id == 'step1':
            # Has ideas but no selected_idea
            has_data = 'ideas' in final_output and final_output.get('ideas')
            has_selection = 'selected_idea' in final_output and final_output.get('selected_idea')
            return has_data and not has_selection

        elif step_id == 'step4':
            # Has text_sets but no selected_paragraph
            has_data = 'text_sets' in final_output and final_output.get('text_sets')
            has_selection = 'selected_paragraph' in final_output and final_output.get('selected_paragraph')
            return has_data and not has_selection

        elif step_id == 'step6':
            # Has dynamic_options but no selected_option_number
            has_data = 'dynamic_options' in final_output and final_output.get('dynamic_options')
            has_selection = 'selected_option_number' in final_output and final_output.get('selected_option_number')
            return has_data and not has_selection

        elif step_id == 'step7':
            # Has themes but no selected_combo_number
            has_data = 'themes' in final_output and final_output.get('themes')
            has_selection = 'selected_combo_number' in final_output and final_output.get('selected_combo_number')
            return has_data and not has_selection

        return False


    def _refine_step2_prompts(self, step_output: Dict) -> bool:
        """Refine specific prompts in step2 with user feedback.

        Args:
            step_output: The current step2 output data

        Returns:
            True if refinement was performed, False if cancelled
        """
        final_output = step_output.get('final_output', {})
        current_prompts = final_output.get('prompts', {})

        if not current_prompts:
            self.logger.error("No prompts found to refine")
            return False

        # Display current prompts with numbers
        self.logger.info("\n" + "="*80)
        self.logger.info("SELECT PROMPTS TO REFINE")
        self.logger.info("="*80)
        prompt_keys = list(current_prompts.keys())
        for idx, key in enumerate(prompt_keys, 1):
            self.logger.info(f"\n{idx}. {key}")
            self.logger.info(f"   {current_prompts[key][:150]}...")

        # Get selection (loop until valid input)
        selected_indices = None
        while selected_indices is None:
            self.logger.info("\n" + "-"*80)
            selection_input = input("Enter prompt numbers to refine (e.g., '1,3,4' or '1 3 4' or 'all'), or 'c' to cancel: ").strip().lower()

            if selection_input == 'c':
                return False

            # Parse selection
            if selection_input == 'all':
                selected_indices = list(range(1, len(prompt_keys) + 1))
            else:
                try:
                    # Accept both comma and space separated
                    if ',' in selection_input:
                        parts = selection_input.split(',')
                    else:
                        parts = selection_input.split()

                    selected_indices = [int(x.strip()) for x in parts]

                    # Validate
                    for idx in selected_indices:
                        if idx < 1 or idx > len(prompt_keys):
                            self.logger.error(f"Invalid index: {idx}. Must be between 1 and {len(prompt_keys)}")
                            selected_indices = None  # Reset to retry
                            break
                except ValueError:
                    self.logger.error("Invalid input format. Please enter numbers separated by commas or spaces (e.g., '1,3,4' or '1 3 4')")
                    selected_indices = None  # Reset to retry

        # Display selected prompts
        self.logger.info(f"\n{'='*80}")
        self.logger.info("SELECTED PROMPTS TO REFINE:")
        self.logger.info(f"{'='*80}")
        for idx in selected_indices:
            key = prompt_keys[idx - 1]
            self.logger.info(f"\n{idx}. {key}")
            self.logger.info(f"   {current_prompts[key][:200]}...")

        # Get single feedback for all selected prompts
        self.logger.info(f"\n{'─'*80}")
        feedback = self._get_multiline_input("\nWhat changes do you want for these prompts? (Press Enter on empty line to cancel)").strip()

        if not feedback:
            self.logger.info("\nNo feedback provided, cancelling refinement")
            return False

        # Apply same feedback to all selected prompts
        refinement_requests = {}
        for idx in selected_indices:
            key = prompt_keys[idx - 1]
            refinement_requests[key] = feedback

        # Load refinement history (if exists)
        refinement_history = step_output.get('refinement_history', [])

        # Build refinement prompt with full history
        self.logger.info(f"\n{'='*80}")
        self.logger.info("🔄 GENERATING REFINED PROMPTS...")
        self.logger.info(f"{'='*80}\n")

        # Call API with refinement context
        refined_prompts = self._call_step2_refinement(
            current_prompts=current_prompts,
            refinement_requests=refinement_requests,
            refinement_history=refinement_history
        )

        if not refined_prompts:
            self.logger.error("Failed to generate refined prompts")
            return False

        # Update only the refined prompts
        updated_prompts = current_prompts.copy()
        updated_prompts.update(refined_prompts)

        # Store this refinement iteration in history
        history_entry = {
            'iteration': len(refinement_history) + 1,
            'timestamp': datetime.now().isoformat(),
            'refinement_requests': refinement_requests,
            'previous_prompts': {k: current_prompts[k] for k in refinement_requests.keys()},
            'refined_prompts': refined_prompts
        }
        refinement_history.append(history_entry)

        # Update step output
        final_output['prompts'] = updated_prompts
        step_output['final_output'] = final_output
        step_output['refinement_history'] = refinement_history

        # Save updated output
        output_file = os.path.join(self.ws_folder, "step_step2_output.json")
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(step_output, f, indent=2, ensure_ascii=False)

        # Clear cache so next load gets updated data
        if 'step2' in self.step_outputs_cache:
            del self.step_outputs_cache['step2']

        return True


    def _call_step2_refinement(self, current_prompts: Dict, refinement_requests: Dict, refinement_history: list) -> Dict:
        """Call API to refine specific prompts with full history context.

        Args:
            current_prompts: Current prompt values
            refinement_requests: Dict of {model_key: feedback}
            refinement_history: List of previous refinement iterations

        Returns:
            Dict of {model_key: refined_prompt} for requested models only
        """
        # Build comprehensive refinement prompt
        system_message = "You are an AI that refines image generation prompts based on user feedback. You will see the full history of changes and must generate improved prompts that incorporate the requested modifications."

        # Build user message with full context
        prompt = "# TASK: Refine Image Generation Prompts\n\n"

        # Include refinement history if it exists
        if refinement_history:
            prompt += "## REFINEMENT HISTORY\n"
            prompt += "Previous iterations and changes:\n\n"
            for entry in refinement_history:
                prompt += f"### Iteration {entry['iteration']} ({entry['timestamp']})\n"
                for model_key, feedback in entry['refinement_requests'].items():
                    prompt += f"\n**{model_key}** - Feedback: {feedback}\n"
                    prompt += f"Previous: {entry['previous_prompts'][model_key][:200]}...\n"
                    prompt += f"Refined: {entry['refined_prompts'][model_key][:200]}...\n"
            prompt += "\n" + "="*80 + "\n\n"

        # Current prompts
        prompt += "## CURRENT PROMPTS\n\n"
        for key, value in current_prompts.items():
            prompt += f"**{key}**:\n{value}\n\n"

        # Refinement requests for this iteration
        prompt += "## REQUESTED CHANGES\n\n"
        for key, feedback in refinement_requests.items():
            prompt += f"**{key}**:\n"
            prompt += f"Feedback: {feedback}\n"
            prompt += f"Current prompt: {current_prompts[key]}\n\n"

        prompt += "## INSTRUCTIONS\n\n"
        prompt += "For each requested change above, generate a refined prompt that:\n"
        prompt += "1. Incorporates the specific feedback provided\n"
        prompt += "2. Maintains consistency with the overall scene concept\n"
        prompt += "3. Preserves any positive aspects from the current version\n"
        prompt += "4. Takes into account the full history of changes to avoid repeating past mistakes\n"

        # Add character limit instruction if any models have limits
        try:
            step2 = next((s for s in self.workflow['steps'] if s['step_id'] == 'step2'), None)
            if step2 and 'execution' in step2 and len(step2['execution']) > 0:
                models = step2['execution'][0].get('prompt_structure', {}).get('models', {})
                limited_models = []
                for key in refinement_requests.keys():
                    max_len = models.get(key, {}).get('max_length')
                    if max_len:
                        limited_models.append(f"{key} ({max_len} characters)")
                if limited_models:
                    prompt += "5. **CRITICAL CHARACTER LIMITS**:\n"
                    for limited in limited_models:
                        prompt += f"   • {limited}\n"
                    prompt += "\n"
                    prompt += "   ⚠️  BEFORE submitting, COUNT CHARACTERS in each field:\n"
                    prompt += "   - If any prompt exceeds its limit, you MUST REWRITE (not crop) using:\n"
                    prompt += "     • Shorter sentences (remove filler words like 'very', 'really', 'quite')\n"
                    prompt += "     • Active voice instead of passive ('Camera zooms' not 'The camera is zoomed')\n"
                    prompt += "     • Concrete nouns instead of abstract descriptions\n"
                    prompt += "     • Remove redundant adjectives (choose ONE strong adjective vs multiple weak ones)\n"
                    prompt += "   - Keep ALL technical details, motion specs, and creative direction intact\n"
                    prompt += "   - DO NOT truncate or crop at the limit - REWRITE to be concise\n"
                    prompt += "   - Example: 'A beautiful, serene scene with gentle, flowing movements' → 'Serene scene with gentle flow'\n"
        except:
            pass

        prompt += "\n"

        prompt += "Return ONLY a JSON object with the refined prompts for the models that need changes:\n"
        prompt += "{\n"
        for key in refinement_requests.keys():
            prompt += f'  "{key}": "refined prompt here",\n'
        prompt += "}"

        # Build response format schema with maxLength constraints from workflow
        schema_properties = {}

        # Load max_length constraints from step2 execution[0] in workflow
        try:
            step2 = next((s for s in self.workflow['steps'] if s['step_id'] == 'step2'), None)
            if step2 and 'execution' in step2 and len(step2['execution']) > 0:
                models = step2['execution'][0].get('prompt_structure', {}).get('models', {})
                for key in refinement_requests.keys():
                    max_len = models.get(key, {}).get('max_length')
                    if max_len:
                        schema_properties[key] = {"type": "string", "maxLength": max_len}
                    else:
                        schema_properties[key] = {"type": "string"}
            else:
                # Fallback if workflow structure not found
                for key in refinement_requests.keys():
                    schema_properties[key] = {"type": "string"}
        except Exception as e:
            self.logger.warning(f"Could not load max_length from workflow: {e}, using defaults")
            for key in refinement_requests.keys():
                schema_properties[key] = {"type": "string"}

        response_format = {
            "type": "json_schema",
            "json_schema": {
                "name": "image_prompts_refinement",
                "strict": True,
                "schema": {
                    "type": "object",
                    "properties": schema_properties,
                    "required": list(refinement_requests.keys()),
                    "additionalProperties": False
                }
            }
        }

        # Make API call
        messages = [
            {"role": "system", "content": system_message},
            {"role": "user", "content": prompt}
        ]

        try:
            content_str = self.ai_provider.call_api(messages, response_format=response_format, cancel_event=None)
            response = self._parse_json_response(content_str)

            # Validate response contains the requested keys
            for key in refinement_requests.keys():
                if key not in response:
                    self.logger.warning(f"Refined prompt missing for {key}")

            return response

        except Exception as e:
            self.logger.error(f"Error during refinement API call: {e}")
            return {}


