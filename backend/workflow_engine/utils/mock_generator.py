"""
Mock Data Generator - Schema-aware mock data generation for preview mode.

Uses the jsf (JSON Schema Faker) library with lorem-text for traditional
Lorem Ipsum text generation. Provides deterministic output via seeding
for consistent previews.

jsf automatically honors JSON Schema constraints including:
- Arrays: minItems, maxItems, uniqueItems
- Numbers: minimum, maximum, exclusiveMinimum, exclusiveMaximum, multipleOf
- Strings: minLength, maxLength, pattern, format
- Enums: picks from enum values

Libraries:
- jsf: https://github.com/ghandic/jsf - JSON Schema to fake data
- lorem-text: https://pypi.org/project/lorem-text/ - Lorem ipsum generator
"""

from typing import Any, Dict, Optional
import logging
import random
import re

from jsf import JSF
from lorem_text import lorem

logger = logging.getLogger(__name__)

# Default seed for deterministic mock data
DEFAULT_SEED = 42


class LoremFaker:
    """
    Faker-compatible wrapper around lorem-text for JSF integration.
    
    JSF expects a Faker instance with methods like sentence(), paragraph(), etc.
    This class provides those methods using lorem-text for real Lorem Ipsum.
    """
    
    def __init__(self, seed: Optional[int] = None):
        if seed is not None:
            random.seed(seed)
    
    def seed(self, seed: int) -> None:
        """Set random seed for reproducibility."""
        random.seed(seed)
    
    def sentence(self, nb_words: int = 10, variable_nb_words: bool = True) -> str:
        """Generate a lorem ipsum sentence."""
        return lorem.sentence()
    
    def sentences(self, nb: int = 3) -> list:
        """Generate multiple sentences."""
        return [lorem.sentence() for _ in range(nb)]
    
    def paragraph(self, nb_sentences: int = 3, variable_nb_sentences: bool = True) -> str:
        """Generate a lorem ipsum paragraph."""
        return lorem.paragraphs(1)
    
    def paragraphs(self, nb: int = 3) -> list:
        """Generate multiple paragraphs."""
        return [lorem.paragraphs(1) for _ in range(nb)]
    
    def text(self, max_nb_chars: int = 200) -> str:
        """Generate lorem ipsum text up to max_nb_chars."""
        text = lorem.paragraphs(1)
        if len(text) > max_nb_chars:
            # Truncate at word boundary
            text = text[:max_nb_chars].rsplit(' ', 1)[0]
        return text
    
    def word(self) -> str:
        """Generate a single lorem word."""
        return lorem.words(1)
    
    def words(self, nb: int = 3, unique: bool = False) -> list:
        """Generate multiple words."""
        words_str = lorem.words(nb)
        return words_str.split()
    
    # Additional methods JSF might call
    def name(self) -> str:
        """Generate a fake name (uses lorem words)."""
        return lorem.words(2).title()
    
    def first_name(self) -> str:
        """Generate a fake first name."""
        return lorem.words(1).title()
    
    def last_name(self) -> str:
        """Generate a fake last name."""
        return lorem.words(1).title()
    
    def email(self) -> str:
        """Generate a fake email."""
        word = lorem.words(1).lower()
        return f"{word}@example.com"
    
    def url(self) -> str:
        """Generate a fake URL."""
        word = lorem.words(1).lower()
        return f"https://example.com/{word}"
    
    def pyint(self, min_value: int = 0, max_value: int = 100) -> int:
        """Generate a random integer."""
        return random.randint(min_value, max_value)
    
    def pyfloat(self, min_value: float = 0, max_value: float = 100) -> float:
        """Generate a random float."""
        return round(random.uniform(min_value, max_value), 2)
    
    def pybool(self) -> bool:
        """Generate a random boolean."""
        return random.choice([True, False])
    
    def date(self) -> str:
        """Generate a fake date."""
        return "2025-01-15"
    
    def date_time(self) -> str:
        """Generate a fake datetime."""
        return "2025-01-15T10:30:00Z"


