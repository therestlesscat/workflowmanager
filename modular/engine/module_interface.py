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
from typing import Dict, Any, List, Optional
from dataclasses import dataclass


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
