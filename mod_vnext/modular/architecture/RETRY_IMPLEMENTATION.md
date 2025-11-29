# Retry Feature Implementation Plan

## Status: Ready to implement

## Workflow JSON Format
```json
{
  "module_id": "api.openai",
  "inputs": {
    "prompt": "$state.aesthetic_concepts_prompt",
    "model": "gpt-4o",
    "temperature": 0.8
  },
  "retryable": {
    "enabled": true,
    "modifiable_params": ["temperature", "prompt_suffix"],
    "max_retries": 5
  }
}
```

## How It Works

1. Module executes normally
2. After execution, if `retryable.enabled = true`:
   - Show attempt number
   - Show history of all previous attempts (if any)
   - Ask user: "1) Accept  2) Retry with modifications"
3. If retry:
   - Show list of modifiable_params
   - User selects which params to modify
   - User enters new values
   - History tracks ALL previous values for those params
   - Module re-executes with modified params
4. Repeat until user accepts or max_retries reached

## History Tracking

All attempts tracked with:
- Attempt number
- All modifiable parameter values
- Module outputs

Example history display:
```
Previous attempts:
Attempt #1:
  temperature: 0.8
  prompt_suffix: (none)
Attempt #2:
  temperature: 0.9
  prompt_suffix: Make it more creative
```

## Implementation Files

### ✅ Created:
- `engine/retry_manager.py` - Retry logic and history tracking

### 🔨 Need to Update:
- `engine/workflow_manager.py` - Integrate retry into module execution
- Workflows can add `retryable` config to any module

## Next Steps

1. Update workflow_manager.py to import and use RetryManager
2. Update workflow_v2_proper.json to add retry config to aesthetic concepts API call
3. Test end-to-end retry flow

