# Retry Improvements Implementation Plan

## Changes Needed

### 1. Filter temperature for o1 models (Line ~177-180)

**ADD AFTER** line 179 (`max_retries = retry_config.get('max_retries', 10)`):

```python
                # Filter parameters based on current model
                current_model = resolved_target_inputs.get('model', '')
                filtered_params = []
                for param in modifiable_params:
                    # Skip temperature for o1 models (they don't support it)
                    if param == 'temperature' and current_model.startswith('o1'):
                        continue
                    filtered_params.append(param)
                modifiable_params = filtered_params
                
                # Get feedback configuration
                feedback_config = retry_config.get('feedback', {})
                feedback_enabled = feedback_config.get('enabled', False)
```

### 2. Update workflow JSON to add feedback config

In `workflows/workflow_v2_proper.json`, change the retryable section (around line 379):

**FROM:**
```json
"retryable": {
  "enabled": true,
  "retry_module_index": 11,
  "modifiable_params": [
    "temperature",
    "prompt"
  ],
  "max_retries": 5
}
```

**TO:**
```json
"retryable": {
  "enabled": true,
  "retry_module_index": 11,
  "modifiable_params": [
    "temperature"
  ],
  "feedback": {
    "enabled": true,
    "template_variable": "retry_feedback",
    "display_label": "Provide guidance for regeneration"
  },
  "max_retries": 5
}
```

### 3. Update template to include feedback placeholder (Line 342)

In the prompt.template module (line 342), **ADD** `{{retry_feedback}}` to the template.

**FIND** this part of the template:
```
This 3:2 distribution is MANDATORY for every generation and must be maintained in all cases, including reruns. Do not deviate from this ratio.

Given the selected tone of {{tone_selection}}, theme of {{theme_selection}}, and clarifiers {{clarifiers}}, generate 5 distinct aesthetic concepts.
```

**CHANGE TO:**
```
This 3:2 distribution is MANDATORY for every generation and must be maintained in all cases, including reruns. Do not deviate from this ratio.

Given the selected tone of {{tone_selection}}, theme of {{theme_selection}}, and clarifiers {{clarifiers}}, generate 5 distinct aesthetic concepts.

{{retry_feedback}}
```

## Testing Without Full Implementation

You can test RIGHT NOW with just the JSON changes (#2 and #3). The workflow will:

1. Hide "prompt" from modifiable params (removed from list)
2. Show only "temperature" option
3. Template has placeholder ready (though feedback won't populate yet)

This lets you verify:
- Temperature filtering works (or doesn't if using gpt-4o)
- UI is cleaner without prompt option
- Template doesn't break with empty placeholder

Then we can add the Python code for actual feedback functionality.

Want to try this incremental approach?
