"""
User Paragraph Selection Module
Handles user selection from displayed narrative paragraphs (display handled separately)
"""

from typing import Dict, Any, List
from engine.module_interface import Module, ModuleInput, ModuleOutput, ModuleExecutionError


class SelectParagraphModule(Module):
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

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Get user selection (display is handled by separate print_templated module)"""
        try:
            import json

            text_sets_data = inputs['text_sets']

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

            if not text_sets or len(text_sets) != 3:
                raise ModuleExecutionError(
                    self.module_id,
                    f"Expected 3 text sets, got {len(text_sets)}",
                    None
                )

            # Build flattened paragraph list (addressed first, then non-addressed)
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
            all_paragraphs = all_addressed + all_non_addressed

            # Get user selection
            context.logger.info(f"{'='*80}")
            selected_idx = None
            while selected_idx is None:
                try:
                    selection = input(f"\nSelect a paragraph (1-{len(all_paragraphs)}): ").strip()
                    idx = int(selection)
                    if 1 <= idx <= len(all_paragraphs):
                        selected_idx = idx
                        selected_para = all_paragraphs[idx - 1]

                        context.logger.info(f"\n✓ Selected paragraph {idx} from {selected_para['source_set_id']}")

                        # Return selected paragraph (renumbered to paragraph_id: 1)
                        result_para = {
                            'paragraph_id': 1,
                            'type': selected_para['type'],
                            'sentences': selected_para['sentences']
                        }

                        return {
                            "selected_paragraph_number": idx,
                            "selected_set_id": selected_para['source_set_id'],
                            "selected_paragraph": result_para
                        }
                    else:
                        context.logger.warning(f"Please enter a number between 1 and {len(all_paragraphs)}")
                except ValueError:
                    context.logger.warning("Please enter a valid number")
                except KeyboardInterrupt:
                    raise ModuleExecutionError(
                        self.module_id,
                        "Selection cancelled by user",
                        None
                    )

        except ModuleExecutionError:
            raise
        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to get paragraph selection: {str(e)}",
                e
            )
