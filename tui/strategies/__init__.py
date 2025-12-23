"""
TUI Interaction Strategies

Strategy pattern implementation for handling different interaction types.
Each strategy encapsulates the rendering and input logic for a specific interaction type.
"""

from .base import InteractionStrategy
from .mixins import InputMixin, ColorMixin, SchemaRenderMixin, RetryableMixin
from .text_input import TextInputStrategy
from .confirm import ConfirmStrategy
from .select_list import SelectFromListStrategy
from .select_structured import SelectFromStructuredStrategy
from .review_grouped import ReviewGroupedStrategy
from .resume_choice import ResumeChoiceStrategy
from .retry_options import RetryOptionsStrategy
from .file_input import FileInputStrategy
from .file_download import FileDownloadStrategy

__all__ = [
    # Base
    'InteractionStrategy',

    # Mixins
    'InputMixin',
    'ColorMixin',
    'SchemaRenderMixin',
    'RetryableMixin',

    # Strategies
    'TextInputStrategy',
    'ConfirmStrategy',
    'SelectFromListStrategy',
    'SelectFromStructuredStrategy',
    'ReviewGroupedStrategy',
    'ResumeChoiceStrategy',
    'RetryOptionsStrategy',
    'FileInputStrategy',
    'FileDownloadStrategy',
]