def generate_mock_from_schema(
    schema: Dict[str, Any],
    seed: Optional[int] = DEFAULT_SEED,
    input_context: Any = None,
) -> Any:
    """
    Generate mock data that conforms to a JSON schema.

    Uses the jsf library which automatically honors schema constraints:
    - Arrays: minItems, maxItems, uniqueItems
    - Numbers: minimum, maximum, exclusiveMinimum, exclusiveMaximum, multipleOf
    - Strings: minLength, maxLength, pattern, format
    - Enums: picks from enum values

    Output is deterministic when seed is provided.

    Args:
        schema: JSON Schema definition
        seed: Random seed for deterministic output (default: 42)

    Returns:
        Mock data matching the schema structure with lorem ipsum text

    Example:
        schema = {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "score": {"type": "integer", "minimum": 1, "maximum": 10}
                }
            },
            "minItems": 3,
            "maxItems": 5
        }

        result = generate_mock_from_schema(schema)
        # Returns 3-5 items, each with score between 1-10
    """
    try:
        # Primary path: keep custom lorem faker behavior for preview readability.
        lorem_faker = LoremFaker(seed=seed)
        context = {
            'faker': lorem_faker,
        }
        faker = JSF(schema, context=context)
        return faker.generate()
    except Exception as e:
        logger.warning(f"Failed to generate mock from schema: {e}")

        # Secondary path: JSF without custom context can avoid deepcopy/pickle
        # issues triggered by some faker/context internals.
        try:
            faker = JSF(schema)
            return faker.generate()
        except Exception as plain_e:
            logger.warning(f"Failed plain JSF mock generation: {plain_e}")

        # Final fallback that still attempts to honor schema constraints.
        if seed is not None:
            random.seed(seed)
        return _generate_fallback_from_schema(schema, input_context=input_context)


def _extract_enum_values_for_id(items_schema: Dict[str, Any]) -> tuple[str, list[Any]]:
    """Extract enum values from id-like fields in array item schema."""

    if not isinstance(items_schema, dict):
        return "", []

    schema_type = items_schema.get("type")
    properties = items_schema.get("properties", {})
    if schema_type == "object" and isinstance(properties, dict):
        for key in ("id", "item_id", "concept_id"):
            prop = properties.get(key)
            if isinstance(prop, dict) and isinstance(prop.get("enum"), list):
                vals = [v for v in prop.get("enum", []) if v is not None]
                if vals:
                    return key, vals

        for key, prop in properties.items():
            if isinstance(prop, dict) and isinstance(prop.get("enum"), list):
                vals = [v for v in prop.get("enum", []) if v is not None]
                if vals:
                    return key, vals

    for branch_key in ("allOf", "anyOf", "oneOf"):
        branches = items_schema.get(branch_key)
        if isinstance(branches, list):
            for branch in branches:
                name, values = _extract_enum_values_for_id(branch)
                if values:
                    return name, values

    return "", []


def _extract_ids_from_context(value: Any) -> list[str]:
    """Extract candidate IDs from prompt/context payloads."""

    collected_texts: list[str] = []

    def collect(node: Any) -> None:
        if node is None:
            return
        if isinstance(node, str):
            collected_texts.append(node)
            return
        if isinstance(node, dict):
            for item in node.values():
                collect(item)
            return
        if isinstance(node, list):
            for item in node:
                collect(item)

    collect(value)

    id_patterns = [
        re.compile(r'"id"\s*:\s*"([^"]+)"'),
        re.compile(r"'id'\s*:\s*'([^']+)'")
    ]

    ids: list[str] = []
    seen = set()
    for text in collected_texts:
        for pattern in id_patterns:
            for match in pattern.findall(text):
                candidate = match.strip()
                if candidate and candidate not in seen:
                    seen.add(candidate)
                    ids.append(candidate)

    return ids


def _generate_summaries_fallback(
    schema: Dict[str, Any],
    input_context: Any,
) -> Optional[Dict[str, Any]]:
    """Generate ID-preserving summaries payload for enrichment workflows."""

    if schema.get("type") != "object":
        return None

    properties = schema.get("properties", {})
    summaries_schema = properties.get("summaries") if isinstance(properties, dict) else None
    if not isinstance(summaries_schema, dict) or summaries_schema.get("type") != "array":
        return None

    item_schema = summaries_schema.get("items", {})
    item_props = item_schema.get("properties", {}) if isinstance(item_schema, dict) else {}
    required_fields = {"id", "generated_summary", "subject_framing"}
    if not isinstance(item_props, dict) or not required_fields.issubset(set(item_props.keys())):
        return None

    ids = _extract_ids_from_context(input_context)
    if not ids:
        return None

    return {
        "summaries": [
            {
                "id": item_id,
                "generated_summary": generate_lorem_sentence(),
                "subject_framing": generate_lorem_sentence(),
            }
            for item_id in ids
        ]
    }


