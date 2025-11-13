"""
Table and concept display

Mixin for WorkflowProcessor class.
Contains methods: _display_prompts_formatted, _display_concepts_table, _get_concept_selection
NO LOGIC CHANGES - exact copy of original code
"""

from typing import Dict, List, Optional, Any

class TableDisplayMixin:
    """Mixin class containing table and concept display."""

    def _display_prompts_formatted(self, prompts: dict, title: str = "GENERATED MODEL PROMPTS", only_models: list = None) -> None:
        """Display prompts in a readable, copyable format with proper line breaks."""
        self.logger.info("\n" + "="*80)
        self.logger.info(f" {title}")
        self.logger.info("="*80 + "\n")

        # Define the order and display names for models
        model_order = [
            ("SORA_2_A", "SORA 2 — A (Cinematic)"),
            ("SORA_1_A", "SORA 1 — A (Stability-Focused)"),
            ("PHOENIX_1_0_A", "PHOENIX 1.0 — A (Filmic Depth)"),
            ("LEONARDO_ANIME_XL_A", "LEONARDO Anime XL — A (Vivid Realism)"),
            ("MIDJOURNEY_A", "MIDJOURNEY — A (Cinematic)"),
            ("MIDJOURNEY_B", "MIDJOURNEY — B (Structured Stability)")
        ]

        displayed_count = 0
        for model_key, model_name in model_order:
            # Skip if only_models is specified and this model is not in it
            if only_models and model_key not in only_models:
                continue

            if model_key in prompts:
                prompt_text = prompts[model_key]
                prompt_length = len(prompt_text)

                # Replace \n with actual newlines
                formatted_prompt = prompt_text.replace('\\n', '\n')

                # Display with clear separators and length
                self.logger.info(f"{'─'*80}")
                self.logger.info(f"📝 {model_name} ({prompt_length} characters)")
                self.logger.info(f"{'─'*80}")
                self.logger.info(formatted_prompt)
                self.logger.info("")  # Blank line after each prompt
                displayed_count += 1

        self.logger.info("="*80)
        if only_models:
            self.logger.info(f"✅ {displayed_count} prompt(s) refined successfully")
        else:
            self.logger.info("✅ All prompts generated successfully")
        self.logger.info("="*80 + "\n")


    def _display_concepts_table(self, concepts: list, concept_field: str, output_format: dict) -> None:
        """Display concepts and their nested ideas in a card-style format."""
        if not concepts:
            self.logger.error("No concepts to display")
            return

        self.logger.info(f"\n{'='*80}")
        self.logger.info(f" {concept_field.replace('_', ' ').upper()}")
        self.logger.info(f"{'='*80}\n")

        for idx, concept in enumerate(concepts, 1):
            # Display main concept header
            concept_title = concept.get('aesthetic_title', concept.get('title', f'Concept {idx}'))
            self.logger.info(f"┌─ CONCEPT {idx}: {concept_title}")
            self.logger.info(f"│")

            # Display concept details
            if 'aesthetic_description' in concept or 'description' in concept:
                desc = concept.get('aesthetic_description', concept.get('description', ''))
                self.logger.info(f"│  Description: {desc}")

            if 'aesthetic_emotional_summary' in concept or 'emotional_summary' in concept:
                summary = concept.get('aesthetic_emotional_summary', concept.get('emotional_summary', ''))
                self.logger.info(f"│  Emotional Tone: {summary}")

            self.logger.info(f"│")

            # Find and display nested ideas
            list_field = next((k for k, v in concept.items() if isinstance(v, list)), None)
            if list_field:
                ideas = concept[list_field]
                self.logger.debug(f"Concept {idx} has {len(ideas)} nested items")

                for sub_idx, idea in enumerate(ideas, 1):
                    self.logger.info(f"│  ┌─ [{idx}.{sub_idx}] {idea.get('title', f'Idea {sub_idx}')}")
                    self.logger.info(f"│  │")

                    # Display important fields
                    if 'visual_description' in idea:
                        desc = idea['visual_description']
                        self.logger.info(f"│  │  Visual: {desc}")

                    if 'emotional_summary' in idea:
                        summary = idea['emotional_summary']
                        self.logger.info(f"│  │  Emotion: {summary}")

                    if 'camera_framing' in idea:
                        framing = idea['camera_framing']
                        self.logger.info(f"│  │  Camera: {framing}")

                    if 'lighting_palette' in idea:
                        lighting = idea['lighting_palette']
                        self.logger.info(f"│  │  Lighting: {lighting}")

                    if 'motion_emphasis' in idea:
                        motion = idea['motion_emphasis']
                        self.logger.info(f"│  │  Motion: {motion}")

                    if 'loopability' in idea:
                        loopable = "Yes" if idea['loopability'] else "No"
                        self.logger.info(f"│  │  Loopable: {loopable}")

                    self.logger.info(f"│  │")
                    if sub_idx < len(ideas):
                        self.logger.info(f"│  └─")
                    else:
                        self.logger.info(f"│  └─")

            self.logger.info(f"└─")
            if idx < len(concepts):
                self.logger.info("")  # Blank line between concepts


    def _get_concept_selection(self, concepts: list) -> tuple:
        """Prompt user to select a concept and idea, return (concept_dict, idea_dict) or (None, None) for rerun."""
        while True:
            try:
                self.logger.info("\nOptions:")
                self.logger.info("  • Enter selection (format: concept.idea, e.g., 1.2)")
                self.logger.info("  • Type 'r' or 'rerun' to regenerate with different results")
                selection = input("\nYour choice: ").strip().lower()

                # Check for rerun request
                if selection in ['r', 'rerun']:
                    return (None, None)  # Signal to rerun

                # Parse selection
                concept_num, idea_num = map(int, selection.split('.'))

                self.logger.debug(f"User selected: concept={concept_num}, idea={idea_num}")

                # Validate concept number
                if not (1 <= concept_num <= len(concepts)):
                    self.logger.error(f"Invalid concept number. Must be between 1 and {len(concepts)}")
                    continue

                # Get selected concept
                concept = concepts[concept_num - 1]

                # Find the nested ideas list
                list_field = next((k for k, v in concept.items() if isinstance(v, list)), None)
                if not list_field:
                    self.logger.error("No ideas list found in concept")
                    continue

                ideas = concept[list_field]

                # Validate idea number
                if not (1 <= idea_num <= len(ideas)):
                    self.logger.error(f"Invalid idea number. Must be between 1 and {len(ideas)}")
                    continue

                # Get selected idea
                selected_idea = ideas[idea_num - 1]

                # Create a modified concept with only the selected idea
                selected_concept = concept.copy()
                selected_concept[list_field] = [selected_idea]

                self.logger.info(f"✓ Selected: Concept {concept_num}, Idea {idea_num}")
                return (selected_concept, selected_idea)

            except ValueError:
                self.logger.error("Invalid format. Please use 'concept.idea' format (e.g., 1.2) or 'r' to rerun")
            except Exception as e:
                self.logger.error(f"Error processing selection: {e}")


