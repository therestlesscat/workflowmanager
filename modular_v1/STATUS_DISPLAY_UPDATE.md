# Status Display Update - Session & Total Token Tracking

## New Features Added

### 1. **Separate Session and Total Token Tracking**

The status display now tracks two types of token usage:

- **Session Tokens**: Tokens used in the current workflow session (since last resume)
- **Total Tokens**: Cumulative tokens across all sessions (including previous resumes)

#### Display Format:
```
╭──────────────────────── OMS Video Generator ────────────────────────╮
│ Duration: 30s | Tones: Peaceful, Centered, Mindful                  │
│ Aesthetic: Golden Hour Serenity                                     │
│ Idea: Person reading by window                                      │
│ Session: 1,000 prompt | 500 completion | 1,500 total               │
│ Total: 12,602 prompt | 5,191 completion | 17,793 total             │
│ Current: Step 3 - Image → Video Prompt Generation                   │
╰──────────────────────────────────────────────────────────────────────╯
```

**Note**: Total row only appears when different from Session (i.e., when workflow has been resumed)

### 2. **State Persistence for Workflow Resume**

Status display state is now automatically saved to `workflow_resume.json` and restored on resume.

#### What's Saved:
- Duration
- Selected tones
- Aesthetic title & description
- Idea title & visual description
- **Total token counts** (cumulative)

#### What's NOT Saved:
- Session tokens (resets to 0 on each resume)
- Current step (will be set by workflow)

### 3. **New Methods**

#### `load_state(state_data: Dict)`
Load status display state from workflow resume data:
```python
display.load_state({
    'duration': 30,
    'tones': ['Peaceful', 'Mindful'],
    'aesthetic_title': 'Golden Hour',
    'total_prompt_tokens': 10000,
    'total_completion_tokens': 4000,
    'total_tokens': 14000
})
```

#### `get_state() -> Dict`
Get current state for saving to workflow resume:
```python
state = display.get_state()
# Returns: {'duration': 30, 'tones': [...], 'total_prompt_tokens': ..., ...}
```

#### `reset_session_tokens()`
Reset session tokens only (keeps total):
```python
display.reset_session_tokens()
# Session counters → 0
# Total counters → unchanged
```

#### `reset_all_tokens()`
Reset both session and total tokens:
```python
display.reset_all_tokens()
# Session counters → 0
# Total counters → 0
```

## Integration with Workflow

### Automatic State Saving

The `workflow_manager` automatically saves status display state to `workflow_resume.json`:

```json
{
  "workflow_path": "...",
  "completed_step_index": 1,
  "state_by_step": {...},
  "status_display": {
    "duration": 30,
    "tones": ["Peaceful", "Centered", "Mindful"],
    "aesthetic_title": "Golden Hour Serenity",
    "aesthetic_description": "...",
    "idea_title": "Person reading by window",
    "idea_visual": "...",
    "total_prompt_tokens": 12602,
    "total_completion_tokens": 5191,
    "total_tokens": 17793
  }
}
```

### Loading State on Resume

Use the `load_state` action in your workflow JSON to restore status display when resuming:

```json
{
  "module_id": "display.status_header",
  "inputs": {
    "action": "load_state",
    "state_data": "$resume.status_display"
  }
}
```

**Example workflow start with resume support:**

```json
{
  "modules": [
    {
      "module_id": "display.status_header",
      "inputs": {"action": "start"}
    },
    {
      "module_id": "display.status_header",
      "inputs": {
        "action": "load_state",
        "state_data": "$resume.status_display"
      },
      "condition": "$resume.status_display != null"
    }
  ]
}
```

## Token Tracking Behavior

### New Workflow (No Resume)
```
Session: 1,234 prompt | 567 completion | 1,801 total
(Total row not shown - same as session)
```

### Resumed Workflow - First API Call
```
Session: 500 prompt | 200 completion | 700 total
Total: 1,734 prompt | 767 completion | 2,501 total
```
- Session shows only new tokens from this session
- Total shows cumulative (previous 1,801 + new 700 = 2,501)

### Use Case: Multi-Session Workflow
1. **Session 1**: Run Steps 1-2, pause → Total: 5,000 tokens
2. **Session 2**: Resume, run Step 3 → Session: 3,000 | Total: 8,000
3. **Session 3**: Resume Step 2 for refinement → Session: 2,000 | Total: 10,000

This gives you visibility into:
- **Session**: How much this particular run is costing
- **Total**: Overall cost of the entire workflow across all iterations

## Color Coding

- **Session total**: Bold white
- **Total total**: Bold green (emphasizes cumulative cost)
- **Labels**: Cyan
- **Current step**: Yellow

## Module Actions Updated

### New Action: `load_state`

```json
{
  "module_id": "display.status_header",
  "inputs": {
    "action": "load_state",
    "state_data": {
      "duration": 30,
      "tones": ["Peaceful", "Mindful"],
      "aesthetic_title": "Golden Hour",
      "total_prompt_tokens": 10000,
      "total_completion_tokens": 4000,
      "total_tokens": 14000
    }
  }
}
```

## Testing

Run the updated test script:

```bash
cd modular
python test_status_display.py
```

This demonstrates:
- Session vs Total tracking
- State save/load
- Session reset while preserving totals

## Migration Notes

**No breaking changes!**

- Existing workflows continue to work
- If you don't use resume, only session tokens are shown
- If you do use resume but don't load state, it starts fresh
- Adding state loading is optional but recommended for better UX

## Summary

✅ Session tokens - current run only
✅ Total tokens - cumulative across resumes
✅ State persistence - automatic save/load
✅ Visual distinction - two rows when different
✅ Backwards compatible - no breaking changes
✅ Automatic integration - workflow_manager handles it
