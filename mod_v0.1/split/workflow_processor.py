"""
Main WorkflowProcessor class - assembled from mixins.

This file combines all functionality from separate mixin files.
The code logic is UNCHANGED - only the organization is different.

Original file (workflow_processor_ORIGINAL.py) was 6,158 lines.
Now split into 29 organized mixin files in the mixins/ folder.
"""

# Import all mixins
from mixins import (
    WorkflowProcessorBase,
    # Display mixins
    FormattingMixin,
    ThemeDisplayMixin,
    SummaryDisplayMixin,
    TableDisplayMixin,
    # Refinement mixins
    Step2RefinementMixin,
    Step3RefinementMixin,
    Step6RefinementMixin,
    Step4RefinementMixin,
    RefinementUtilsMixin,
    # Processor mixins
    SelectionProcessorMixin,
    UserInputMixin,
    FileIOMixin,
    ValidationMixin,
    # Execution mixins
    PromptExecutionMixinPart1,
    PromptExecutionMixinPart2,
    # Utils mixins
    LoggingHelperMixin,
    # State mixins
    OutputManagerMixin,
    ContractValidatorMixin,
    WorkflowStateMixin,
    FileManagerMixin,
    # Workflow mixins
    WorkflowExecutorPart1,
    WorkflowExecutorPart2,
    WorkflowExecutorPart3,
    # Prompt mixins
    PromptConstructorMixin,
    PromptUtilsMixin,
    SchemaBuilderMixin,
)


class WorkflowProcessor(
    # Base class with __init__ and core setup
    WorkflowProcessorBase,
    # Display functionality
    FormattingMixin,
    ThemeDisplayMixin,
    SummaryDisplayMixin,
    TableDisplayMixin,
    # Refinement functionality
    Step2RefinementMixin,
    Step3RefinementMixin,
    Step6RefinementMixin,
    Step4RefinementMixin,
    RefinementUtilsMixin,
    # Processor functionality
    SelectionProcessorMixin,
    UserInputMixin,
    FileIOMixin,
    ValidationMixin,
    # Execution functionality
    PromptExecutionMixinPart1,
    PromptExecutionMixinPart2,
    # Utils functionality
    LoggingHelperMixin,
    # State management functionality
    OutputManagerMixin,
    ContractValidatorMixin,
    WorkflowStateMixin,
    FileManagerMixin,
    # Main workflow execution
    WorkflowExecutorPart1,
    WorkflowExecutorPart2,
    WorkflowExecutorPart3,
    # Prompt building
    PromptConstructorMixin,
    PromptUtilsMixin,
    SchemaBuilderMixin,
):
    """
    Main workflow processor class.

    Assembled from 29 mixin classes organized by functionality:

    Core (1 mixin):
      - WorkflowProcessorBase: __init__, logging, AI provider setup

    Display (4 mixins):
      - FormattingMixin: Image encoding, color utilities
      - ThemeDisplayMixin: Color theme display
      - SummaryDisplayMixin: Step summary display
      - TableDisplayMixin: Table and concept display

    Refinement (5 mixins):
      - Step2RefinementMixin: Step 2 prompt refinement
      - Step3RefinementMixin: Step 3 video prompt refinement
      - Step6RefinementMixin: Step 6 music prompt refinement
      - Step4RefinementMixin: Step 4 paragraph regeneration
      - RefinementUtilsMixin: Refinement utility methods

    Processors (4 mixins):
      - SelectionProcessorMixin: Incomplete selection completion
      - UserInputMixin: User input processing
      - FileIOMixin: File input and export
      - ValidationMixin: Validation step processing

    Execution (2 mixins):
      - PromptExecutionMixinPart1: Prompt execution (first half)
      - PromptExecutionMixinPart2: Prompt execution (second half)

    Utils (1 mixin):
      - LoggingHelperMixin: Logging and nested data utilities

    State (4 mixins):
      - OutputManagerMixin: Step output management
      - ContractValidatorMixin: Output contract validation
      - WorkflowStateMixin: Workflow state management
      - FileManagerMixin: File management and backup

    Workflow (3 mixins):
      - WorkflowExecutorPart1: Main workflow execution (part 1)
      - WorkflowExecutorPart2: Main workflow execution (part 2)
      - WorkflowExecutorPart3: Main workflow execution (part 3)

    Prompts (3 mixins):
      - PromptConstructorMixin: Main prompt construction
      - PromptUtilsMixin: Prompt utility methods
      - SchemaBuilderMixin: Response format schema building
    """
    pass
