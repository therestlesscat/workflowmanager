"""
Test script for the aesthetic selection system modules.

Tests:
1. transform.parse_pattern - Pattern parsing with lookups and computed fields
2. transform.render_template_array - Template rendering for arrays
"""

import sys
import json
from pathlib import Path

# Add server to path
sys.path.insert(0, str(Path(__file__).parent.parent / "server"))

from modules.transform.parse_pattern import ParsePatternModule
from modules.transform.render_template_array import RenderTemplateArrayModule


class MockLogger:
    """Mock logger for testing"""
    def info(self, msg): print(f"[INFO] {msg}")
    def warning(self, msg): print(f"[WARN] {msg}")
    def error(self, msg): print(f"[ERROR] {msg}")
    def debug(self, msg): print(f"[DEBUG] {msg}")


class MockContext:
    """Mock context for testing"""
    def __init__(self):
        self.logger = MockLogger()


def test_parse_pattern():
    """Test the parse pattern module with aesthetic selection format"""
    print("\n" + "="*60)
    print("TEST: transform.parse_pattern")
    print("="*60)

    # Load core aesthetics
    aesthetics_path = Path(__file__).parent.parent / "workflows/oms/steps/1_user_input/core_aesthetics.json"
    with open(aesthetics_path) as f:
        core_aesthetics = json.load(f)

    module = ParsePatternModule()
    context = MockContext()

    # Test input: "1p2, 5b4, 7w1"
    # 1p2 = aesthetic index 1 (futuristic), person mode 'p' (with_person), count 2
    # 5b4 = aesthetic index 5 (cozy_warmth), person mode 'b' (both), count 4
    # 7w1 = aesthetic index 7 (symbolic_abstract), person mode 'w' (without_person), count 1

    # Use the same format as step.json (with regex separator for comma/space)
    inputs = {
        "input": "1p2 5b4, 7w1",  # Mixed space and comma separators
        "pattern": {
            "regex": r"(?P<index>\d+)(?P<mode>[pwbPWB])(?P<count>\d+)",
            "separator": r"[,\s]+",
            "separator_is_regex": True,
            "trim": True
        },
        "field_types": {
            "index": "int",
            "count": "int"
        },
        "lookups": {
            "index": {
                "source": core_aesthetics,
                "match_by_position": True,
                "position_offset": -1,
                "output_field": "aesthetic"
            }
        },
        "mappings": {
            "mode": {
                "p": "with_person",
                "P": "with_person",
                "w": "without_person",
                "W": "without_person",
                "b": "both",
                "B": "both"
            }
        },
        "computed": [
            {
                "field": "with_count",
                "expression": "ceil(count / 2) if mode == 'both' else (count if mode == 'with_person' else 0)"
            },
            {
                "field": "without_count",
                "expression": "floor(count / 2) if mode == 'both' else (count if mode == 'without_person' else 0)"
            },
            {
                "field": "total_count",
                "expression": "count"
            },
            {
                "field": "person_mode",
                "expression": "mode"
            }
        ],
        "validation": {
            "index": {"min": 1, "max": 8},
            "count": {"min": 1, "max": 10}
        },
        "sum_field": "count"
    }

    result = module.execute(inputs, context)

    print(f"\nInput: '1p2 5b4, 7w1' (mixed space and comma separators)")
    print(f"Parsed items: {result['count']}")
    print(f"Total concepts required: {result['total']}")
    print(f"Valid: {result['valid']}")

    print("\nParsed selections:")
    for i, item in enumerate(result['items']):
        print(f"\n  [{i+1}] {item.get('aesthetic', {}).get('label', 'N/A')}")
        print(f"      aesthetic_id: {item.get('aesthetic', {}).get('id', 'N/A')}")
        print(f"      person_mode: {item.get('person_mode', 'N/A')}")
        print(f"      total_count: {item.get('total_count', 'N/A')}")
        print(f"      with_count: {item.get('with_count', 'N/A')}")
        print(f"      without_count: {item.get('without_count', 'N/A')}")

    # Verify expected values
    assert result['count'] == 3, f"Expected 3 items, got {result['count']}"
    assert result['total'] == 7, f"Expected total 7, got {result['total']}"
    assert result['valid'] == True, f"Expected valid to be True, errors: {result['errors']}"

    # Check first item (1p2 = futuristic, with_person, 2)
    item1 = result['items'][0]
    assert item1['aesthetic']['id'] == 'futuristic', f"Expected futuristic, got {item1['aesthetic']['id']}"
    assert item1['person_mode'] == 'with_person', f"Expected with_person, got {item1['person_mode']}"
    assert item1['total_count'] == 2, f"Expected count 2, got {item1['total_count']}"
    assert item1['with_count'] == 2, f"Expected with_count 2, got {item1['with_count']}"
    assert item1['without_count'] == 0, f"Expected without_count 0, got {item1['without_count']}"

    # Check second item (5b4 = cozy_warmth, both, 4)
    item2 = result['items'][1]
    assert item2['aesthetic']['id'] == 'cozy_warmth', f"Expected cozy_warmth, got {item2['aesthetic']['id']}"
    assert item2['person_mode'] == 'both', f"Expected both, got {item2['person_mode']}"
    assert item2['with_count'] == 2, f"Expected with_count 2, got {item2['with_count']}"
    assert item2['without_count'] == 2, f"Expected without_count 2, got {item2['without_count']}"

    # Check third item (7w1 = symbolic_abstract, without_person, 1)
    item3 = result['items'][2]
    assert item3['aesthetic']['id'] == 'symbolic_abstract', f"Expected symbolic_abstract, got {item3['aesthetic']['id']}"
    assert item3['person_mode'] == 'without_person', f"Expected without_person, got {item3['person_mode']}"
    assert item3['total_count'] == 1, f"Expected count 1, got {item3['total_count']}"
    assert item3['with_count'] == 0, f"Expected with_count 0, got {item3['with_count']}"
    assert item3['without_count'] == 1, f"Expected without_count 1, got {item3['without_count']}"

    print("\n[PASS] parse_pattern test passed!")
    return result['items']


