#!/usr/bin/env python
"""
Test script to verify prompt caching config loading from modular/config.json
"""

import sys
import os
from pathlib import Path

# Add modular to path
sys.path.insert(0, str(Path(__file__).parent / 'modular'))

from modules.api.openai_call import OpenAICallModule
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


def test_caching_config(model_name):
    """Test loading caching config for a specific model"""
    print(f"\n{'='*60}")
    print(f"Testing caching config loading for model: {model_name}")
    print(f"{'='*60}")

    # Create mock context
    state = StateManager()
    resolver = ParameterResolver(state)

    services = {}
    context = ExecutionContext(
        state_manager=state,
        parameter_resolver=resolver,
        services=services,
        config={}
    )
    context.logger = MockLogger()

    # Create module instance
    module = OpenAICallModule()

    # Test _load_caching_config
    config = module._load_caching_config(model_name, context)

    print(f"\nLoaded caching config:")
    print(f"  enabled: {config.get('enabled')}")
    print(f"  cache_system_message: {config.get('cache_system_message')}")
    print(f"  cache_user_prefix: {config.get('cache_user_prefix')}")

    return config


def main():
    print("\nTesting Prompt Caching Config Loading")
    print("="*60)

    # Test different models
    models_to_test = ['gpt-5.1', 'gpt-5-mini', 'gpt-4o', 'claude-3-opus', 'default']

    configs = {}
    for model in models_to_test:
        configs[model] = test_caching_config(model)

    print(f"\n{'='*60}")
    print("Summary")
    print(f"{'='*60}")

    # Verify gpt-5.1 has caching enabled
    gpt51_config = configs['gpt-5.1']
    assert gpt51_config['enabled'] == True, "GPT-5.1 should have caching enabled"
    assert gpt51_config['cache_system_message'] == True, "GPT-5.1 should cache system messages"
    assert gpt51_config['cache_user_prefix'] == True, "GPT-5.1 should cache user prefix"
    print("[OK] GPT-5.1 config correct (caching enabled)")

    # Verify gpt-5-mini has caching enabled
    gpt5mini_config = configs['gpt-5-mini']
    assert gpt5mini_config['enabled'] == True, "GPT-5-mini should have caching enabled"
    assert gpt5mini_config['cache_system_message'] == True, "GPT-5-mini should cache system messages"
    assert gpt5mini_config['cache_user_prefix'] == True, "GPT-5-mini should cache user prefix"
    print("[OK] GPT-5-mini config correct (caching enabled)")

    # Verify gpt-4o has caching disabled
    gpt4o_config = configs['gpt-4o']
    assert gpt4o_config['enabled'] == False, "GPT-4o should have caching disabled"
    assert gpt4o_config['cache_system_message'] == False, "GPT-4o should not cache system messages"
    assert gpt4o_config['cache_user_prefix'] == False, "GPT-4o should not cache user prefix"
    print("[OK] GPT-4o config correct (caching disabled)")

    # Verify unknown model falls back to default
    claude_config = configs['claude-3-opus']
    default_config = configs['default']
    assert claude_config == default_config, "Unknown model should use default config"
    print("[OK] Unknown model correctly falls back to default")

    # Verify default has caching disabled
    assert default_config['enabled'] == False, "Default should have caching disabled"
    print("[OK] Default config correct (caching disabled)")

    print("\n[SUCCESS] All caching config loading tests passed!")


if __name__ == '__main__':
    main()
