"""
Create workflow.json with proper tabular data structure
"""
import json

# Load original workflow to get the data
with open('../workflow.json', 'r', encoding='utf-8') as f:
    original = json.load(f)

# Extract tone options
tone_options = original['steps'][0]['execution'][0]['user_input_parameters']['tone_selection']['options']

# Extract theme options
theme_options = original['steps'][0]['execution'][0]['user_input_parameters']['theme_selection']['options']

# Extract clarifiers
clarifiers_data = original['steps'][0]['execution'][0]['user_input_parameters']['clarifiers']
clarifiers = {}
for clarifier in clarifiers_data:
    param = clarifier['parameter']
    clarifiers[param] = clarifier['options']

# Build new workflow with tabular data in initial_state
workflow = {
    "workflow_id": "oms_video_generation",
    "name": "OMS Video Generation Workflow (Modular)",
    "description": "Complete video generation workflow recreated with modular architecture",
    "version": "2.0",
    "initial_state": {
        "workflow_name": "OMS Video Generator",
        "durations": [
            {"value": 15, "sentences_per_paragraph": 2},
            {"value": 30, "sentences_per_paragraph": 3},
            {"value": 60, "sentences_per_paragraph": 4}
        ],
        "tone_options": tone_options,
        "theme_options": theme_options,
        "clarifiers": clarifiers
    },
    "steps": []
}

# Add all steps (simplified - will be expanded)
workflow["steps"] = [
    {
        "step_id": "step1_user_input",
        "name": "Step 1: Gather User Input",
        "description": "Collect tone, theme, clarifiers, and duration from user",
        "comment": "User selection modules will display options from initial_state tabular data",
        "modules": []
    }
]

# Write workflow
with open('workflows/workflow_v2_proper.json', 'w', encoding='utf-8') as f:
    json.dump(workflow, f, indent=2, ensure_ascii=False)

print(f"Created workflow with:")
print(f"  - {len(tone_options)} tone options")
print(f"  - {len(theme_options)} theme options")
print(f"  - {len(clarifiers)} clarifier categories")
for param, options in clarifiers.items():
    print(f"    - {param}: {len(options)} options")