def _generate_fallback_from_schema(
    schema: Dict[str, Any],
    input_context: Any = None,
) -> Any:
    """
    Simple fallback mock generator when jsf fails.
    Also honors schema constraints like minItems, maxItems, minimum, maximum.

    Args:
        schema: JSON Schema definition

    Returns:
        Basic mock data matching schema structure and constraints
    """
    summaries_payload = _generate_summaries_fallback(schema, input_context)
    if summaries_payload is not None:
        return summaries_payload

    schema_type = schema.get('type', 'string')

    if schema_type == 'string':
        if 'enum' in schema:
            return schema['enum'][0] if schema['enum'] else 'mock_value'

        min_len = schema.get('minLength', 0)
        max_len = schema.get('maxLength', 200)

        # Generate sentence and trim/pad to fit constraints
        text = generate_lorem_sentence()
        if len(text) < min_len:
            # Pad with more text
            while len(text) < min_len:
                text += ' ' + lorem.words(1)
        if len(text) > max_len:
            text = text[:max_len]
        return text

    elif schema_type == 'number':
        minimum = schema.get('minimum', 0)
        maximum = schema.get('maximum', 100)
        exclusive_min = schema.get('exclusiveMinimum')
        exclusive_max = schema.get('exclusiveMaximum')

        if isinstance(exclusive_min, (int, float)):
            minimum = exclusive_min + 0.1
        elif exclusive_min is True:
            minimum = minimum + 0.1

        if isinstance(exclusive_max, (int, float)):
            maximum = exclusive_max - 0.1
        elif exclusive_max is True:
            maximum = maximum - 0.1

        return round(random.uniform(minimum, maximum), 2)

    elif schema_type == 'integer':
        minimum = schema.get('minimum', 0)
        maximum = schema.get('maximum', 100)
        exclusive_min = schema.get('exclusiveMinimum')
        exclusive_max = schema.get('exclusiveMaximum')

        if isinstance(exclusive_min, (int, float)):
            minimum = int(exclusive_min) + 1
        elif exclusive_min is True:
            minimum = minimum + 1

        if isinstance(exclusive_max, (int, float)):
            maximum = int(exclusive_max) - 1
        elif exclusive_max is True:
            maximum = maximum - 1

        return random.randint(minimum, maximum)

    elif schema_type == 'boolean':
        return True

    elif schema_type == 'array':
        items_schema = schema.get('items', {'type': 'string'})
        min_items = schema.get('minItems')
        max_items = schema.get('maxItems')

        # If item objects expose enum IDs, generate one item per enum value so
        # downstream joins (e.g. enrich by id) have complete coverage.
        enum_prop_name, enum_values = _extract_enum_values_for_id(items_schema)

        if min_items is None and max_items is None:
            if enum_values:
                count = len(enum_values)
            else:
                count = random.randint(2, 3)
        else:
            min_count = int(min_items if min_items is not None else 0)
            max_count = int(max_items if max_items is not None else max(min_count, 3))
            if max_count < min_count:
                max_count = min_count
            count = random.randint(min_count, max_count)

        result = [_generate_fallback_from_schema(items_schema) for _ in range(count)]

        if enum_values and enum_prop_name:
            for idx, item in enumerate(result):
                if isinstance(item, dict):
                    item[enum_prop_name] = enum_values[idx % len(enum_values)]

        return result

    elif schema_type == 'object':
        obj = {}
        properties = schema.get('properties', {})
        for prop_name, prop_schema in properties.items():
            obj[prop_name] = _generate_fallback_from_schema(prop_schema)
        return obj

    elif schema_type == 'null':
        return None

    # Fallback for unknown types
    return 'mock_value'


def generate_lorem_text(sentences: int = 2) -> str:
    """
    Generate lorem ipsum text.

    Args:
        sentences: Number of sentences to generate (approximated via paragraphs)

    Returns:
        Lorem ipsum text string
    """
    if sentences <= 1:
        return lorem.sentence()
    return lorem.paragraphs(1)


def generate_lorem_sentence() -> str:
    """
    Generate a single lorem ipsum sentence.

    Returns:
        Single lorem ipsum sentence
    """
    return lorem.sentence()


def generate_lorem_word() -> str:
    """
    Generate a single lorem ipsum word.

    Returns:
        Single lorem ipsum word
    """
    return lorem.words(1)


def generate_lorem_words(count: int = 3) -> str:
    """
    Generate multiple lorem ipsum words as a string.

    Args:
        count: Number of words to generate

    Returns:
        Space-separated lorem ipsum words
    """
    return lorem.words(count)
