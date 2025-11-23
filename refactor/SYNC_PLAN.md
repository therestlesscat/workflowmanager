# Refactored Code Synchronization Plan

## Overview
This document outlines all changes needed to sync the refactored code with the original workflow_processor.py

## Changes Made So Far

### 1. ✅ COMPLETED: AI Config Path Resolution
**File:** `refactor/main.py`
**Change:** Added logic to resolve ai-config path (absolute or relative to project_folder)
```python
# Lines 149-153
ai_config_path = args.ai_config
if not os.path.isabs(ai_config_path):
    ai_config_path = os.path.join(args.project_folder, ai_config_path)
```
Updated `create_ai_provider()` to accept and use `ai_config_path` parameter.

---

## Pending Changes

### 2. API Provider Methods
**Files:** `refactor/api/openai_provider.py`, `refactor/api/claude_provider.py`, `refactor/api/base_provider.py`

#### Missing Methods in OpenAIProvider:
1. `get_provider_name()` - Returns provider name with API type info
2. `make_request()` - HTTP request wrapper with retry logic
3. `_log_request()` - Debug logging for API requests
4. `_log_response()` - Debug logging for API responses
5. `_call_chat_completions_api()` - Chat completions specific logic
6. `_call_responses_api()` - Responses API specific logic (if enabled)

#### Missing Methods in ClaudeProvider:
1. `get_provider_name()` - Returns "Claude (Anthropic)"
2. `make_request()` - HTTP request wrapper
3. `_log_request()` - Debug logging for requests
4. `_log_response()` - Debug logging for responses

#### Base Provider Updates:
1. Add `get_provider_name()` as abstract method
2. Add common logging utilities

---

### 3. Display Formatter Methods
**File:** `refactor/core/display_formatter.py`

#### Missing Methods:
1. `_hex_to_ansi_swatch()` - Convert HEX color to ANSI colored block
2. `_strip_ansi_codes()` - Remove ANSI codes from string
3. `_pad_with_ansi()` - Pad string while preserving ANSI codes
4. `display_color_themes()` - Display color theme table (Step 7)
5. `encode_image_to_base64()` - Base64 encode images for API

**Usage:** Step 7 color palette selection needs these for terminal color display

---

### 4. Workflow Processing Methods
**File:** `refactor/workflow_orchestrator.py` or new `refactor/core/workflow_utils.py`

#### Missing Methods:
1. `_sanitize_text()` - Text sanitization for file export
2. `_process_file_export_step()` - File export with sanitization
3. `_process_validation_step()` - Validation step handling
4. Additional helper methods for Step 8 file export

---

### 5. Test Updates

#### Files to Update:
1. `refactor/tests/test_api_providers.py` (NEW)
   - Test `get_provider_name()`
   - Test request/response logging
   - Test make_request() retry logic

2. `refactor/tests/test_display_formatter.py`
   - Test color ANSI methods
   - Test image encoding
   - Test color theme display

3. `refactor/tests/test_workflow_utils.py` (NEW)
   - Test text sanitization
   - Test file export
   - Test validation step

4. `refactor/tests/test_integration_aiconfig.py` (NEW)
   - Test ai-config path resolution (relative)
   - Test ai-config path resolution (absolute)
   - Test fallback to default

5. Update existing chaos tests for new methods

---

## Implementation Order

1. ✅ AI config path resolution (DONE)
2. API Provider methods (get_provider_name, logging)
3. Display Formatter methods (color handling)
4. Workflow utils (sanitization, file export)
5. Unit tests for all new methods
6. Integration tests
7. Chaos tests
8. Final validation

---

## Testing Strategy

### Unit Tests
- Each new method gets dedicated test
- Mock external dependencies (API calls, file system)
- Test edge cases and error conditions

### Integration Tests
- Test end-to-end workflow with new features
- Test ai-config resolution in real scenarios
- Test color display in terminal
- Test file export with sanitization

### Chaos Tests
- Invalid ai-config paths
- Missing files
- Malformed data
- API failures
- Concurrent access issues

---

## Validation Checklist

Before marking complete:
- [ ] All methods from original are present in refactored
- [ ] All tests pass (unit + integration + chaos)
- [ ] No regressions in existing functionality
- [ ] Code style consistent with refactored codebase
- [ ] All files properly documented
- [ ] No security vulnerabilities introduced

---

## Questions for User

1. Should I add ALL methods from original, or only essential ones?
2. Are there any methods in original that are obsolete/deprecated?
3. Should logging methods be added to BaseAIProvider or kept per-provider?
4. Should workflow utils be in orchestrator or separate utils module?

---

## Ready to Proceed?

This plan outlines comprehensive synchronization. Reply "proceed" to start implementation, or provide feedback/modifications to the plan.
