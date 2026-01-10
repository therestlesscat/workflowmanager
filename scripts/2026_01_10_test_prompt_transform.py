"""
Test script to run transform.query module against s2pd.json data
using the actual module implementation.

This version combines data + schema to preserve display_labels.
"""
import sys
import json
sys.path.insert(0, '/mnt/d/dev/wm-dev/server')

from modules.transform.query import QueryModule

# Load data
with open('s2pd.json', 'r') as f:
    raw_data = json.load(f)

generated_prompts = raw_data['generated_prompts']

# Load display schemas (simulating the merged dynamic schema)
# In real workflow, this would be state.dynamic_image_display_schema
display_schema = {
    "type": "object",
    "properties": {
        "prompts": {
            "type": "object",
            "display": True,
            "properties": {
                "sora": {
                    "type": "object",
                    "display": True,
                    "display_label": "Sora (2.0 & 1.0)",
                    "properties": {
                        "sora_1": {"type": "string", "display": True, "display_label": "Sora 1.0"},
                        "sora_2": {"type": "string", "display": True, "display_label": "Sora 2.0"}
                    }
                },
                "leonardo": {
                    "type": "object",
                    "display": True,
                    "display_label": "Leonardo & Phoenix",
                    "properties": {
                        "phoenix_1_0": {"type": "string", "display": True, "display_label": "Phoenix 1.0"},
                        "anime_xl": {"type": "string", "display": True, "display_label": "Anime XL"}
                    }
                },
                "midjourney": {
                    "type": "object",
                    "display": True,
                    "display_label": "Midjourney (Weighted & Prose)",
                    "properties": {
                        "prompt_a": {
                            "type": "object",
                            "display": True,
                            "display_label": "Prompt A (Weighted)",
                            "display_format": "{{ subject }}::3 {{ environment }}::2"
                        },
                        "prompt_b": {
                            "type": "object",
                            "display": True,
                            "display_label": "Prompt B (Weighted)",
                            "display_format": "{{ subject }}::3 {{ environment }}::2"
                        },
                        "prompt_a_prose": {"type": "string", "display": True, "display_label": "Prompt A (Prose)"},
                        "prompt_b_prose": {"type": "string", "display": True, "display_label": "Prompt B (Prose)"}
                    }
                },
                "stable_diffusion": {
                    "type": "object",
                    "display": True,
                    "display_label": "Stable Diffusion (3 variants)",
                    "properties": {
                        "prompt_a": {"type": "string", "display": True, "display_label": "Prompt A"},
                        "prompt_b": {"type": "string", "display": True, "display_label": "Prompt B"},
                        "prompt_c": {"type": "string", "display": True, "display_label": "Prompt C (Negative)"}
                    }
                }
            }
        }
    }
}

# Combine data and schema into single input document
data = [{
    "data": generated_prompts,
    "schema": display_schema
}]

# Pipeline to transform nested objects to section-list array WITH display labels from schema
pipeline = [
    # Convert both data.prompts and schema.properties.prompts.properties to arrays
    {
        "$project": {
            "data_groups": {"$objectToArray": "$data.prompts"},
            "schema_groups": {"$objectToArray": "$schema.properties.prompts.properties"}
        }
    },
    # Unwind data groups
    {"$unwind": "$data_groups"},
    # Find matching schema for each data group
    {
        "$addFields": {
            "matching_schema": {
                "$arrayElemAt": [
                    {
                        "$filter": {
                            "input": "$schema_groups",
                            "as": "sg",
                            "cond": {"$eq": ["$$sg.k", "$data_groups.k"]}
                        }
                    },
                    0
                ]
            }
        }
    },
    # Project with group-level display_label from schema
    {
        "$project": {
            "_id": 0,
            "group_key": "$data_groups.k",
            "group_label": {"$ifNull": ["$matching_schema.v.display_label", "$data_groups.k"]},
            "prompts_data": {"$objectToArray": "$data_groups.v"},
            "prompts_schema": {"$objectToArray": {"$ifNull": ["$matching_schema.v.properties", {}]}}
        }
    },
    # Map prompts with their display labels and display_format
    {
        "$project": {
            "group_key": 1,
            "group_label": 1,
            "prompts": {
                "$map": {
                    "input": "$prompts_data",
                    "as": "p",
                    "in": {
                        "$let": {
                            "vars": {
                                "matched": {
                                    "$arrayElemAt": [
                                        {
                                            "$filter": {
                                                "input": "$prompts_schema",
                                                "as": "ps",
                                                "cond": {"$eq": ["$$ps.k", "$$p.k"]}
                                            }
                                        },
                                        0
                                    ]
                                }
                            },
                            "in": {
                                "key": "$$p.k",
                                "label": {"$ifNull": ["$$matched.v.display_label", "$$p.k"]},
                                "display_format": "$$matched.v.display_format",
                                "data": "$$p.v"
                            }
                        }
                    }
                }
            }
        }
    }
]

# Create mock context
class MockLogger:
    def debug(self, msg): print(f"[DEBUG] {msg}")
    def info(self, msg): print(f"[INFO] {msg}")
    def warning(self, msg): print(f"[WARN] {msg}")
    def error(self, msg): print(f"[ERROR] {msg}")

class MockContext:
    logger = MockLogger()

# Execute using actual module
module = QueryModule()
inputs = {
    "data": data,
    "pipeline": pipeline
}

result = module.execute(inputs, MockContext())

# Write full JSON to file
output_file = 's2pd_transformed.json'
with open(output_file, 'w') as f:
    json.dump(result['result'], f, indent=2, default=str)
print(f"Output written to: {output_file}")
