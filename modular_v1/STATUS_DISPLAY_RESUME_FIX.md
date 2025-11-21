# Status Display Resume Fix

## Problem

When resuming a workflow, the status display wasn't showing up because:
1. The status display start/update calls in Step 1 were skipped (since Step 1 was already complete)
2. No mechanism existed to restore the status display state from `workflow_resume.json`

## Solution

Integrated status display initialization directly into the `WorkflowManager` so it works for both fresh starts and resumes.

## Changes Made

### 1. `engine/workflow_manager.py` - Auto-initialization in `run()` method

```python
# Initialize status display
try:
    from engine.status_display import get_status_display
    display = get_status_display()
    display.start()

    # If resuming, load the saved status display state
    if resume_from_index is not None and hasattr(self, '_loaded_state'):
        if 'status_display' in self._loaded_state:
            display.load_state(self._loaded_state['status_display'])
            self.context.logger.debug("Status display state loaded from resume")
except Exception as e:
    # Silently fail if status display is not available
    self.context.logger.debug(f"Status display initialization failed: {e}")
```

**When this runs:**
- Always runs at workflow start (before any steps)
- Starts the display
- If resuming: loads all saved selections and token totals from `workflow_resume.json`

### 2. `engine/workflow_manager.py` - Store loaded state for access

```python
# In _check_and_resume() method, when user chooses to resume:
self._loaded_state = saved_state
```

This stores the complete saved state so the status display can access it during initialization.

### 3. `engine/workflow_manager.py` - Auto-update current step

```python
# In the step loop, before executing each step:
try:
    from engine.status_display import get_status_display
    display = get_status_display()
    display.set_current_step(step_id, step_name)
except Exception:
    pass
```

**Effect:** Current step indicator updates automatically as workflow progresses.

## How It Works Now

### Fresh Start:
1. Workflow starts
2. Status display initializes (empty)
3. Step 1 modules populate it with selections (duration, tones, theme, etc.)
4. Each step updates the current step indicator
5. Token counts accumulate automatically

### Resume:
1. Workflow starts
2. Status display initializes
3. **Automatically loads saved state:**
   - Duration
   - Tones
   - Theme
   - Brightness
   - Visual Style
   - Motion Strength
   - Aesthetic
   - Idea
   - Total token counts (from all previous sessions)
4. Skips completed steps
5. Starts at the next incomplete step
6. Current step indicator shows where you are
7. Session tokens start from 0, but total tokens show cumulative

### Example Resume Display:

```
╭──────────────────────── OMS Video Generator ────────────────────────╮
│ Duration: 30s | Theme: Mindfulness / Meditation                     │
│ Tones: Peaceful, Centered, Mindful                                  │
│ Brightness: Balanced Neutral | Style: Realistic Grounded | Motion: Subtle │
│ Aesthetic: Golden Hour Serenity                                     │
│ Idea: Person reading by window                                      │
│ Session: 0 prompt | 0 completion | 0 total                         │
│ Total: 15,234 prompt | 6,789 completion | 22,023 total             │
│ Current: Step 2: Text-to-Image Prompt Generation                    │
╰──────────────────────────────────────────────────────────────────────╯
```

Notice:
- All selections from Step 1 are visible
- Session tokens are 0 (new session)
- Total tokens show cumulative (from previous sessions)
- Current step shows Step 2 (resuming point)

## Benefits

1. ✅ **Works on resume** - No longer empty when resuming
2. ✅ **No workflow JSON changes needed** - All automatic via WorkflowManager
3. ✅ **Backwards compatible** - Works with old workflows that don't have status_header calls
4. ✅ **Fail-safe** - If status display fails, workflow continues normally
5. ✅ **Complete context** - Shows all selections even when resuming from Step 3

## Files Modified

- `engine/workflow_manager.py`:
  - Added status display initialization in `run()` method
  - Added `_loaded_state` storage in `_check_and_resume()` method
  - Added automatic current step updates in step loop

## Testing

To test:
1. Start a fresh workflow - status display should appear
2. Complete Step 1 - all selections should appear in display
3. Stop the workflow (Ctrl+C or let it save after Step 1)
4. Resume the workflow - status display should show all Step 1 selections and previous token totals
5. Current step should update as you progress

## Notes

- The workflow JSON status_header calls in Step 1 still work for fresh starts
- On resume, the WorkflowManager initialization takes precedence
- Session vs Total tokens clearly distinguish new work from cumulative totals
