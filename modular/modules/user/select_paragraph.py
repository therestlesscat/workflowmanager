"""
User Paragraph Selection Module
Handles user selection from displayed narrative paragraphs (display handled separately)
"""

import json
from typing import Dict, Any, List, Optional
from engine.module_interface import (
    InteractiveModule, ModuleInput, ModuleOutput, ModuleExecutionError,
    InteractionType, InteractionRequest, InteractionResponse, SelectOption
)


class SelectParagraphModule(InteractiveModule):
    """Get user selection from narrative paragraphs (display handled by separate module)"""

    @property
    def module_id(self) -> str:
        return "user.select_paragraph"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="text_sets",
                type="object",
                required=True,
                description="Object containing text_sets array with paragraphs"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="selected_paragraph_number",
                type="integer",
                description="Selected paragraph number (1-18)"
            ),
            ModuleOutput(
                name="selected_set_id",
                type="string",
                description="ID of the set containing selected paragraph"
            ),
            ModuleOutput(
                name="selected_paragraph",
                type="object",
                description="Full details of selected paragraph (renumbered to paragraph_id: 1)"
            )
        ]

    def _parse_text_sets(self, text_sets_data: Any) -> List[Dict]:
        """Parse text_sets from various input formats"""
        # Parse if string
        if isinstance(text_sets_data, str):
            text_sets_data = json.loads(text_sets_data)

        # Extract text_sets - handle both direct array and wrapped object
        if isinstance(text_sets_data, dict) and 'text_sets' in text_sets_data:
            text_sets = text_sets_data['text_sets']
        elif isinstance(text_sets_data, list):
            text_sets = text_sets_data
        else:
            raise ModuleExecutionError(
                self.module_id,
                f"Expected text_sets array or object with text_sets key",
                None
            )

        return text_sets

    def _build_paragraph_list(self, text_sets: List[Dict]) -> List[Dict]:
        """Build flattened paragraph list (addressed first, then non-addressed)"""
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

        # Combine: addressed first, then non-addressed
        return all_addressed + all_non_addressed

    def get_interaction_request(
        self,
        inputs: Dict[str, Any],
        context
    ) -> Optional[InteractionRequest]:
        """Build the interaction request for paragraph selection"""
        text_sets_data = inputs['text_sets']
        text_sets = self._parse_text_sets(text_sets_data)

        if not text_sets or len(text_sets) != 3:
            raise ModuleExecutionError(
                self.module_id,
                f"Expected 3 text sets, got {len(text_sets)}",
                None
            )

        all_paragraphs = self._build_paragraph_list(text_sets)

        # Build options from paragraphs
        options = []
        for idx, para in enumerate(all_paragraphs):
            # Join all sentences for full display
            sentences = para.get('sentences', [])
            full_text = ' '.join(sentences) if sentences else "No content"

            options.append(SelectOption(
                id=str(idx),
                label=f"Paragraph {idx + 1} ({para['source_set_id']})",
                description=full_text,
                metadata={
                    'display_type': 'paragraph',  # Explicit display type for TUI
                    'index': idx,
                    'source_set_id': para['source_set_id'],
                    'type': para.get('type', 'unknown'),
                    'paragraph': para
                }
            ))

        return InteractionRequest(
            interaction_id=f"paragraph_select_{id(self)}",
            interaction_type=InteractionType.SELECT_FROM_LIST,
            title="Select Paragraph",
            prompt="Select a paragraph",
            description="Choose a paragraph from the displayed options",
            options=options,
            min_selections=1,
            max_selections=1,
            allow_custom=False,
            context={
                'paragraph_count': len(all_paragraphs)
            }
        )

    def execute_with_response(
        self,
        inputs: Dict[str, Any],
        context,
        response: InteractionResponse
    ) -> Dict[str, Any]:
        """Process the user's selection and return results"""
        text_sets_data = inputs['text_sets']
        text_sets = self._parse_text_sets(text_sets_data)
        all_paragraphs = self._build_paragraph_list(text_sets)

        # Get selected index
        selected_idx = None

        if response.selected_options:
            opt = response.selected_options[0]
            if isinstance(opt, dict):
                selected_idx = opt.get('metadata', {}).get('index', 0)
            elif hasattr(opt, 'metadata'):
                selected_idx = opt.metadata.get('index', 0)

        if selected_idx is None and response.selected_indices:
            selected_idx = response.selected_indices[0]

        if selected_idx is None:
            raise ModuleExecutionError(
                self.module_id,
                "No paragraph selected",
                None
            )

        selected_para = all_paragraphs[selected_idx]

        context.logger.info(f"Selected paragraph {selected_idx + 1} from {selected_para['source_set_id']}")

        # Return selected paragraph (renumbered to paragraph_id: 1)
        result_para = {
            'paragraph_id': 1,
            'type': selected_para['type'],
            'sentences': selected_para['sentences']
        }

        return {
            "selected_paragraph_number": selected_idx + 1,
            "selected_set_id": selected_para['source_set_id'],
            "selected_paragraph": result_para
        }
