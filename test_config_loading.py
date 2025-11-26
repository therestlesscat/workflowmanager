#!/usr/bin/env python
"""
Test script to verify config loading from modular/config.json
"""

import sys
import os
from pathlib import Path

# Add modular to path
sys.path.insert(0, str(Path(__file__).parent / 'modular'))

from modules.history.aesthetic_history import LoadAestheticHistoryModule
from engine.execution_context import ExecutionContext
from engine.state_manager import StateManager
from engine.parameter_resolver import ParameterResolver


class MockLogger:
    def info(self, msg):
        print(f"[INFO] {msg}")

    def warning(self, msg):
        print(f"[WARNING] {msg}")

    def debug(self, msg):
        print(f"[DEBUG] {msg}")


def test_config_loading(model_name):
    """Test loading config for a specific model"""
    print(f"\n{'='*60}")
    print(f"Testing config loading for model: {model_name}")
    print(f"{'='*60}")

    # Create mock context
    state = StateManager()
    resolver = ParameterResolver(state)

    # Simulate different AI configs
    services = {
        'ai_config': {
            'model': model_name
        }
    }

    context = ExecutionContext(
        state_manager=state,
        parameter_resolver=resolver,
        services=services,
        config={}
    )
    context.logger = MockLogger()

    # Create module instance
    module = LoadAestheticHistoryModule()

    # Test _load_global_config
    config = module._load_global_config(context)

    print(f"\nLoaded config:")
    print(f"  selected_exclusion_days: {config.get('selected_exclusion_days')}")
    print(f"  generated_exclusion_days: {config.get('generated_exclusion_days')}")
    print(f"  max_entries: {config.get('max_entries')}")
    print(f"  similarity_threshold_title: {config.get('similarity_threshold_title')}")
    print(f"  similarity_threshold_description: {config.get('similarity_threshold_description')}")
    print(f"  similarity_threshold_emotion: {config.get('similarity_threshold_emotion')}")

    return config


def main():
    print("\nTesting Aesthetic History Config Loading")
    print("="*60)

    # Test different models
    models_to_test = ['gpt-5.1', 'gpt-4o', 'claude-3-opus', 'default']

    configs = {}
    for model in models_to_test:
        configs[model] = test_config_loading(model)

    print(f"\n{'='*60}")
    print("Summary")
    print(f"{'='*60}")

    # Verify gpt-5.1 uses description=0, emotion=0
    gpt51_config = configs['gpt-5.1']
    assert gpt51_config['similarity_threshold_description'] == 0, "GPT-5.1 should have description=0"
    assert gpt51_config['similarity_threshold_emotion'] == 0, "GPT-5.1 should have emotion=0"
    print("[OK] GPT-5.1 config correct (description=0, emotion=0)")

    # Verify gpt-4o uses description=0.6, emotion=0.6
    gpt4o_config = configs['gpt-4o']
    assert gpt4o_config['similarity_threshold_description'] == 0.6, "GPT-4o should have description=0.6"
    assert gpt4o_config['similarity_threshold_emotion'] == 0.6, "GPT-4o should have emotion=0.6"
    print("[OK] GPT-4o config correct (description=0.6, emotion=0.6)")

    # Verify unknown model falls back to default
    claude_config = configs['claude-3-opus']
    default_config = configs['default']
    assert claude_config == default_config, "Unknown model should use default config"
    print("[OK] Unknown model correctly falls back to default")

    print("\n[SUCCESS] All config loading tests passed!")


if __name__ == '__main__':
    main()
