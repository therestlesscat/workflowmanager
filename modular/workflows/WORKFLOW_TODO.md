# Workflow.json Issues to Fix

## Current Issues

### 1. Tabular Data Structure Needed
Currently, tone/theme/clarifiers are stored as concatenated strings in step 1:
```json
"options": [
  "1. Gratitude - Warm light, golden hue, gentle composition",
  ...
]
```

**Should be** tabular data in initial_state:
```json
"initial_state": {
  "tone_options": [
    {
      "id": 1,
      "label": "Gratitude",
      "description": "Warm light, golden hue, gentle composition"
    },
    ...
  ]
}
```

### 2. Module Enhancement Needed
The `user.select_from_list` module currently only accepts string arrays.

**Needs to be enhanced** to accept structured data:
```python
# Current interface
"options": ["string1", "string2"]

# Needed interface
"options_source": "$state.tone_options",
"display_format": "{{id}}. {{label}} - {{description}}"
```

### 3. Data Integrity
Original workflow.json has:
- **30 tone options** (currently workflow has all 30 ✓)
- **10 theme options** (currently workflow has all 10 ✓)
- **3 clarifiers** with 2 options each (currently workflow has all 3 ✓)

## Proposed Solution

1. Move all tabular data to `initial_state`
2. Create new module `user.select_from_table` or enhance existing module
3. Update step 1 to reference structured data
4. Save selected data properly (with id, label, description)

## Implementation Priority
- [ ] HIGH: Move data to initial_state as tabular
- [ ] HIGH: Create/enhance selection module to handle tabular data
- [ ] MEDIUM: Update all step references to use selected structured data
- [ ] LOW: Add data validation

---

**Note**: Current workflow.json has correct count of all options but needs restructuring for proper data handling.
