# Debug Logging Enhancement

**Date:** 2025-11-13
**Status:** ✅ Complete (Updated with enhanced formatting and token usage)

---

## Overview

Added comprehensive debug logging to both OpenAI and Claude API providers with:
- AI configuration logging (without API keys)
- Request body logging with formatting
- **Response logging with automatic JSON indentation**
- **Token usage logging with all usage metrics**

---

## Changes Implemented

### 1. AI Configuration Logging (on initialization)

Both providers now log the AI configuration (without sensitive API keys) when initialized.

**Location:** `__init__()` method in both providers

**Example Output:**
```
DEBUG AI Config: {
  "use_responses_api": false,
  "custom_field": "test_value"
}
DEBUG Model: gpt-4o
```

### 2. Request Body Logging (before each API call)

Both providers log the complete request payload before making API calls.

**Location:** `call_api()` method in both providers

**OpenAI Example:**
```
DEBUG API Request: {
  "model": "gpt-4o",
  "messages": [
    {
      "role": "user",
      "content": "Hello"
    }
  ],
  "response_format": {
    "type": "json_object"
  }
}
```

**Claude Example:**
```
DEBUG API Request: {
  "model": "claude-3-5-sonnet-20241022",
  "max_tokens": 4096,
  "system": "You are helpful",
  "messages": [
    {
      "role": "user",
      "content": "Hello"
    }
  ]
}
```

### 3. Response Logging (after each API call)

Both providers log the response content with **automatic formatting**:
- **JSON responses**: Automatically detected and formatted with 2-space indentation for easy reading
- **Plain text responses**: Logged as-is without modification

**Location:** `call_api()` method in both providers

**JSON Response Example:**
```
DEBUG API Response:
{
  "status": "success",
  "data": {
    "key": "value",
    "nested": {
      "field": "data"
    }
  }
}
```

**Plain Text Response Example:**
```
DEBUG API Response: This is a plain text response from the API.
```

### 4. Token Usage Logging (after each API call)

Both providers log detailed token usage information from each API response.

**Location:** `call_api()` method in both providers

**OpenAI Token Usage Example:**
```
DEBUG Token Usage:
{
  "completion_tokens": 150,
  "prompt_tokens": 50,
  "total_tokens": 200,
  "completion_tokens_details": {...},
  "prompt_tokens_details": {...}
}
```

**Claude Token Usage Example:**
```
DEBUG Token Usage:
{
  "input_tokens": 45,
  "output_tokens": 120
}
```

**Features:**
- Logs all token fields from the API response
- Includes additional fields like token details if available
- Formatted with 2-space indentation for readability

---

## Files Modified

1. **`refactor/api/openai_provider.py`**
   - Added `import json` for formatting debug logs
   - Added AI config logging in `__init__()` - logs config without API keys
   - Added request logging before API call - logs full request payload
   - Added response logging with automatic JSON formatting
   - Added token usage logging with all usage metrics

2. **`refactor/api/claude_provider.py`**
   - Added `import json` for formatting debug logs
   - Added AI config logging in `__init__()` - logs config without API keys
   - Added request logging before API call - logs full request payload
   - Added response logging with automatic JSON formatting
   - Added token usage logging with all usage metrics

---

## Security Considerations

- **API keys are NOT logged** - The config logging explicitly filters out any `api_key` field
- Only the configuration structure and non-sensitive values are logged
- API responses are logged, so ensure your logger's debug level is appropriately configured in production

---

## Usage

Debug logs will only appear when:
1. A logger is provided to the provider
2. The logger's level is set to DEBUG or lower

**Example:**
```python
import logging

# Setup logger with DEBUG level
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)
handler = logging.StreamHandler()
handler.setLevel(logging.DEBUG)
formatter = logging.Formatter('%(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)

# Create provider with logger
from api.openai_provider import OpenAIProvider
provider = OpenAIProvider(model="gpt-4o", logger=logger, config={})
```

---

## Testing

All existing tests continue to pass:

```bash
cd d:/openai/refactor
python -m pytest tests/test_api_providers.py -v
# Result: 9 passed in 0.54s
```

**Manual Verification:**
- ✅ Config logging on initialization (without API keys)
- ✅ Request logging before API calls (with formatting)
- ✅ Response logging with automatic JSON indentation
- ✅ Token usage logging with all metrics
- ✅ Plain text responses logged correctly
- ✅ API keys excluded from logs
- ✅ All formatting uses 2-space indentation
- ✅ Works with both OpenAI and Claude providers

---

## Benefits

1. **Improved Debugging** - Complete visibility into API interactions
2. **Request Tracking** - Full request payload logged for troubleshooting
3. **Response Inspection** - Responses automatically formatted for readability
4. **Token Usage Monitoring** - Track token consumption for each API call
5. **Smart Formatting** - JSON responses automatically indented, plain text preserved
6. **Configuration Validation** - Verify settings at runtime
7. **Security** - API keys automatically excluded from logs
8. **Easy Reading** - Consistent 2-space indentation for all structured data

---

## Example Debug Session

```
DEBUG AI Config: {
  "use_responses_api": false
}
DEBUG Model: gpt-4o
INFO  Step 1: Executing...
DEBUG API Request: {
  "model": "gpt-4o",
  "messages": [
    {"role": "user", "content": "Generate a video prompt"}
  ]
}
DEBUG API Response: A cinematic video showing...
INFO  Step 1: Complete
```

---

## Backward Compatibility

✅ **Fully backward compatible**
- Existing code continues to work without changes
- Debug logging only activates when a logger is provided
- No breaking changes to API or behavior

---

**Generated:** 2025-11-13
**Validated:** All tests passing
**Status:** Production ready ✅
