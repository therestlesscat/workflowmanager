"""
Extract Regex Module - Extract patterns from strings using regular expressions
"""

from typing import Dict, Any, List
from engine.module_interface import ExecutableModule, ModuleInput, ModuleOutput, ModuleExecutionError
import re


class ExtractRegexModule(ExecutableModule):
    """
    Module for extracting patterns from strings using regular expressions.

    Inputs:
        - text: Source text to extract from
        - pattern: Regular expression pattern
        - group: Group index to extract (default: 0 for full match, 1 for first group)
        - default: Default value if no match found (optional)

    Outputs:
        - extracted: Extracted text or default value
        - matched: Boolean indicating if pattern was found
    """

    @property
    def module_id(self) -> str:
        return "transform.extract_regex"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="text",
                type="string",
                required=True,
                description="Source text to extract from"
            ),
            ModuleInput(
                name="pattern",
                type="string",
                required=True,
                description="Regular expression pattern"
            ),
            ModuleInput(
                name="group",
                type="integer",
                required=False,
                default=1,
                description="Group index to extract (0=full match, 1=first group)"
            ),
            ModuleInput(
                name="default",
                type="string",
                required=False,
                default="",
                description="Default value if no match found"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="extracted",
                type="string",
                description="Extracted text or default value"
            ),
            ModuleOutput(
                name="matched",
                type="boolean",
                description="Whether pattern was found"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute regex extraction"""
        try:
            text = inputs['text']
            pattern = inputs['pattern']
            group = self.get_input_value(inputs, 'group')
            default = self.get_input_value(inputs, 'default')

            # Try to match pattern
            match = re.search(pattern, text)

            if match:
                try:
                    extracted = match.group(group)
                    context.logger.debug(f"✓ Extracted '{extracted}' using pattern '{pattern}'")
                    return {
                        "extracted": extracted,
                        "matched": True
                    }
                except IndexError:
                    raise ModuleExecutionError(
                        self.module_id,
                        f"Group {group} not found in pattern match",
                        None
                    )
            else:
                context.logger.debug(f"No match found for pattern '{pattern}', using default: '{default}'")
                return {
                    "extracted": default,
                    "matched": False
                }

        except ModuleExecutionError:
            raise
        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to extract regex pattern: {str(e)}",
                e
            )
