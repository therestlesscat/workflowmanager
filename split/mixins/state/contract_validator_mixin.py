"""
Output contract validation

Mixin for WorkflowProcessor class.
Contains methods: _validate_output_against_contract, _get_display_fields_from_format, _get_required_fields_from_dynamic_input
NO LOGIC CHANGES - exact copy of original code
"""

from typing import Dict, List, Optional, Any

class ContractValidatorMixin:
    """Mixin class containing output contract validation."""

    def _validate_output_against_contract(self, output: dict, contract: dict) -> None:
        """Validates the output against the contract schema."""
        required = contract.get('required', [])
        for field in required:
            if field not in output:
                raise ValueError(f"Missing required field: {field}")
            
            # Validate nested objects
            if isinstance(contract['properties'][field], dict):
                if contract['properties'][field].get('required'):
                    self._validate_output_against_contract(
                        output[field],
                        contract['properties'][field]
                    )
        

    def _get_display_fields_from_format(self, format_spec: dict) -> List[str]:
        """Extract display fields from format specification."""
        display_fields = ['title']  # Always include title if available
        
        if isinstance(format_spec, dict):
            properties = format_spec.get('properties', {})
            
            # Priority fields to display if they exist
            priority_fields = ['title', 'description', 'summary']
            for field in priority_fields:
                if field in properties and field not in display_fields:
                    display_fields.append(field)
            
            # Add other simple string fields
            for field, spec in properties.items():
                if field not in display_fields:  # Skip if already added
                    field_type = spec.get('type') if isinstance(spec, dict) else None
                    if field_type == 'string' and not spec.get('properties'):
                        display_fields.append(field)
            
            # If we still have no fields, use any non-object fields
            if not display_fields:
                display_fields = [field for field, spec in properties.items()
                                if not isinstance(spec, dict) or
                                not spec.get('properties')]
                                
            self.logger.debug(f"Display fields selected: {display_fields}")
        return display_fields


    def _get_required_fields_from_dynamic_input(self, execution: dict) -> set:
        """Extract required field names from a step's dynamic input configuration."""
        required_fields = set()
        
        # Get dynamic input configuration
        dynamic_input = execution.get('dynamic_input', {})
        
        # Extract field names from dynamic input values
        for value in dynamic_input.values():
            if isinstance(value, str):
                # Handle string references like "{selected_idea}"
                field = value.strip('{}')
                required_fields.add(field)
            elif isinstance(value, dict):
                # Handle structured input references
                required_fields.update(value.keys())
                
        return required_fields
    

