"""
Module Interface - Base classes for modular workflow system

🚨 CRITICAL: When creating new modules that inherit from Module 🚨

ALL modules must be 100% GENERIC and reusable across ANY workflow type.

NEVER hardcode workflow-specific values in your module:
  ❌ NO hardcoded field names in code
  ❌ NO hardcoded data structure assumptions
  ❌ NO workflow-specific logic

✅ ALWAYS make modules configurable:
  - Field names → Module inputs (configurable via workflow JSON)
  - Data keys → Module inputs (configurable via workflow JSON)
  - Groups/categories → Retrieved from inputs or state
  - Display fields → Passed as arrays in inputs

Example BAD module:
  class SelectAestheticConceptModule  # ❌ Workflow-specific name
      concepts = data['aesthetic_concepts']  # ❌ Hardcoded key
      title = concept['aesthetic_title']     # ❌ Hardcoded field

Example GOOD module:
  class SelectFromStructuredModule  # ✅ Generic name
      array_key = inputs['array_key']        # ✅ Configurable
      title_field = inputs['title_field']    # ✅ Configurable
      title = item.get(title_field, '')      # ✅ Dynamic access

See DESIGN_PRINCIPLES.md for full guidelines.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional, Union
from dataclasses import dataclass, field
from enum import Enum


class InteractionType(Enum):
    """Types of user interactions that modules can request"""
    TEXT_INPUT = "text_input"
    CONFIRM = "confirm"
    SELECT_FROM_LIST = "select_from_list"
    SELECT_FROM_STRUCTURED = "select_from_structured"
    REVIEW_GROUPED = "review_grouped"
    REVIEW_VIDEO_PROMPTS = "review_video_prompts"
    FILE_INPUT = "file_input"
    # Workflow-level interactions (handled by workflow manager, not modules)
    RESUME_CHOICE = "resume_choice"
    RETRY_OPTIONS = "retry_options"


@dataclass
class SelectOption:
    """A single option in a selection list"""
    id: str
    label: str
    description: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class InteractionRequest:
    """
    Request for user interaction from a module.

    This is returned by modules that need user input, containing all the
    information needed to render the UI without doing any rendering itself.
    """
    interaction_type: InteractionType
    interaction_id: str  # Unique ID for this interaction (for response matching)

    # Display information (what to show the user)
    title: str = ""
    prompt: str = ""
    description: str = ""

    # For SELECT_FROM_LIST / SELECT_FROM_STRUCTURED
    options: List[SelectOption] = field(default_factory=list)
    min_selections: int = 1
    max_selections: int = 1
    allow_custom: bool = False
    default_selection: Optional[Union[int, List[int]]] = None

    # For grouped/structured data display
    groups: Dict[str, Any] = field(default_factory=dict)
    display_data: Dict[str, Any] = field(default_factory=dict)

    # For TEXT_INPUT
    multiline: bool = False
    placeholder: str = ""
    default_value: str = ""
    allow_empty: bool = False

    # For CONFIRM
    yes_label: str = "Yes"
    no_label: str = "No"
    default_confirm: Optional[bool] = None

    # For FILE_INPUT
    accepted_types: List[str] = field(default_factory=list)
    multiple_files: bool = False
    base_path: str = ""

    # Context (for UI to show progress/location)
    context: Dict[str, Any] = field(default_factory=dict)

    # Additional options (jump back, retry, etc.)
    extra_options: List[SelectOption] = field(default_factory=list)


@dataclass
class InteractionResponse:
    """
    User's response to an interaction request.

    This is passed back to the module's execute_with_response() method.
    """
    interaction_id: str  # Must match the request's interaction_id

    # Response data (varies by interaction type)
    value: Any = None  # For TEXT_INPUT: string, CONFIRM: bool, SELECT: indices
    selected_indices: List[int] = field(default_factory=list)
    selected_options: List[Dict[str, Any]] = field(default_factory=list)

    # For custom input
    custom_value: Optional[str] = None

    # Special actions
    cancelled: bool = False
    retry_requested: bool = False
    retry_groups: List[str] = field(default_factory=list)
    jump_back_requested: bool = False
    jump_back_target: str = ""


@dataclass
class ModuleInput:
    """Defines a single input parameter for a module"""
    name: str
    type: str  # 'string', 'number', 'object', 'array', 'boolean', etc.
    required: bool = True
    default: Any = None
    description: str = ""


@dataclass
class ModuleOutput:
    """Defines a single output value from a module"""
    name: str
    type: str
    description: str = ""


class Module(ABC):
    """
    Base class for all workflow modules.

    Modules are stateless, reusable components that:
    - Declare their input/output contracts
    - Execute a single, well-defined task
    - Can be chained together via parameter passing
    """

    @property
    @abstractmethod
    def module_id(self) -> str:
        """
        Unique module identifier (e.g., 'user.text_input', 'api.call')

        Returns:
            str: Dot-separated module ID
        """
        pass

    @property
    @abstractmethod
    def inputs(self) -> List[ModuleInput]:
        """
        Define input contract - what parameters this module expects

        Returns:
            List[ModuleInput]: List of input definitions
        """
        pass

    @property
    @abstractmethod
    def outputs(self) -> List[ModuleOutput]:
        """
        Define output contract - what values this module produces

        Returns:
            List[ModuleOutput]: List of output definitions
        """
        pass

    @abstractmethod
    def execute(self, inputs: Dict[str, Any], context: 'ExecutionContext') -> Dict[str, Any]:
        """
        Execute the module's logic

        Args:
            inputs: Dictionary of input parameters (already resolved and validated)
            context: Execution context providing access to logger, state, services

        Returns:
            Dictionary mapping output names to their values

        Raises:
            ModuleExecutionError: If execution fails
        """
        pass

    def requires_interaction(self) -> bool:
        """
        Check if this module requires user interaction.

        Modules that need user input (text_input, confirm, select, etc.)
        should override this to return True.

        Returns:
            True if the module needs user interaction, False otherwise
        """
        return False

    def get_interaction_request(
        self,
        inputs: Dict[str, Any],
        context: 'ExecutionContext'
    ) -> Optional[InteractionRequest]:
        """
        Get the interaction request for this module.

        Called by workflow manager when requires_interaction() returns True.
        Returns all information needed to render the UI without doing any rendering.

        Args:
            inputs: Dictionary of input parameters (already resolved and validated)
            context: Execution context

        Returns:
            InteractionRequest with all display/input information, or None if no interaction needed
        """
        return None

    def execute_with_response(
        self,
        inputs: Dict[str, Any],
        context: 'ExecutionContext',
        response: InteractionResponse
    ) -> Dict[str, Any]:
        """
        Execute the module with user's response to the interaction request.

        Called after get_interaction_request() when the user has provided input.
        The default implementation calls execute() for backward compatibility.

        Args:
            inputs: Dictionary of input parameters
            context: Execution context
            response: User's response to the interaction request

        Returns:
            Dictionary mapping output names to their values

        Raises:
            ModuleExecutionError: If execution fails
        """
        # Default: call execute() for backward compatibility
        # Interactive modules should override this
        return self.execute(inputs, context)

    def validate_inputs(self, inputs: Dict[str, Any]) -> tuple[bool, Optional[str]]:
        """
        Validate that provided inputs match the contract

        Args:
            inputs: Dictionary of input parameters to validate

        Returns:
            Tuple of (is_valid, error_message)
        """
        # Check required inputs
        for input_def in self.inputs:
            if input_def.required and input_def.name not in inputs:
                return False, f"Required input '{input_def.name}' missing"

        return True, None

    def get_input_value(self, inputs: Dict[str, Any], name: str) -> Any:
        """
        Get input value with fallback to default

        Args:
            inputs: Dictionary of input parameters
            name: Name of input to get

        Returns:
            Input value or default if not provided
        """
        input_def = next((i for i in self.inputs if i.name == name), None)
        if input_def:
            return inputs.get(name, input_def.default)
        return inputs.get(name)


class ModuleExecutionError(Exception):
    """Raised when module execution fails"""

    def __init__(self, module_id: str, message: str, original_error: Exception = None):
        self.module_id = module_id
        self.original_error = original_error
        super().__init__(f"Module '{module_id}' failed: {message}")
