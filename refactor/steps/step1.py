"""
Step 1: User Selections (REFACTORED)

Handles aesthetic concept selection, idea selection, and user input collection.

REFACTORED to use core modules:
- SelectionHelper for user selections
- DisplayFormatter for output formatting

Original: workflow_processor.py:4141-4279
"""

from typing import Dict, List, Optional
import json
import os
from tabulate import tabulate
from .base_step import BaseStep
from core.selection_helper import SelectionHelper
from core.display_formatter import DisplayFormatter


class Step1(BaseStep):
    """Step 1: User Selections for aesthetic, idea, and other inputs."""

    def __init__(self, *args, **kwargs):
        """Initialize Step1."""
        super().__init__(*args, **kwargs)

        # Initialize core modules
        self.selection = SelectionHelper(logger=self.logger)
        self.display = DisplayFormatter(logger=self.logger)

    def execute(self) -> bool:
        """
        Execute Step 1: Collect user selections.

        Returns:
            bool: True if step completed successfully
        """
        self.display.print_header("STEP 1: USER SELECTIONS")

        # Execute each execution block in order
        for execution in self.step_config['execution']:
            exec_type = execution.get('type')

            if exec_type == 'user_selection':
                self._handle_user_selection(execution)
            elif exec_type == 'user_input':
                self._handle_user_input(execution)
            elif exec_type == 'prompt_execution':
                # Handle API-based prompt execution (aesthetic concepts, scene summary)
                self._handle_prompt_execution(execution)

            # Save progress incrementally after each execution block
            # Skip validation for incremental saves (final validation happens at end)
            try:
                self.logger.info(f"\n💾 Attempting incremental save after execution block: {exec_type}")
                self.logger.info(f"   Current user_inputs keys: {list(self.user_inputs.keys())}")

                step_output = self.construct_step_output(skip_validation=True)

                # Show what's in the output before saving
                if 'final_output' in step_output:
                    self.logger.info(f"   Output will contain keys: {list(step_output['final_output'].keys())}")

                self.save_step_output(step_output, clear_cache=False)
                self.logger.info(f"✓ Progress saved successfully")
            except Exception as e:
                # Don't fail the whole step if incremental save fails
                self.logger.warning(f"⚠️  Could not save incremental progress: {e}")
                import traceback
                self.logger.debug(traceback.format_exc())

        # Debug: Log what's in user_inputs before constructing output
        self.logger.debug("\n=== DEBUG: user_inputs before construct_step_output ===")
        for key in sorted(self.user_inputs.keys()):
            value = self.user_inputs[key]
            value_repr = repr(value)[:200] if not isinstance(value, dict) else f"<dict with {len(value)} keys>"
            self.logger.debug(f"  {key}: {value_repr}")

        # Check for the specific keys needed by output_mapping
        required_keys = ['user_selected_tone_selection', 'user_selected_theme_selection',
                        'user_selected_clarifiers', 'duration', 'selected_idea', 'scene_summary']
        self.logger.info("\n=== Checking required keys for output_mapping ===")
        for key in required_keys:
            if key in self.user_inputs:
                self.logger.info(f"  ✓ {key}: present")
            else:
                self.logger.error(f"  ✗ {key}: MISSING")

        # Save step output
        step_output = self.construct_step_output()
        self.save_step_output(step_output, clear_cache=True)

        # Display Step 1 summary
        self._display_step1_summary(step_output)

        # Ask user to continue to next step
        self.logger.info("\n" + "="*80)
        while True:
            ready = input("Press Enter to continue to Step 2, or 'q' to quit: ").strip().lower()
            if ready == 'q':
                self.logger.info("\n👋 Exiting workflow...")
                import sys
                sys.exit(0)
            elif ready == '':
                break
            else:
                self.logger.warning("Please press Enter to continue or 'q' to quit")

        return True

    def _display_step1_summary(self, step_output: dict):
        """Display summary of Step 1 selections and scene plan."""
        if not step_output or 'final_output' not in step_output:
            return

        final_output = step_output['final_output']
        user_inputs = final_output.get('user_inputs', {})
        selected_idea = final_output.get('selected_idea', {})
        scene_summary = final_output.get('scene_summary', {})

        self.logger.info("\n" + "="*80)
        self.logger.info("📋 STEP 1 SUMMARY")
        self.logger.info("="*80)

        # User selections
        self.logger.info("\n📌 User Selections:")

        # Extract duration value if it's a dict
        duration_value = user_inputs.get('duration', 'N/A')
        if isinstance(duration_value, dict):
            duration_value = duration_value.get('value', 'N/A')

        self.logger.info(f"   Duration: {duration_value}s")
        self.logger.info(f"   Tone: {user_inputs.get('tone_selection', 'N/A')}")
        self.logger.info(f"   Theme: {user_inputs.get('theme_selection', 'N/A')}")

        # Selected idea
        if selected_idea:
            self.logger.info(f"\n🎯 Selected Concept:")
            # Use correct field names: aesthetic_title and idea_title
            aesthetic_title = selected_idea.get('aesthetic_title', 'N/A')
            idea_title = selected_idea.get('idea_title', selected_idea.get('title', 'N/A'))
            idea_visual = selected_idea.get('idea', {}).get('visual_description', '') if isinstance(selected_idea.get('idea'), dict) else ''

            self.logger.info(f"   {aesthetic_title}: {idea_title}")
            if idea_visual:
                # Show first 100 chars of visual description
                visual_preview = idea_visual[:100] + ('...' if len(idea_visual) > 100 else '')
                self.logger.info(f"   {visual_preview}")

        # Scene summary
        if scene_summary:
            visual_scene = scene_summary.get('visual_scene_plan', {})
            animation_plan = scene_summary.get('animation_plan', [])

            if visual_scene:
                self.logger.info(f"\n🎬 Visual Scene Plan:")
                self.logger.info(f"   Environment: {visual_scene.get('environment_type', 'N/A')}")
                self.logger.info(f"   Camera: {visual_scene.get('camera_framing', 'N/A')}")
                self.logger.info(f"   Lighting: {visual_scene.get('light_direction', 'N/A')}")
                self.logger.info(f"   Color Tone: {visual_scene.get('emotional_color_tone', 'N/A')}")
                self.logger.info(f"   Placement: {visual_scene.get('object_placement', 'N/A')}")
                self.logger.info(f"   Contrast: {visual_scene.get('visual_contrast', 'N/A')}")

            if animation_plan:
                self.logger.info(f"\n✨ Animation Plan ({len(animation_plan)} layers):")
                for layer in animation_plan[:4]:  # Show first 4 layers
                    layer_num = layer.get('layer', '?')
                    element = layer.get('element', 'N/A')
                    motion = layer.get('motion', 'N/A')
                    speed = layer.get('speed', 'N/A')
                    self.logger.info(f"   Layer {layer_num}: {element} - {motion} ({speed})")

        self.logger.info("\n" + "="*80)

    # Refactored using SelectionHelper and DisplayFormatter
    # Copied from workflow_processor.py:4141-4239
    def _handle_user_selection(self, execution: Dict) -> None:
        """Handle user selection from a list of options."""
        goal = execution.get('goal', '')
        self.logger.info(f"\n{goal}")

        selection_params = execution.get('user_selection_parameters', {})

        for param_key, param_config in selection_params.items():
            label = param_config.get('label', param_key)
            file_path = param_config.get('file_path', '')

            # Load options from file
            full_path = os.path.join(os.path.dirname(self.workflow.get('_file_path', '')), file_path)
            if not os.path.exists(full_path):
                # Try relative to ws_folder
                full_path = os.path.join(self.ws_folder, file_path)

            if not os.path.exists(full_path):
                self.display.print_error(f"Selection file not found: {file_path}")
                raise ValueError(f"Cannot find selection file: {file_path}")

            with open(full_path, 'r', encoding='utf-8') as f:
                options = json.load(f)

            if param_config.get('display_as_list', False):
                # Check if these are aesthetic concepts (special handling)
                is_aesthetic_concepts = (len(options) > 0 and
                                       'aesthetic_title' in options[0] and
                                       'ideas' in options[0])

                if is_aesthetic_concepts:
                    # Special display for aesthetic concepts with nested ideas
                    selected_option = self._select_aesthetic_concept_and_idea(options, label)
                else:
                    # Regular selection using SelectionHelper
                    display_fields = param_config.get('display_fields', ['title'])

                    # Create display function for formatting
                    def format_display(option, idx):
                        return self._format_option_display(option, display_fields)

                    selected_option = self.selection.select_single_from_list(
                        items=options,
                        prompt_text="Enter number",
                        display_fn=format_display,
                        header=f"{label}:\n{'─' * 80}"
                    )

                if selected_option:
                    # Store in three places (like original script)
                    self.user_inputs[param_key] = selected_option

                    # Store in nested user_inputs structure for contract
                    self.user_inputs['user_inputs'] = self.user_inputs.get('user_inputs', {})
                    self.user_inputs['user_inputs'][param_key] = selected_option

                    # Store with user_selected_ prefix for prompt template usage
                    storage_key = f"user_selected_{param_key}"
                    self.user_inputs[storage_key] = selected_option

                    if not is_aesthetic_concepts:
                        display_fields = param_config.get('display_fields', ['title'])
                        self.display.print_success(f"Selected: {self._format_option_display(selected_option, display_fields)}")
            else:
                # Just load all options (no selection needed)
                self.user_inputs[param_key] = options

    def _format_option_display(self, option: Dict, display_fields: List[str]) -> str:
        """Format an option for display."""
        # Check if this is an aesthetic concept with nested ideas
        if 'aesthetic_title' in option and 'ideas' in option:
            return self._format_aesthetic_concept(option)

        # Regular display
        parts = []
        for field in display_fields:
            if field in option:
                value = option[field]
                if isinstance(value, str):
                    parts.append(value)
                elif isinstance(value, (list, dict)):
                    parts.append(str(value)[:100])
        return " - ".join(parts)

    def _select_aesthetic_concept_and_idea(self, concepts: List[Dict], label: str) -> Optional[Dict]:
        """
        Display aesthetic concepts with nested ideas and handle selection.
        Returns the selected idea with aesthetic context, or None to regenerate.
        """
        self.logger.info(f"\n{'='*80}")
        self.logger.info(f" {label}")
        self.logger.info(f"{'='*80}\n")

        # Display all concepts with their ideas
        for idx, concept in enumerate(concepts, 1):
            self._display_aesthetic_concept(concept, idx)
            self.logger.info("")  # Blank line between concepts

        # Get selection
        self.logger.info("\nSelect concept and idea (format: concept.idea, e.g., 1.2)")
        self.logger.info("Or enter 'r' to regenerate with different concepts")
        while True:
            try:
                selection = input("Enter selection (e.g., 1.2), or 'r' to regenerate: ").strip().lower()

                if selection == 'r' or selection == 'c':
                    return None  # Trigger regeneration

                # Parse selection (e.g., "1.2" means concept 1, idea 2)
                parts = selection.split('.')
                if len(parts) != 2:
                    self.logger.error("Please use format: concept.idea (e.g., 1.2)")
                    continue

                concept_idx = int(parts[0])
                idea_idx = int(parts[1])

                if 1 <= concept_idx <= len(concepts):
                    concept = concepts[concept_idx - 1]
                    ideas = concept.get('ideas', [])

                    if 1 <= idea_idx <= len(ideas):
                        idea = ideas[idea_idx - 1]

                        # Build combined result
                        result = {
                            'aesthetic_title': concept.get('aesthetic_title'),
                            'aesthetic_description': concept.get('aesthetic_description'),
                            'aesthetic_emotional_summary': concept.get('aesthetic_emotional_summary'),
                            'idea': idea,
                            'idea_title': idea.get('title')
                        }

                        self.logger.info(f"\n✓ Selected: Concept {concept_idx} - Idea {idea_idx}")
                        self.logger.info(f"   {concept.get('aesthetic_title')}: {idea.get('title')}")

                        return result
                    else:
                        self.logger.error(f"Concept {concept_idx} has {len(ideas)} ideas. Please choose 1-{len(ideas)}")
                else:
                    self.logger.error(f"Please enter a concept number between 1 and {len(concepts)}")
            except ValueError:
                self.logger.error("Please enter a valid selection (e.g., 1.2)")

    def _display_aesthetic_concept(self, concept: Dict, concept_num: int) -> None:
        """Display a single aesthetic concept with its nested ideas."""
        # Concept header
        title = concept.get('aesthetic_title', f'Concept {concept_num}')
        self.logger.info(f"┌─ CONCEPT {concept_num}: {title}")
        self.logger.info("│")

        # Concept details
        if 'aesthetic_description' in concept:
            desc = concept.get('aesthetic_description', '')
            self.logger.info(f"│  Description: {desc}")

        if 'aesthetic_emotional_summary' in concept:
            summary = concept.get('aesthetic_emotional_summary', '')
            self.logger.info(f"│  Emotional Tone: {summary}")

        self.logger.info("│")

        # Nested ideas
        ideas = concept.get('ideas', [])
        if ideas:
            self.logger.info(f"│  Ideas:")
            for idx, idea in enumerate(ideas, 1):
                idea_title = idea.get('title', f'Idea {idx}')
                self.logger.info(f"│    {concept_num}.{idx}. {idea_title}")

                # Show idea details
                if 'visual_description' in idea:
                    desc = idea.get('visual_description', '')[:100]
                    self.logger.info(f"│         Visual: {desc}")

                if 'emotional_summary' in idea:
                    summary = idea.get('emotional_summary', '')[:80]
                    self.logger.info(f"│         Emotion: {summary}")

                if idx < len(ideas):
                    self.logger.info("│")

        self.logger.info("└" + "─" * 78)

    def _display_options_table(self, options: List[Dict], is_multiple: bool = False) -> None:
        """Display options in a formatted table (copied from original workflow_processor.py:2066-2073)."""
        table_data = [[i+1, opt['label'], opt.get('description', '')]
                     for i, opt in enumerate(options)]
        headers = ['#', 'Option', 'Description']
        self.logger.info(f"\n{tabulate(table_data, headers=headers, tablefmt='grid')}")
        if is_multiple:
            self.logger.info("You can select multiple options by entering numbers separated by commas or spaces (e.g., 1,3,5 or 1 3 5)")

    def _get_user_selection(self, options: List[Dict], prompt: str, is_multiple: bool = False) -> any:
        """Get user selection from displayed options (copied from original workflow_processor.py:2075-2092)."""
        while True:
            try:
                if is_multiple:
                    selections = input(f"\nSelect numbers for {prompt} (separated by commas or spaces): ")
                    # Replace commas with spaces, then split by whitespace to handle both separators
                    selections = selections.replace(',', ' ')
                    indices = [int(x.strip()) - 1 for x in selections.split() if x.strip()]
                    selected = [options[i]['label'] for i in indices]
                else:
                    selection = int(input(f"\nSelect number for {prompt}: ")) - 1
                    selected = options[selection]['label']
                return selected
            except (ValueError, IndexError):
                self.logger.error("Invalid selection. Please try again.")

    # Refactored using SelectionHelper
    # Copied from workflow_processor.py:4240-4279
    def _handle_user_input(self, execution: Dict) -> None:
        """Handle free-form user input."""
        goal = execution.get('goal', '')
        self.logger.info(f"\n{goal}")

        user_input_params = execution.get('user_input_parameters', {})

        for param_key, param_config in user_input_params.items():
            # Check if this is an array parameter (like clarifiers)
            if isinstance(param_config, list):
                # Array parameters - each element has its own options
                selections = []
                for field in param_config:
                    field_name = field.get('parameter', 'option')
                    field_options = field.get('options', [])

                    if field_options:
                        self._display_options_table(field_options, False)
                        selected = self._get_user_selection(field_options, field_name, False)
                        selections.append(selected)

                # Store in three places (like original script)
                self.user_inputs[param_key] = selections

                # Store in nested user_inputs structure for contract
                self.user_inputs['user_inputs'] = self.user_inputs.get('user_inputs', {})
                self.user_inputs['user_inputs'][param_key] = selections

                # Store with user_selected_ prefix for prompt template usage
                storage_key = f"user_selected_{param_key}"
                self.user_inputs[storage_key] = selections

                continue

            # Regular dict parameter
            label = param_config.get('label', param_key)
            description = param_config.get('description', '')
            input_type = param_config.get('type', 'text')
            options = param_config.get('options', [])

            self.logger.info(f"\n{label}:")
            if description:
                self.logger.info(f"{description}")

            if options:
                # Display options in table format (like original script)
                is_multiple = param_config.get('is_multiple', False)
                self._display_options_table(options, is_multiple)

                # Get user selection
                selected_value = self._get_user_selection(options, label, is_multiple)

                if selected_value:
                    # Store in three places (like original script does at line 2155-2167)
                    self.user_inputs[param_key] = selected_value

                    # Store in nested user_inputs structure for contract
                    self.user_inputs['user_inputs'] = self.user_inputs.get('user_inputs', {})
                    self.user_inputs['user_inputs'][param_key] = selected_value

                    # Store with user_selected_ prefix for prompt template usage
                    storage_key = f"user_selected_{param_key}"
                    self.user_inputs[storage_key] = selected_value

                    if isinstance(selected_value, list):
                        self.display.print_success(f"Selected: {', '.join(selected_value)}")
                    else:
                        self.display.print_success(f"Selected: {selected_value}")
            else:
                # Free text/number input
                if input_type == 'number':
                    # Use SelectionHelper for number input
                    numeric_value = self.selection.get_number_input(
                        prompt_text=f"Enter {label}",
                        min_value=None,
                        max_value=None
                    )
                    if numeric_value is not None:
                        # Store in three places (like original script)
                        self.user_inputs[param_key] = numeric_value
                        self.user_inputs['user_inputs'] = self.user_inputs.get('user_inputs', {})
                        self.user_inputs['user_inputs'][param_key] = numeric_value
                        self.user_inputs[f"user_selected_{param_key}"] = numeric_value
                else:
                    # Simple text input
                    value = input(f"Enter {label}: ").strip()
                    # Store in three places (like original script)
                    self.user_inputs[param_key] = value
                    self.user_inputs['user_inputs'] = self.user_inputs.get('user_inputs', {})
                    self.user_inputs['user_inputs'][param_key] = value
                    self.user_inputs[f"user_selected_{param_key}"] = value

    def _build_aesthetic_concepts_schema(self) -> Dict:
        """Build JSON schema for aesthetic concepts response."""
        return {
            "type": "json_schema",
            "json_schema": {
                "name": "aesthetic_concepts_response",
                "strict": True,
                "schema": {
                    "type": "object",
                    "properties": {
                        "aesthetic_concepts": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "aesthetic_title": {"type": "string"},
                                    "aesthetic_description": {"type": "string"},
                                    "aesthetic_emotional_summary": {"type": "string"},
                                    "ideas": {
                                        "type": "array",
                                        "items": {
                                            "type": "object",
                                            "properties": {
                                                "title": {"type": "string"},
                                                "visual_description": {"type": "string"},
                                                "emotional_summary": {"type": "string"},
                                                "camera_framing": {"type": "string"},
                                                "lighting_palette": {"type": "string"},
                                                "motion_emphasis": {"type": "string"},
                                                "loopability": {"type": "boolean"}
                                            },
                                            "required": ["title", "visual_description", "emotional_summary",
                                                       "camera_framing", "lighting_palette", "motion_emphasis", "loopability"],
                                            "additionalProperties": False
                                        }
                                    }
                                },
                                "required": ["aesthetic_title", "aesthetic_description",
                                           "aesthetic_emotional_summary", "ideas"],
                                "additionalProperties": False
                            }
                        }
                    },
                    "required": ["aesthetic_concepts"],
                    "additionalProperties": False
                }
            }
        }

    def _build_scene_summary_schema(self) -> Dict:
        """Build JSON schema for scene summary response (from workflow.json)."""
        return {
            "type": "json_schema",
            "json_schema": {
                "name": "scene_summary_response",
                "strict": True,
                "schema": {
                    "type": "object",
                    "properties": {
                        "scene_summary": {
                            "type": "object",
                            "properties": {
                                "visual_scene_plan": {
                                    "type": "object",
                                    "properties": {
                                        "environment_type": {"type": "string"},
                                        "camera_framing": {"type": "string"},
                                        "light_direction": {"type": "string"},
                                        "emotional_color_tone": {"type": "string"},
                                        "object_placement": {"type": "string"},
                                        "visual_contrast": {"type": "string"}
                                    },
                                    "required": ["environment_type", "camera_framing", "light_direction",
                                               "emotional_color_tone", "object_placement", "visual_contrast"],
                                    "additionalProperties": False
                                },
                                "animation_plan": {
                                    "type": "array",
                                    "items": {
                                        "type": "object",
                                        "properties": {
                                            "layer": {"type": "integer"},
                                            "element": {"type": "string"},
                                            "motion": {"type": "string"},
                                            "speed": {"type": "string"}
                                        },
                                        "required": ["layer", "element", "motion", "speed"],
                                        "additionalProperties": False
                                    },
                                    "minItems": 4,
                                    "maxItems": 4
                                }
                            },
                            "required": ["visual_scene_plan", "animation_plan"],
                            "additionalProperties": False
                        }
                    },
                    "required": ["scene_summary"],
                    "additionalProperties": False
                }
            }
        }

    def _handle_prompt_execution(self, execution: Dict) -> None:
        """Handle prompt execution with API calls (aesthetic concepts, scene summary)."""
        from core.prompt_engine import PromptEngine
        from core.api_executor import APIExecutor
        from utils.json_utils import parse_json_response

        goal = execution.get('goal', '')
        self.logger.info(f"\n{goal}")

        # Initialize modules
        # PromptEngine needs resolve_reference function and user_inputs
        prompt_engine = PromptEngine(
            resolve_reference_fn=self.resolve_reference,
            user_inputs=self.user_inputs
        )

        api_executor = APIExecutor(
            ai_provider=self.ai_provider,
            cancel_event=getattr(self, 'cancel_event', None)
        )

        # Check if this is a selection-based execution (aesthetic concepts)
        selection_required = execution.get('selection_required', False)

        if selection_required:
            # This is aesthetic concept generation with selection
            self._handle_aesthetic_concept_generation(execution, prompt_engine, api_executor)
        else:
            # This is scene summary expansion (no selection needed)
            self._handle_scene_summary_generation(execution, prompt_engine, api_executor)

    def _handle_aesthetic_concept_generation(self, execution: Dict, prompt_engine, api_executor) -> None:
        """Generate aesthetic concepts and get user selection."""
        max_reruns = 5
        rerun_count = 0
        previous_aesthetics = []
        rerun_feedback = None

        # Load workflow-level previous aesthetics from workflow_state if available
        workflow_state = self._load_workflow_state()
        if workflow_state and 'previous_aesthetics' in workflow_state:
            previous_aesthetics = workflow_state['previous_aesthetics'].copy()
            self.logger.info(f"📋 Loaded {len(previous_aesthetics)} previously used aesthetics from workflow history")

        while rerun_count < max_reruns:
            # Build previous aesthetics instruction (improved format matching original)
            if previous_aesthetics:
                # Use last 10 to avoid overwhelming the prompt
                recent_aesthetics = previous_aesthetics[-10:]
                exclusion_parts = []
                exclusion_parts.append("=== IMPORTANT: VARIATION REQUIRED ===")
                exclusion_parts.append("Previously generated aesthetic concepts to AVOID repeating:")
                for aesthetic_obj in recent_aesthetics:
                    # Include both title and description in exclusion
                    title = aesthetic_obj.get('aesthetic_title', 'Unknown') if isinstance(aesthetic_obj, dict) else str(aesthetic_obj)
                    description = aesthetic_obj.get('aesthetic_description', '') if isinstance(aesthetic_obj, dict) else ''
                    if description:
                        exclusion_parts.append(f"  - {title}: {description}")
                    else:
                        exclusion_parts.append(f"  - {title}")
                exclusion_parts.append("\nGenerate completely fresh concepts with different themes, moods, and visual styles.")
                exclusion_parts.append("Focus on exploring new creative directions that haven't been covered yet.")
                self.user_inputs['previous_aesthetics_instruction'] = "\n".join(exclusion_parts)
            else:
                self.user_inputs['previous_aesthetics_instruction'] = ""

            # Add rerun feedback if provided
            if rerun_feedback:
                self.user_inputs['rerun_feedback'] = rerun_feedback

            # Build prompt
            prompt = prompt_engine.build_prompt(execution, current_step_id=self.step_id)

            # Build response format
            response_format = self._build_aesthetic_concepts_schema()

            # Call API
            self.logger.info("Generating aesthetic concepts...")
            result = api_executor.execute(
                prompt=prompt,
                response_format=response_format
            )

            # Parse concepts
            concepts = result.get('aesthetic_concepts', [])

            if not concepts:
                self.logger.error("No aesthetic concepts generated")
                return

            # Display and get selection
            selected = self._select_aesthetic_concept_and_idea(concepts, "AESTHETIC CONCEPTS")

            if selected is None:
                # User wants to regenerate
                rerun_count += 1

                # Store full aesthetic objects to exclude (session-level)
                # Include all fields: title, description, emotional_summary, and ideas with their sub-fields
                new_aesthetics = []
                for concept in concepts:
                    if concept.get('aesthetic_title'):
                        # Store the full concept object with all its data
                        new_aesthetics.append(concept)

                previous_aesthetics.extend(new_aesthetics)

                # Save to workflow state (persistent across workflow restarts)
                self._save_previous_aesthetics_to_workflow_state(previous_aesthetics)

                # Get feedback if prompt is provided
                rerun_prompt = execution.get('rerun_feedback_prompt', '')
                if rerun_prompt:
                    feedback = input(f"\n{rerun_prompt}\n(Press Enter to skip): ").strip()
                    if feedback:
                        rerun_feedback = feedback
                        self.logger.info(f"Feedback recorded: {feedback}")

                self.logger.info("\n🔄 Regenerating with fresh results...")
                continue

            # User made a selection - store it
            selected_aesthetic_title = selected.get('aesthetic_title', '')

            # Add selected aesthetic (full object) to workflow history
            # Find the full concept object that contains this selected idea
            selected_concept_full = None
            for concept in concepts:
                if concept.get('aesthetic_title') == selected_aesthetic_title:
                    selected_concept_full = concept
                    break

            # Add to history if not already present (check by title to avoid duplicates)
            if selected_concept_full and selected_aesthetic_title:
                # Check if this aesthetic title is already in history
                already_exists = any(
                    a.get('aesthetic_title') == selected_aesthetic_title
                    for a in previous_aesthetics
                    if isinstance(a, dict)
                )
                if not already_exists:
                    previous_aesthetics.append(selected_concept_full)
                    self._save_previous_aesthetics_to_workflow_state(previous_aesthetics)
                    self.logger.info(f"📋 Added '{selected_aesthetic_title}' (with full data) to workflow history")

            self.user_inputs['selected_idea'] = selected
            self.user_inputs['selected_concept'] = {
                'aesthetic_title': selected.get('aesthetic_title'),
                'aesthetic_description': selected.get('aesthetic_description'),
                'aesthetic_emotional_summary': selected.get('aesthetic_emotional_summary')
            }

            # Store for contract
            self.user_inputs['user_inputs'] = self.user_inputs.get('user_inputs', {})

            self.logger.info(f"\n✓ Selected: {selected.get('aesthetic_title')} - {selected.get('idea_title')}")
            return

        # Max reruns reached
        self.logger.warning(f"\n⚠️  Maximum reruns ({max_reruns}) reached. Using last generated concepts.")

    def _handle_scene_summary_generation(self, execution: Dict, prompt_engine, api_executor) -> None:
        """Generate scene summary based on selected idea."""
        # Build prompt using selected idea
        prompt = prompt_engine.build_prompt(execution, current_step_id=self.step_id)

        # Build response format
        response_format = self._build_scene_summary_schema()

        # Call API
        self.logger.info("Generating scene summary...")
        result = api_executor.execute(
            prompt=prompt,
            response_format=response_format
        )

        # Store scene summary
        scene_summary = result.get('scene_summary', {})
        self.user_inputs['scene_summary'] = scene_summary

        self.logger.info("✓ Scene summary generated")

    def _load_workflow_state(self) -> Optional[Dict]:
        """Load workflow state from workflow_state.json if it exists."""
        state_file = os.path.join(self.ws_folder, "workflow_state.json")
        try:
            if os.path.exists(state_file):
                with open(state_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception as e:
            self.logger.warning(f"Could not load workflow state: {e}")
        return None

    def _save_previous_aesthetics_to_workflow_state(self, previous_aesthetics: List[Dict]) -> None:
        """
        Save previous aesthetics to workflow_state.json for persistent tracking.

        Args:
            previous_aesthetics: List of full aesthetic objects (with title, description, ideas, etc.)
        """
        state_file = os.path.join(self.ws_folder, "workflow_state.json")
        try:
            # Load existing state or create new
            workflow_state = self._load_workflow_state() or {}

            # Remove duplicates based on aesthetic_title
            seen_titles = set()
            unique_aesthetics = []
            for aesthetic in previous_aesthetics:
                if isinstance(aesthetic, dict):
                    title = aesthetic.get('aesthetic_title', '')
                    if title and title not in seen_titles:
                        seen_titles.add(title)
                        unique_aesthetics.append(aesthetic)
                elif isinstance(aesthetic, str):
                    # Handle legacy string format (backward compatibility)
                    if aesthetic and aesthetic not in seen_titles:
                        seen_titles.add(aesthetic)
                        unique_aesthetics.append({'aesthetic_title': aesthetic})

            workflow_state['previous_aesthetics'] = unique_aesthetics

            # Save back to file
            with open(state_file, 'w', encoding='utf-8') as f:
                json.dump(workflow_state, f, indent=2, ensure_ascii=False)

            self.logger.debug(f"💾 Saved {len(unique_aesthetics)} aesthetics (with full data) to workflow state")
        except Exception as e:
            self.logger.warning(f"Could not save workflow state: {e}")
