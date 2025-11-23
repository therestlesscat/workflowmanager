"""
Step 3: Video Prompt Generation (REFACTORED)

Analyzes generated images and creates video prompts for Motion 2.0 and Midjourney Animate
with support for refinement and history tracking.

REFACTORED to use core modules:
- PromptEngine for prompt construction
- APIExecutor for API calls and schema building
- SelectionHelper for user selections
- DisplayFormatter for output formatting
- RefinementMixin for refinement workflow

Original: workflow_processor.py:1235-1573, 2621-2757
"""

from typing import Dict, List, Optional, Tuple
import os
import json
from datetime import datetime
from .base_step import BaseStep
from core.prompt_engine import PromptEngine
from core.api_executor import APIExecutor
from core.selection_helper import SelectionHelper
from core.display_formatter import DisplayFormatter
from core.refinement_mixin import RefinementMixin
from utils.json_utils import encode_image_to_base64


class Step3(BaseStep):
    """Step 3: Video Prompt Generation with refinement support."""

    def __init__(self, *args, ask_for_refinement: bool = False, **kwargs):
        """
        Initialize Step3.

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
        Execute Step 3: Generate video prompts.

        Returns:
            bool: True if step completed successfully
        """
        self.display.print_header("STEP 3: VIDEO PROMPT GENERATION")

        # Execute each sub-step in order
        for exec_idx, execution in enumerate(self.step_config['execution']):
            exec_type = execution.get('type')

            if exec_type == 'file_input':
                # Get image path from user
                self._get_image_path(execution)

            elif exec_type == 'prompt_execution':
                # Execute image analysis or video prompt generation
                self._execute_prompt(execution, exec_idx)

        return True

    # Copied from workflow_processor.py:2460-2504
    def _get_image_path(self, execution: Dict) -> None:
        """Get image file path from user."""
        file_input_params = execution.get('file_input_parameters', {})
        for param_key, param_config in file_input_params.items():
            label = param_config.get('label', param_key)
            description = param_config.get('description', '')
            default_dir = param_config.get('default_directory', '.')

            self.logger.info(f"\n{label}:")
            if description:
                self.logger.info(f"{description}")

            while True:
                file_path = input(f"Enter file path: ").strip()

                # Check if it's just a filename (no path separators)
                if '/' not in file_path and '\\' not in file_path:
                    # Assume it's in the project folder
                    if default_dir == '.':
                        # Use the project folder
                        full_path = os.path.join(self.project_folder, file_path)
                    else:
                        # Use the specified default directory (relative to project folder)
                        full_path = os.path.join(self.project_folder, default_dir, file_path)
                else:
                    # Absolute or relative path with directory separators
                    full_path = file_path
                    # If relative, make it relative to project folder
                    if not os.path.isabs(full_path):
                        full_path = os.path.join(self.project_folder, full_path)

                if os.path.exists(full_path):
                    # Store with user_selected_ prefix to match workflow dynamic_input mapping
                    self.user_inputs[f"user_selected_{param_key}"] = full_path
                    self.logger.info(f"✓ File selected: {full_path}")
                    break
                else:
                    self.logger.error(f"File not found: {full_path}")

    # Refactored using PromptEngine and APIExecutor
    # Copied from workflow_processor.py:1272-1393
    def _execute_prompt(self, execution: Dict, exec_idx: int) -> None:
        """Execute a prompt (image analysis or video prompt generation)."""
        goal = execution.get('goal', '')
        self.logger.info(f"\n{goal}")

        # Build prompt using PromptEngine
        prompt = self.prompt_engine.build_prompt(execution, current_step_id=self.step_id)

        # Check for image input
        prompt_structure = execution.get('prompt_structure', {})
        image_input_key = prompt_structure.get('image_input')

        # Prepare image if needed
        include_image = None
        if image_input_key:
            image_path = self._resolve_image_path(image_input_key, execution)
            base64_str, image_format = encode_image_to_base64(image_path)
            include_image = (base64_str, image_format)

        # Build response format schema
        response_format = self._get_response_format_schema(execution)

        # Execute API call using APIExecutor
        system_message = "You are an AI that helps generate creative content based on user selections. Always respond with valid JSON format."

        content = self.api_executor.execute(
            prompt=prompt,
            system_message=system_message,
            response_format=response_format,
            include_image=include_image
        )

        # Store in user_inputs
        self.user_inputs['api_response'] = content

        # Store in execution array
        if 'execution' not in self.user_inputs:
            self.user_inputs['execution'] = []
        while len(self.user_inputs['execution']) <= exec_idx:
            self.user_inputs['execution'].append(None)
        self.user_inputs['execution'][exec_idx] = content

        # If this is the final execution (video prompts), display and offer refinement
        if exec_idx == 2 and 'motion_2_0' in content:
            # Display using DisplayFormatter
            self.display.print_video_prompts(
                motion_2_0=content.get('motion_2_0'),
                midjourney_animate=content.get('midjourney_animate')
            )

            # Save output
            step_output = self.construct_step_output()
            self.save_step_output(step_output, clear_cache=True)

            # Offer refinement
            if self.ask_for_refinement:
                while True:
                    if not self.selection.confirm_action("Would you like to refine any video prompts?", default_yes=False):
                        break

                    step_output = self.load_step_output('step3')
                    success, refined_types = self._refine_prompts(step_output)
                    if success:
                        self.display.print_success("Video prompts updated successfully!")
                        # Reload and display only refined prompts
                        updated_output = self.load_step_output('step3')
                        self._display_refined_prompts(updated_output, refined_types)
                    else:
                        break

    # Copied from workflow_processor.py:1274-1300
    def _resolve_image_path(self, image_input_key: str, execution: Dict) -> str:
        """Resolve image path from template variable."""
        image_path_template = image_input_key.strip('{}')

        # Check dynamic_input mapping
        dynamic_input = execution.get('dynamic_input', {})
        if image_path_template in dynamic_input:
            mapped_value = dynamic_input[image_path_template]
            if isinstance(mapped_value, dict) and '$ref' in mapped_value:
                image_path = self.resolve_reference(mapped_value, current_step_id=self.step_id)
            elif isinstance(mapped_value, str):
                mapped_key = mapped_value.strip('{}')
                image_path = self.user_inputs.get(mapped_key)
            else:
                image_path = self.user_inputs.get(image_path_template)
        else:
            image_path = self.user_inputs.get(image_path_template)

        if not image_path:
            raise ValueError(f"Image path not found for key: {image_path_template}")

        return image_path

    # Simplified using APIExecutor schema building helpers
    # Copied from workflow_processor.py:1320-1370
    def _get_response_format_schema(self, execution: Dict) -> Optional[Dict]:
        """Get response format schema for structured output."""
        prompt_structure = execution.get('prompt_structure', {})
        output_format = prompt_structure.get('output_format')

        if not output_format:
            return None

        # For video prompts (execution[2])
        if 'motion_2_0' in output_format:
            return self._build_video_prompts_schema()

        # For image analysis (execution[1]) - simple schema
        return self.api_executor.build_simple_schema(
            schema_name="response",
            properties={key: {"type": value_type} for key, value_type in output_format.items()},
            required=list(output_format.keys())
        )

    def _build_video_prompts_schema(self) -> Dict:
        """Build schema for video prompts with maxLength constraints."""
        # Load max_length from workflow
        try:
            step3_config = next((s for s in self.workflow['steps'] if s['step_id'] == 'step3'), None)
            ps = step3_config['execution'][2].get('prompt_structure', {}) if step3_config else {}
            motion_limits = ps.get('motion_2_0', {}).get('max_length', {})
        except:
            motion_limits = {}

        # Build motion_2_0 properties
        motion_props = {}
        for field in ["detailed_technical", "detailed_without_technical", "simplified_cinematic", "negative_prompt"]:
            max_len = motion_limits.get(field)
            if max_len:
                motion_props[field] = {"type": "string", "maxLength": max_len}
            else:
                motion_props[field] = {"type": "string"}

        # Use APIExecutor.build_nested_schema
        return self.api_executor.build_nested_schema(
            schema_name="video_prompts_response",
            root_properties={
                "motion_2_0": {
                    "type": "object",
                    "properties": motion_props,
                    "required": list(motion_props.keys()),
                    "additionalProperties": False
                },
                "midjourney_animate": {
                    "type": "object",
                    "properties": {
                        "cinematic_description": {"type": "string"},
                        "structured_template": {"type": "string"}
                    },
                    "required": ["cinematic_description", "structured_template"],
                    "additionalProperties": False
                }
            },
            root_required=["motion_2_0", "midjourney_animate"]
        )

    def _display_refined_prompts(self, step_output: Dict, refined_types: List[str]) -> None:
        """Display only the refined prompts."""
        motion = step_output.get('final_output', {}).get('motion_2_0', {})
        midjourney = step_output.get('final_output', {}).get('midjourney_animate', {})

        # Use DisplayFormatter for video prompts, but only show refined ones
        if 'motion_2_0' in refined_types and motion:
            self.display.print_video_prompts(motion_2_0=motion, midjourney_animate=None)

        if 'midjourney_animate' in refined_types and midjourney:
            self.display.print_video_prompts(motion_2_0=None, midjourney_animate=midjourney)

    # Heavily refactored using RefinementMixin
    # Original: workflow_processor.py:1235-1393, 2621-2757
    def _refine_prompts(self, step_output: Dict) -> Tuple[bool, List[str]]:
        """
        Refine specific video prompts with user feedback.

        Returns:
            Tuple of (success, refined_types)
        """
        final_output = step_output.get('final_output', {})
        current_motion = final_output.get('motion_2_0', {})
        current_midjourney = final_output.get('midjourney_animate', {})

        if not current_motion and not current_midjourney:
            self.display.print_error("No video prompts found to refine")
            return (False, [])

        # Build available prompt types
        available_types = []
        display_data = {}

        if current_motion:
            available_types.append('motion_2_0')
            display_data['motion_2_0'] = current_motion

        if current_midjourney:
            available_types.append('midjourney_animate')
            display_data['midjourney_animate'] = current_midjourney

        # Display current prompts
        self.display.print_header("CURRENT VIDEO PROMPTS")
        for ptype in available_types:
            if ptype == 'motion_2_0':
                self.display.print_section("📹 MOTION 2.0 PROMPTS")
                for key, value in current_motion.items():
                    self.logger.info(f"\n{key.replace('_', ' ').title()} ({len(value)} characters):")
                    self.logger.info(f"{'─'*80}")
                    self.logger.info(value[:200] + "..." if len(value) > 200 else value)
            elif ptype == 'midjourney_animate':
                self.display.print_section("🎬 MIDJOURNEY ANIMATE PROMPTS")
                for key, value in current_midjourney.items():
                    self.logger.info(f"\n{key.replace('_', ' ').title()} ({len(value)} characters):")
                    self.logger.info(f"{'─'*80}")
                    self.logger.info(value[:200] + "..." if len(value) > 200 else value)

        # Select which prompt types to refine using SelectionHelper
        self.logger.info("\n" + "="*80)
        self.logger.info("SELECT VIDEO PROMPT TYPES TO REFINE")
        self.logger.info("="*80 + "\n")

        type_display_names = {
            'motion_2_0': 'MOTION 2.0 prompts',
            'midjourney_animate': 'MIDJOURNEY ANIMATE prompts'
        }

        for idx, ptype in enumerate(available_types, 1):
            self.logger.info(f"{idx}. {type_display_names[ptype]}")

        selected_indices = self.selection.select_indices_from_range(
            max_index=len(available_types),
            prompt_text="Enter numbers of prompt types to refine",
            allow_all=True
        )

        if selected_indices is None:
            return (False, [])

        selected_types = [available_types[i] for i in selected_indices]

        # Collect feedback
        self.display.print_header("PROVIDE REFINEMENT FEEDBACK")
        self.logger.info("Provide feedback for the selected video prompts.")
        self.logger.info("Press Enter on an empty line to finish.\n")

        feedback_lines = []
        while True:
            line = input()
            if line.strip() == '':
                break
            feedback_lines.append(line)

        feedback = '\n'.join(feedback_lines).strip()

        if not feedback:
            self.logger.warning("No feedback provided. Skipping refinement.")
            return (False, [])

        # Build refinement data for API call
        # We need to handle two separate structures: motion_2_0 and midjourney_animate
        current_data = {}
        for ptype in selected_types:
            if ptype == 'motion_2_0':
                for key, value in current_motion.items():
                    current_data[f"motion_2_0.{key}"] = value
            elif ptype == 'midjourney_animate':
                for key, value in current_midjourney.items():
                    current_data[f"midjourney_animate.{key}"] = value

        # Build refinement requests
        refinement_requests = {key: feedback for key in current_data.keys()}

        # Get refinement history
        refinement_history = self.refinement.get_refinement_history(step_output)

        # Get character limits
        character_limits = self._extract_character_limits(selected_types)

        # Build response format
        response_format = self._build_refinement_response_format(selected_types, character_limits)

        # Build refinement prompt using PromptEngine
        self.logger.info("\n🤖 Generating refined video prompts based on your feedback...")

        refinement_prompt = self.prompt_engine.build_refinement_prompt(
            current_data=current_data,
            refinement_requests=refinement_requests,
            refinement_history=refinement_history,
            task_description="Video Generation Prompts",
            character_limits=character_limits
        )

        # Call API using APIExecutor
        system_message = "You are an AI that refines video generation prompts based on user feedback. You will see the full history of changes and must generate improved prompts that incorporate the requested modifications."

        try:
            response = self.api_executor.execute(
                prompt=refinement_prompt,
                system_message=system_message,
                response_format=response_format
            )
        except Exception as e:
            self.logger.error(f"Failed to refine: {e}")
            return (False, [])

        # Extract refined prompts from response
        updated_motion = current_motion.copy()
        updated_midjourney = current_midjourney.copy()

        if 'motion_2_0' in selected_types and 'motion_2_0' in response:
            updated_motion = response['motion_2_0']
        if 'midjourney_animate' in selected_types and 'midjourney_animate' in response:
            updated_midjourney = response['midjourney_animate']

        # Create history entry
        history_entry = {
            'timestamp': datetime.now().isoformat(),
            'iteration': len(refinement_history) + 1,
            'refined_types': selected_types,
            'feedback': feedback,
            'previous_prompts': {
                ptype: current_motion if ptype == 'motion_2_0' else current_midjourney
                for ptype in selected_types
            },
            'new_prompts': {
                ptype: updated_motion if ptype == 'motion_2_0' else updated_midjourney
                for ptype in selected_types
            }
        }

        # Update step output
        if updated_motion:
            final_output['motion_2_0'] = updated_motion
        if updated_midjourney:
            final_output['midjourney_animate'] = updated_midjourney
        step_output['final_output'] = final_output

        # Add history entry
        self.refinement.add_history_entry(step_output, history_entry)

        # Save updated output
        output_file = os.path.join(self.ws_folder, "step_step3_output.json")
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(step_output, f, indent=2, ensure_ascii=False)

        # Clear cache
        if 'step3' in self.step_outputs_cache:
            del self.step_outputs_cache['step3']

        return (True, selected_types)

    def _extract_character_limits(self, selected_types: List[str]) -> Dict[str, int]:
        """Extract character limits for selected prompt types."""
        limits = {}
        try:
            step3_config = next((s for s in self.workflow['steps'] if s['step_id'] == 'step3'), None)
            if step3_config:
                ps = step3_config['execution'][2].get('prompt_structure', {})
                if 'motion_2_0' in selected_types:
                    motion_limits = ps.get('motion_2_0', {}).get('max_length', {})
                    for field, max_len in motion_limits.items():
                        limits[f"motion_2_0.{field}"] = max_len
        except:
            pass
        return limits

    def _build_refinement_response_format(
        self,
        selected_types: List[str],
        character_limits: Dict[str, int]
    ) -> Dict:
        """Build response format for refinement API call."""
        schema_properties = {}
        schema_required = []

        if 'motion_2_0' in selected_types:
            motion_props = {}
            for field in ["detailed_technical", "detailed_without_technical", "simplified_cinematic", "negative_prompt"]:
                key = f"motion_2_0.{field}"
                if key in character_limits:
                    motion_props[field] = {"type": "string", "maxLength": character_limits[key]}
                else:
                    motion_props[field] = {"type": "string"}

            schema_properties['motion_2_0'] = {
                "type": "object",
                "properties": motion_props,
                "required": list(motion_props.keys()),
                "additionalProperties": False
            }
            schema_required.append('motion_2_0')

        if 'midjourney_animate' in selected_types:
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

        return self.api_executor.build_simple_schema(
            schema_name="video_prompts_refinement",
            properties=schema_properties,
            required=schema_required
        )
