# Technical Debt Tracker

This file tracks known design issues and technical debt that need to be addressed in future refactoring sessions.

---

## 1. InteractionRequest Flat Structure Problem

**Date Identified:** 2024-12-24
**Severity:** Medium
**Status:** Open

### Problem

The `InteractionRequest` in `contracts/interactions.py` is a flat dataclass containing fields for ALL interaction types:

```python
@dataclass
class InteractionRequest:
    # Common fields
    interaction_type: InteractionType
    interaction_id: str
    title: str = ""
    prompt: str = ""

    # SELECT_FROM_LIST specific
    options: List[SelectOption] = ...
    min_selections: int = 1
    max_selections: int = 1

    # TEXT_INPUT specific
    multiline: bool = False
    placeholder: str = ""

    # CONFIRM specific
    yes_label: str = "Yes"
    no_label: str = "No"

    # FILE_DOWNLOAD specific
    file_content: Any = None
    file_name: str = ""
    ...
```

### Impact

1. **Redundant Data in API Calls**: Every interaction request serializes ALL fields, even irrelevant ones. A simple CONFIRM interaction still sends `file_content`, `multiline`, `options`, etc. with default values.

2. **Maintenance Burden**: Multiple places must stay in sync when adding new interaction types:
   - `contracts/interactions.py` - `InteractionRequest` and `InteractionResponse` dataclasses
   - `server/api/models.py` - `ApiInteractionRequest`, `InteractionResponseData` Pydantic models, `ApiInteractionType` enum
   - `server/api/workflow_processor.py` - `_serialize_interaction_request()` method
   - `server/api/workflow_processor.py` - `EngineInteractionResponse` construction (line ~878)
   - `tui/workflow_runner.py` - `_convert_dict_to_engine_request()` function

3. **Easy to Miss Fields**: The FILE_DOWNLOAD bugs occurred because fields were added to `contracts/interactions.py` but not propagated to:
   - `_serialize_interaction_request()` - caused request fields not to be sent via SSE
   - `ApiInteractionType` enum - caused serialization error
   - `_convert_dict_to_engine_request()` type_map - caused wrong strategy selection
   - `EngineInteractionResponse` construction - caused response fields (file_written, file_path, file_error) not passed to module

### Files Affected

- `contracts/interactions.py` - Line 39-97
- `server/api/models.py` - `ApiInteractionRequest` class, `ApiInteractionType` enum
- `server/api/workflow_processor.py` - `_serialize_interaction_request()` method
- `tui/workflow_runner.py` - `_convert_dict_to_engine_request()` function

### Suggested Fix

Consider one of these approaches:

**Option A: Union/Discriminated Types**
```python
@dataclass
class TextInputRequest:
    interaction_type: Literal[InteractionType.TEXT_INPUT]
    multiline: bool = False
    placeholder: str = ""
    ...

@dataclass
class FileDownloadRequest:
    interaction_type: Literal[InteractionType.FILE_DOWNLOAD]
    file_content: Any
    file_name: str
    ...

InteractionRequest = Union[TextInputRequest, ConfirmRequest, ...]
```

**Option B: Nested Type-Specific Data**
```python
@dataclass
class InteractionRequest:
    interaction_type: InteractionType
    interaction_id: str
    # Common fields only
    title: str = ""
    prompt: str = ""
    # Type-specific data in a dict/TypedDict
    type_data: Dict[str, Any] = field(default_factory=dict)
```

**Option C: Auto-serialization from dataclass**
Use `dataclasses.asdict()` or similar to automatically serialize all fields, eliminating the manual `_serialize_interaction_request()` method.

---

## 2. WebUI ux_nudge Not Yet Implemented

**Date Identified:** 2024-12-31
**Severity:** Low
**Status:** Open

### Problem

The `ux_nudge` schema property is defined in types but not used for view selection in WebUI structured select components. Currently:
- `UxNudge` type exists with values: `"list" | "table" | "cards" | "compact" | "dropdown"`
- `ux_nudge` property exists in `SchemaProperty` type
- Schema files can specify `ux_nudge: "table"` (e.g., `music_options_display_schema.json`)
- But WebUI ignores it - users manually pick between cards/list variants

### Impact

1. **No table view**: When `ux_nudge: "table"` is specified, data still renders as list/cards instead of a proper table
2. **Manual variant selection**: Users must choose view variant instead of schema driving the optimal display
3. **Inconsistent with TUI**: TUI may handle ux_nudge differently, causing UX disparity

### Files Affected

- `webui/src/components/workflow/interactions/structured-select/types.ts` - `UxNudge` type defined
- `webui/src/components/workflow/interactions/structured-select/index.ts` - Variant selection logic
- `webui/src/components/workflow/interactions/StructuredSelectInteraction.tsx` - Component that uses variants

### Suggested Fix

1. **Add table view component**: Create `StructuredSelectTableControlled.tsx` that renders items in an HTML table using `display_components` as column headers
2. **Auto-select variant from ux_nudge**: When `ux_nudge` is specified in schema, use it to auto-select the appropriate variant:
   - `"table"` → StructuredSelectTableControlled
   - `"cards"` → StructuredSelectCardsControlled
   - `"list"` → StructuredSelectListControlled
   - `"compact"` / `"dropdown"` → Future components
3. **Allow override**: Let users override the auto-selected variant if needed

---

## Template for New Issues

```markdown
## [NUMBER]. [TITLE]

**Date Identified:** YYYY-MM-DD
**Severity:** Critical/High/Medium/Low
**Status:** Open/In Progress/Resolved

### Problem
[Describe the issue]

### Impact
[List consequences]

### Files Affected
[List specific files and line numbers]

### Suggested Fix
[Propose solutions]
```
