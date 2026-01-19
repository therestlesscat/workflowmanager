"""
Sub-Action Execution - Media generation sub-actions within workflow interactions.

This package handles the execution of sub-actions (like image generation)
that can be triggered from interactive modules without completing the interaction.
"""

from .executor import execute_sub_action_stream

__all__ = ['execute_sub_action_stream']
