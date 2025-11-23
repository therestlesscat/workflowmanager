"""
Step 3 video prompt refinement

Mixin for WorkflowProcessor class.
Contains methods: _refine_step3_prompts, _call_step3_refinement
NO LOGIC CHANGES - exact copy of original code
"""

from typing import Dict, List, Optional, Any

class Step3RefinementMixin:
    """Mixin class containing step 3 video prompt refinement."""

    def _refine_step3_prompts(self, step_output: Dict) -> tuple:
        """Refine specific video prompts in step3 with user feedback.

        Args:
            step_output: The current step3 output data

        Returns:
            Tuple of (success: bool, refined_types: list) where refined_types contains the prompt types that were refined
        """
        final_output = step_output.get('final_output', {})
        current_motion = final_output.get('motion_2_0', {})
        current_midjourney = final_output.get('midjourney_animate', {})

        if not current_motion and not current_midjourney:
            self.logger.error("No video prompts found to refine")
            return (False, [])

        # Display current prompts
        self.logger.info("\n" + "="*80)
        self.logger.info("SELECT VIDEO PROMPTS TO REFINE")
        self.logger.info("="*80)

        available_types = []
        if current_motion:
            self.logger.info("\n1. MOTION 2.0 prompts")
            for key, value in current_motion.items():
                self.logger.info(f"   {key}: {len(value)} chars")
            available_types.append('motion_2_0')

        if current_midjourney:
            self.logger.info("\n2. MIDJOURNEY ANIMATE prompts")
            for key, value in current_midjourney.items():
                self.logger.info(f"   {key}: {len(value)} chars")
            available_types.append('midjourney_animate')

        # Get selection (loop until valid input)
        selected_types = None
        while selected_types is None:
            self.logger.info("\n" + "-"*80)
            selection_input = input("Enter numbers to refine (e.g., '1,2' or '1 2' or 'all'), or 'c' to cancel: ").strip().lower()

            if selection_input == 'c':
                return (False, [])

            if selection_input == 'all':
                selected_types = available_types.copy()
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
                        if idx < 1 or idx > len(available_types):
                            self.logger.error(f"Invalid index: {idx}. Must be between 1 and {len(available_types)}")
                            valid = False
                            break

                    if not valid:
                        continue

                    selected_types = [available_types[idx - 1] for idx in indices]
                except ValueError:
                    self.logger.error("Invalid input format. Please enter numbers separated by commas or spaces (e.g., '1,2' or '1 2')")
                    selected_types = None

        # Display selected prompt types
        self.logger.info(f"\n{'='*80}")
        self.logger.info("SELECTED PROMPT TYPES TO REFINE:")
        self.logger.info(f"{'='*80}")
        for ptype in selected_types:
            if ptype == 'motion_2_0':
                self.logger.info("\nMOTION 2.0 PROMPTS:")
                for key, value in current_motion.items():
                    self.logger.info(f"  {key}: {value[:150]}...")
            elif ptype == 'midjourney_animate':
                self.logger.info("\nMIDJOURNEY ANIMATE PROMPTS:")
                for key, value in current_midjourney.items():
                    self.logger.info(f"  {key}: {value[:150]}...")

        # Get single feedback for all selected prompts
        self.logger.info(f"\n{'─'*80}")
        feedback = self._get_multiline_input("\nWhat changes do you want for these prompts? (Press Enter on empty line to cancel)").strip()

        if not feedback:
            self.logger.info("\nNo feedback provided, cancelling refinement")
            return (False, [])

        # Build refinement requests
        refinement_requests = {}
        for ptype in selected_types:
            refinement_requests[ptype] = feedback

        # Load refinement history (if exists)
        refinement_history = step_output.get('refinement_history', [])

        # Build refinement prompt with full history
        self.logger.info(f"\n{'='*80}")
        self.logger.info("🔄 GENERATING REFINED VIDEO PROMPTS...")
        self.logger.info(f"{'='*80}\n")

        # Call API with refinement context
        refined_prompts = self._call_step3_refinement(
            current_motion=current_motion,
            current_midjourney=current_midjourney,
            refinement_requests=refinement_requests,
            refinement_history=refinement_history
        )

        if not refined_prompts:
            self.logger.error("Failed to generate refined prompts")
            return (False, [])

        # Update ONLY the prompts that were requested for refinement
        updated_motion = current_motion.copy()
        updated_midjourney = current_midjourney.copy()

        if 'motion_2_0' in refinement_requests and 'motion_2_0' in refined_prompts:
            updated_motion = refined_prompts['motion_2_0']
        if 'midjourney_animate' in refinement_requests and 'midjourney_animate' in refined_prompts:
            updated_midjourney = refined_prompts['midjourney_animate']

        # Store this refinement iteration in history
        history_entry = {
            'iteration': len(refinement_history) + 1,
            'timestamp': datetime.now().isoformat(),
            'refinement_requests': refinement_requests,
            'previous_prompts': {
                ptype: current_motion if ptype == 'motion_2_0' else current_midjourney
                for ptype in refinement_requests.keys()
            },
            'refined_prompts': refined_prompts
        }
        refinement_history.append(history_entry)

        # Update step output
        if updated_motion:
            final_output['motion_2_0'] = updated_motion
        if updated_midjourney:
            final_output['midjourney_animate'] = updated_midjourney
        step_output['final_output'] = final_output
        step_output['refinement_history'] = refinement_history

        # Save updated output
        output_file = os.path.join(self.ws_folder, "step_step3_output.json")
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(step_output, f, indent=2, ensure_ascii=False)

        # Clear cache so next load gets updated data
        if 'step3' in self.step_outputs_cache:
            del self.step_outputs_cache['step3']

        return (True, selected_types)


    def _call_step3_refinement(self, current_motion: Dict, current_midjourney: Dict, refinement_requests: Dict, refinement_history: list) -> Dict:
        """Call API to refine specific video prompts with full history context.

        Args:
            current_motion: Current Motion 2.0 prompts
            current_midjourney: Current Midjourney Animate prompts
            refinement_requests: Dict of {prompt_type: feedback}
            refinement_history: List of previous refinement iterations

        Returns:
            Dict with refined prompts for requested types
        """
        # Build comprehensive refinement prompt
        system_message = "You are an AI that refines video generation prompts based on user feedback. You will see the full history of changes and must generate improved prompts that incorporate the requested modifications."

        # Build user message with full context
        prompt = "# TASK: Refine Video Generation Prompts\n\n"

        # Include refinement history if it exists
        if refinement_history:
            prompt += "## REFINEMENT HISTORY\n"
            prompt += "Previous iterations and changes:\n\n"
            for entry in refinement_history:
                prompt += f"### Iteration {entry['iteration']} ({entry['timestamp']})\n"
                for ptype, feedback in entry['refinement_requests'].items():
                    prompt += f"\n**{ptype}** - Feedback: {feedback}\n"
                    if ptype in entry['previous_prompts']:
                        prev_prompts = entry['previous_prompts'][ptype]
                        prompt += f"Previous prompts (sample): {str(prev_prompts)[:200]}...\n"
                    if ptype in entry['refined_prompts']:
                        refined = entry['refined_prompts'][ptype]
                        prompt += f"Refined prompts (sample): {str(refined)[:200]}...\n"
            prompt += "\n" + "="*80 + "\n\n"

        # Current prompts
        prompt += "## CURRENT PROMPTS\n\n"
        if current_motion:
            prompt += "**MOTION 2.0**:\n"
            for key, value in current_motion.items():
                prompt += f"  {key}: {value}\n"
            prompt += "\n"
        if current_midjourney:
            prompt += "**MIDJOURNEY ANIMATE**:\n"
            for key, value in current_midjourney.items():
                prompt += f"  {key}: {value}\n"
            prompt += "\n"

        # Refinement requests for this iteration
        prompt += "## REQUESTED CHANGES\n\n"
        for ptype, feedback in refinement_requests.items():
            prompt += f"**{ptype}**:\n"
            prompt += f"Feedback: {feedback}\n"
            if ptype == 'motion_2_0' and current_motion:
                prompt += f"Current prompts: {current_motion}\n"
            elif ptype == 'midjourney_animate' and current_midjourney:
                prompt += f"Current prompts: {current_midjourney}\n"
            prompt += "\n"

        prompt += "## INSTRUCTIONS\n\n"
        prompt += "For each requested change above, generate refined prompts that:\n"
        prompt += "1. Incorporate the specific feedback provided\n"
        prompt += "2. Maintain consistency with the overall scene concept\n"
        prompt += "3. Preserve any positive aspects from the current version\n"
        prompt += "4. Take into account the full history of changes to avoid repeating past mistakes\n"

        # Add character limit instruction if any prompt types have limits
        try:
            step3 = next((s for s in self.workflow['steps'] if s['step_id'] == 'step3'), None)
            if step3 and 'execution' in step3 and len(step3['execution']) > 2:
                ps = step3['execution'][2].get('prompt_structure', {})
                limit_notes = []
                if 'motion_2_0' in refinement_requests:
                    motion_limits = ps.get('motion_2_0', {}).get('max_length', {})
                    if motion_limits:
                        fields = list(motion_limits.keys())
                        if fields and all(motion_limits[f] == motion_limits[fields[0]] for f in fields):
                            limit_notes.append(f"MOTION 2.0: all fields must NOT exceed {motion_limits[fields[0]]} characters")
                        else:
                            for field, limit in motion_limits.items():
                                limit_notes.append(f"MOTION 2.0 {field}: {limit} characters")
                if limit_notes:
                    prompt += "5. **CRITICAL CHARACTER LIMITS**:\n"
                    for note in limit_notes:
                        prompt += f"   • {note}\n"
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

        prompt += "Return a JSON object with the refined prompts. Use this exact structure:\n"
        prompt += "{\n"
        if 'motion_2_0' in refinement_requests:
            prompt += '  "motion_2_0": {\n'
            if current_motion:
                for key in current_motion.keys():
                    prompt += f'    "{key}": "refined prompt here",\n'
            prompt += '  },\n'
        if 'midjourney_animate' in refinement_requests:
            prompt += '  "midjourney_animate": {\n'
            if current_midjourney:
                for key in current_midjourney.keys():
                    prompt += f'    "{key}": "refined prompt here",\n'
            prompt += '  }\n'
        prompt += "}"

        # Build response format schema with maxLength constraints from workflow
        schema_properties = {}
        schema_required = []

        try:
            step3 = next((s for s in self.workflow['steps'] if s['step_id'] == 'step3'), None)
            ps = step3['execution'][2].get('prompt_structure', {}) if step3 and len(step3['execution']) > 2 else {}
        except:
            ps = {}

        if 'motion_2_0' in refinement_requests:
            # Load max_length for motion_2_0 fields
            motion_limits = ps.get('motion_2_0', {}).get('max_length', {})
            motion_props = {}
            for field in ["detailed_technical", "detailed_without_technical", "simplified_cinematic", "negative_prompt"]:
                max_len = motion_limits.get(field) if motion_limits else None
                if max_len:
                    motion_props[field] = {"type": "string", "maxLength": max_len}
                else:
                    motion_props[field] = {"type": "string"}

            schema_properties['motion_2_0'] = {
                "type": "object",
                "properties": motion_props,
                "required": ["detailed_technical", "detailed_without_technical", "simplified_cinematic", "negative_prompt"],
                "additionalProperties": False
            }
            schema_required.append('motion_2_0')

        if 'midjourney_animate' in refinement_requests:
            # Midjourney typically has no length limits
            schema_properties['midjourney_animate'] = {
                "type": "object",
                "properties": {
                    "cinematic_description": {"type": "string"},
                    "structured_template": {"type": "string"}
                },
                "required": ["cinematic_description", "structured_template"],
                "additionalProperties": False
            }
            schema_required.append('midjourney_animate')

        response_format = {
            "type": "json_schema",
            "json_schema": {
                "name": "video_prompts_refinement",
                "strict": True,
                "schema": {
                    "type": "object",
                    "properties": schema_properties,
                    "required": schema_required,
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
            for ptype in refinement_requests.keys():
                if ptype not in response:
                    self.logger.warning(f"Refined prompts missing for {ptype}")

            return response

        except Exception as e:
            self.logger.error(f"Error during refinement API call: {e}")
            return {}


