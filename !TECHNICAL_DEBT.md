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

## 3. Templates Tab Should Show Workflow Versions

**Date Identified:** 2026-01-03
**Severity:** Low
**Status:** Open

### Problem

The Templates tab on the landing page (`WorkflowStartPage.tsx`) currently shows only workflow template names. Users cannot see or select from different versions of the same template.

### Desired Behavior

1. Show workflow versions instead of just templates in the dropdown
2. Format: `{template_name}-{created_at:yyyy-MM-dd'T'HH:mm:ss}` (local timezone)
3. Increase dropdown width to fit the longer format
4. Allow starting a workflow from a specific version (not just latest)

### Impact

1. Users can only start from the latest version of a template
2. No visibility into version history from the UI
3. Cannot reproduce runs from older versions

### Files Affected

- `webui/src/components/workflow/start/TemplateSelector.tsx` - Currently shows template names only
- `webui/src/lib/api.ts` - Needs `listWorkflowVersions()` method
- `server/api/workflow_api.py` - Needs `/workflow-versions` endpoint
- `server/api/workflow_api.py` - Start endpoint needs to accept `workflow_version_id` parameter

### Suggested Fix

1. Add `/workflow-versions` endpoint that joins `workflow_versions` with `workflow_templates` to get version list with template names
2. Modify `/workflow/start` endpoint to accept optional `workflow_version_id` - if provided, use that specific version instead of latest
3. Update `TemplateSelector` to fetch versions and display with new format
4. Widen the Select dropdown to accommodate longer version strings

---

## 4. WebUI ui/ Folder Uses Kebab-Case File Names

**Date Identified:** 2026-01-05
**Severity:** Low
**Status:** Open

### Problem

The `webui/src/components/ui/` folder uses kebab-case file naming (e.g., `button.tsx`, `scroll-area.tsx`) because these are shadcn/ui components copied from the shadcn library. However, all other component folders in the project use PascalCase (e.g., `WorkflowSidebar.tsx`, `InteractionPanel.tsx`).

This creates ambiguity when adding new components:
- Generic UI components belong in `ui/` but the naming convention doesn't match the rest of the project
- Developers must remember different conventions for different folders
- New components that aren't from shadcn don't fit cleanly into the kebab-case convention

### Impact

1. **Inconsistent naming**: Two different naming conventions in the same project
2. **Decision fatigue**: Unclear where new generic components should go and what naming to use
3. **Import confusion**: Some imports use kebab-case paths, others use PascalCase

### Files Affected

All files in `webui/src/components/ui/`:
- `accordion.tsx` → `Accordion.tsx`
- `alert.tsx` → `Alert.tsx`
- `badge.tsx` → `Badge.tsx`
- `button.tsx` → `Button.tsx`
- `card.tsx` → `Card.tsx`
- `checkbox.tsx` → `Checkbox.tsx`
- `collapsible.tsx` → `Collapsible.tsx`
- `dialog.tsx` → `Dialog.tsx`
- `dropdown-menu.tsx` → `DropdownMenu.tsx`
- `input.tsx` → `Input.tsx`
- `json-tree-view.tsx` → `JsonTreeView.tsx`
- `label.tsx` → `Label.tsx`
- `popover.tsx` → `Popover.tsx`
- `progress.tsx` → `Progress.tsx`
- `radio-group.tsx` → `RadioGroup.tsx`
- `scroll-area.tsx` → `ScrollArea.tsx`
- `select.tsx` → `Select.tsx`
- (and any other files in this folder)

### Suggested Fix

1. Rename all files in `ui/` folder to PascalCase
2. Update all imports across the codebase (use find/replace)
3. Update `components.json` if shadcn CLI uses it for file paths
4. Document that all components use PascalCase regardless of origin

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