def test_render_template_array(items):
    """Test the render template array module"""
    print("\n" + "="*60)
    print("TEST: transform.render_template_array")
    print("="*60)

    # Load template
    template_path = Path(__file__).parent.parent / "workflows/oms/steps/1_user_input/prompts/core_aesthetic_prompt_template.txt"
    with open(template_path) as f:
        template = f.read()

    module = RenderTemplateArrayModule()
    context = MockContext()

    inputs = {
        "items": items,
        "template": template,
        "item_variable": "item",
        "separator": "\n\n"
    }

    result = module.execute(inputs, context)

    print(f"\nRendered {result['count']} sections")
    print(f"Total output length: {len(result['rendered'])} chars")

    print("\n--- RENDERED OUTPUT (first 2000 chars) ---")
    print(result['rendered'][:2000])
    if len(result['rendered']) > 2000:
        print(f"\n... (truncated, {len(result['rendered']) - 2000} more chars)")

    # Basic validation
    assert result['count'] == len(items), f"Expected {len(items)} sections, got {result['count']}"
    assert 'FUTURISTIC' in result['rendered'], "Expected FUTURISTIC in output"
    assert 'COZY / WARMTH' in result['rendered'], "Expected COZY / WARMTH in output"

    print("\n[PASS] render_template_array test passed!")


def test_invalid_input():
    """Test error handling for invalid inputs"""
    print("\n" + "="*60)
    print("TEST: Invalid input handling")
    print("="*60)

    # Load core aesthetics
    aesthetics_path = Path(__file__).parent.parent / "workflows/oms/steps/1_user_input/core_aesthetics.json"
    with open(aesthetics_path) as f:
        core_aesthetics = json.load(f)

    module = ParsePatternModule()
    context = MockContext()

    # Test with invalid aesthetic index (99 doesn't exist - only 8 aesthetics)
    inputs = {
        "input": "99p2",
        "pattern": {
            "regex": r"(?P<index>\d+)(?P<mode>[pwbPWB])(?P<count>\d+)",
            "separator": ",",
            "trim": True
        },
        "field_types": {
            "index": "int",
            "count": "int"
        },
        "lookups": {
            "index": {
                "source": core_aesthetics,
                "match_by_position": True,
                "position_offset": -1,
                "output_field": "aesthetic"
            }
        },
        "validation": {
            "index": {"min": 1, "max": 8}
        }
    }

    result = module.execute(inputs, context)
    print(f"\nInput: '99p2' (invalid aesthetic index)")
    print(f"Valid: {result['valid']}")
    print(f"Errors: {result['errors']}")

    # Should have validation error for index out of range
    assert result['count'] == 1, "Should still parse 1 item"
    assert result['valid'] == False, "Should be invalid due to index > 8"
    assert len(result['errors']) > 0, "Should have validation errors"

    # Test with invalid pattern format
    inputs2 = {
        "input": "invalid_format",
        "pattern": {
            "regex": r"(?P<index>\d+)(?P<mode>[pwbPWB])(?P<count>\d+)",
            "separator": ",",
            "trim": True
        }
    }

    result2 = module.execute(inputs2, context)
    print(f"\nInput: 'invalid_format' (doesn't match pattern)")
    print(f"Count: {result2['count']}")
    print(f"Valid: {result2['valid']}")
    print(f"Errors: {result2['errors']}")

    # Pattern doesn't match, so item is added with error
    assert result2['count'] == 1, "Should have 1 item (with error)"
    assert result2['valid'] == False, "Should be invalid"

    print("\n[PASS] Invalid input handling test passed!")


if __name__ == "__main__":
    try:
        items = test_parse_pattern()
        test_render_template_array(items)
        test_invalid_input()

        print("\n" + "="*60)
        print("ALL TESTS PASSED!")
        print("="*60)
    except Exception as e:
        print(f"\n[FAIL] Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
