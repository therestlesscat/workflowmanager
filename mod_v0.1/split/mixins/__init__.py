"""
WorkflowProcessor mixins package.

Contains all mixin classes organized by functionality.
"""

# Base class
from .core.workflow_processor_base import WorkflowProcessorBase

# Display mixins
from .display.formatting_mixin import FormattingMixin
from .display.theme_display_mixin import ThemeDisplayMixin
from .display.summary_display_mixin import SummaryDisplayMixin
from .display.table_display_mixin import TableDisplayMixin

# Refinement mixins
from .refinement.step2_refinement_mixin import Step2RefinementMixin
from .refinement.step3_refinement_mixin import Step3RefinementMixin
from .refinement.step6_refinement_mixin import Step6RefinementMixin
from .refinement.step4_refinement_mixin import Step4RefinementMixin
from .refinement.refinement_utils_mixin import RefinementUtilsMixin

# Processor mixins
from .processors.selection_processor_mixin import SelectionProcessorMixin
from .processors.user_input_mixin import UserInputMixin
from .processors.file_io_mixin import FileIOMixin
from .processors.validation_mixin import ValidationMixin

# Execution mixins
from .execution.prompt_execution_mixin_part1 import PromptExecutionMixinPart1
from .execution.prompt_execution_mixin_part2 import PromptExecutionMixinPart2

# Utils mixins
from .utils.logging_helper_mixin import LoggingHelperMixin

# State mixins
from .state.output_manager_mixin import OutputManagerMixin
from .state.contract_validator_mixin import ContractValidatorMixin
from .state.workflow_state_mixin import WorkflowStateMixin
from .state.file_manager_mixin import FileManagerMixin

# Workflow mixins
from .workflow.workflow_executor_part1 import WorkflowExecutorPart1
from .workflow.workflow_executor_part2 import WorkflowExecutorPart2
from .workflow.workflow_executor_part3 import WorkflowExecutorPart3

# Prompt mixins
from .prompts.prompt_constructor_mixin import PromptConstructorMixin
from .prompts.prompt_utils_mixin import PromptUtilsMixin
from .prompts.schema_builder_mixin import SchemaBuilderMixin

__all__ = [
    'WorkflowProcessorBase',
    # Display
    'FormattingMixin',
    'ThemeDisplayMixin',
    'SummaryDisplayMixin',
    'TableDisplayMixin',
    # Refinement
    'Step2RefinementMixin',
    'Step3RefinementMixin',
    'Step6RefinementMixin',
    'Step4RefinementMixin',
    'RefinementUtilsMixin',
    # Processors
    'SelectionProcessorMixin',
    'UserInputMixin',
    'FileIOMixin',
    'ValidationMixin',
    # Execution
    'PromptExecutionMixinPart1',
    'PromptExecutionMixinPart2',
    # Utils
    'LoggingHelperMixin',
    # State
    'OutputManagerMixin',
    'ContractValidatorMixin',
    'WorkflowStateMixin',
    'FileManagerMixin',
    # Workflow
    'WorkflowExecutorPart1',
    'WorkflowExecutorPart2',
    'WorkflowExecutorPart3',
    # Prompts
    'PromptConstructorMixin',
    'PromptUtilsMixin',
    'SchemaBuilderMixin',
]
