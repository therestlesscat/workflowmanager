#!/usr/bin/env python
"""
Test script for addon system.

Creates a minimal workflow with user.select and addons configured.
"""

import json
import os
import sys

# Add paths
sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'modular'))

# Test addon registry
from modules.addons import AddonRegistry, UsageHistoryAddon, CompatibilityAddon

print("=== Testing Addon Registry ===")
print(f"Registered addons: {AddonRegistry.list_addons()}")

# Test creating addons
usage_addon = AddonRegistry.create('addons.usage_history')
print(f"Created usage_history addon: {usage_addon}")
print(f"Addon ID: {usage_addon.addon_id}")

compat_addon = AddonRegistry.create('addons.compatibility')
print(f"Created compatibility addon: {compat_addon}")
print(f"Addon ID: {compat_addon.addon_id}")

# Test compatibility addon processing
print("\n=== Testing Compatibility Addon ===")

items = [
    {
        "label": "Theme A",
        "tags": {
            "energy": [{"tag": "calm", "value": 80}],
            "mood": [{"tag": "peaceful", "value": 60}]
        }
    },
    {
        "label": "Theme B",
        "tags": {
            "energy": [{"tag": "calm", "value": 20}],
            "mood": [{"tag": "energetic", "value": 80}]
        }
    }
]

previous_selections = [
    {
        "tags": {
            "energy": [{"tag": "calm", "value": 70}],
            "mood": [{"tag": "peaceful", "value": 50}]
        }
    }
]

class MockContext:
    pass

inputs = {
    "source_resolved": previous_selections,
    "colors": [
        {"min": 80, "color": "#00FF00"},
        {"min": 60, "color": "#00FFFF"},
        {"min": 40, "color": "#FFFF00"},
        {"color": "#808080"}
    ]
}

result = compat_addon.process(items, inputs, MockContext())
print(f"Compatibility results: {json.dumps(result, indent=2)}")

# Test color helper
print("\n=== Testing Color Helper ===")
test_scores = [95, 85, 65, 45, 25, 10]
for score in test_scores:
    color = compat_addon.get_color_for_value(score, inputs['colors'], 'min')
    print(f"Score {score}: {color}")

print("\n=== Addon System Test Complete ===")
