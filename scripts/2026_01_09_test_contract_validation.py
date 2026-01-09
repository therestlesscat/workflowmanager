#!/usr/bin/env python3
"""
Test script for contract validation.

Validates that API Pydantic models have all fields from their contract dataclasses.
Run this to check contracts without starting the full server.

Usage:
    python scripts/2026_01_09_test_contract_validation.py
"""

import sys
import os
import logging
import importlib.util

# Add project root to path
script_dir = os.path.dirname(os.path.abspath(__file__))
root_dir = os.path.dirname(script_dir)
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)


def load_module_directly(module_path: str, module_name: str):
    """Load a module directly from file path, bypassing __init__.py"""
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


# Load modules directly to avoid __init__.py cascade (which imports pymongo)
contract_validation = load_module_directly(
    os.path.join(root_dir, "server/api/contract_validation.py"),
    "contract_validation"
)
models = load_module_directly(
    os.path.join(root_dir, "server/api/models.py"),
    "api_models"
)


def main():
    logging.basicConfig(level=logging.INFO, format='%(message)s')

    # Discover contract bindings
    found_models = contract_validation.discover_contract_models(models)

    if not found_models:
        print("WARNING: No contract bindings found in models.py")
        print("Add __contract__ = ContractClass to API models that mirror contracts")
        return 0

    print(f"Found {len(found_models)} contract binding(s):\n")

    all_errors = []
    for api_cls, contract_cls, exclude in found_models:
        errors = contract_validation.validate_model_against_contract(api_cls, contract_cls, exclude)
        status = "OK" if not errors else "FAILED"
        exclude_str = f" (excluding: {exclude})" if exclude else ""
        print(f"  {api_cls.__name__} -> {contract_cls.__name__}{exclude_str}: {status}")
        all_errors.extend(errors)

    print()

    if all_errors:
        print("VALIDATION FAILED:\n")
        for e in all_errors:
            print(f"  - {e}")
        return 1
    else:
        print("All contracts valid!")
        return 0


if __name__ == "__main__":
    sys.exit(main())
