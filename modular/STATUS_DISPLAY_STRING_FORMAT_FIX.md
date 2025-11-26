# Status Display String Format Fix

## Problems

1. **Missing data on resume**: Status display only showed aesthetic title, idea title, and current step. All other selections (duration, tones, theme, brightness, visual_style, motion_strength) were missing.

2. **Multiple banners printed**: The status display was printing a new banner every time `update()` was called, resulting in multiple banners appearing in the console instead of a single fixed header.

## Root Causes

### Problem 1: Data Format Mismatch

The `_extract_status_display_from_state()` method was expecting structured objects with nested properties, but the actual state data stored **formatted display strings** directly:

**Expected format (dict):**
```python
{
  "duration_selection": {
    "video_duration": 60
  },
  "tone_selection": {
    "selected_options": [
      {"label": "Energetic"},
      {"label": "Confident"}
    ]
  },
  "theme_selection": {
    "value": "Courage / Action"
  }
}
```

**Actual format (strings):**
```json
{
  "duration_selection": "60 seconds - 4 sentences per paragraph, 65s soundtrack",
  "tone_selection": "Energetic - Vivid palette, kinetic framing, Confident - Clean geometry, upward composition",
  "theme_selection": "Courage / Action - Directional energy, wind or light momentum",
  "brightness_level": "Bright Morning - Higher exposure, active light motion",
  "visual_style": "Realistic Grounded - Photographic stability, detail clarity",
  "motion_strength": "Pronounced - Stronger environmental shift"
}
```

This happened because the workflow JSON maps outputs like:
```json
"outputs_to_state": {
  "selected_option": "theme_selection"
}
```

Where `selected_option` is the formatted display string from `select_from_list` module, not the structured object.

### Problem 2: Excessive Printing

The `update()` method was calling `console.print()` unconditionally every time it was called, which happened:
- When loading state (once per field = ~10 prints)
- When setting individual fields during normal workflow
- When adding tokens (after every API call)

This resulted in many duplicate banners cluttering the console.

## Solutions

### Solution 1: Dual-Format Parsing

Updated `_extract_status_display_from_state()` in `workflow_manager.py` to handle both dict and string formats:

#### Duration Extraction
```python
if isinstance(duration_selection, dict) and 'video_duration' in duration_selection:
    extracted['duration'] = duration_selection['video_duration']
elif isinstance(duration_selection, str):
    # Parse "60 seconds - 4 sentences per paragraph, 65s soundtrack"
    # Extract just the number before "seconds"
    import re
    match = re.match(r'(\d+)\s*seconds?', duration_selection)
    if match:
        extracted['duration'] = int(match.group(1))
```

#### Tones Extraction
```python
if isinstance(tone_selection, dict) and 'selected_options' in tone_selection:
    # Handle dict format...
elif isinstance(tone_selection, str):
    # Parse "Energetic - Vivid palette, Confident - Clean geometry"
    # Split by comma and extract the part before " - "
    tones = []
    for part in tone_selection.split(','):
        tone_name = part.split(' - ')[0].strip()
        if tone_name and tone_name not in tones:
            tones.append(tone_name)
```

#### Theme/Brightness/Visual/Motion Extraction
```python
if isinstance(selection, dict) and 'value' in selection:
    extracted[display_key] = selection['value']
elif isinstance(selection, str):
    # "Courage / Action - Directional energy, wind or light momentum"
    # Extract just the part before " - "
    extracted[display_key] = selection.split(' - ')[0].strip()
```

### Solution 2: Controlled Printing with `force_print` Flag

Modified `status_display.py` to add a `force_print` parameter to `update()`:

```python
def update(self, force_print=False):
    """Refresh the display with current data

    Args:
        force_print: If True, always print. If False, only print on significant changes.
    """
    with self.lock:
        if self.enabled:
            if force_print:
                self.console.print(self._build_panel())
```

**Updated call sites:**
- `set_duration()`, `set_tones()`, `set_theme()`, etc.: `force_print=True` (user selections are significant)
- `set_current_step()`: `force_print=True` (step changes are significant)
- `add_tokens()`: `force_print=False` (token updates are noisy)
- `load_state()`: Sets all fields silently, then calls `update(force_print=True)` once at the end

## Results

### Before Fix
```
╭─────────── OMS Video Generator ───────────╮
│ Current: Step 2: Prompt Generation        │
╰───────────────────────────────────────────╯
```
Only showing current step, no selections.

### After Fix
```
╭─────────────────────── OMS Video Generator ────────────────────────╮
│ Duration: 60s | Theme: Courage / Action                             │
│ Tones: Energetic, Confident                                        │
│ Brightness: Bright Morning | Style: Realistic Grounded | Motion: Pronounced │
│ Aesthetic: Harbor Sparks                                           │
│ Idea: Casting Into Light                                           │
│ Current: Step 2: Prompt Generation                                 │
╰────────────────────────────────────────────────────────────────────╯
```
Shows all selections extracted from resume state, printed only once.

## Backward Compatibility

The extraction logic supports both formats:
- **New format** (structured dicts): Direct extraction from nested properties
- **Old format** (display strings): Parsing with regex and string splitting

This ensures the fix works with:
- Old resume files (string format)
- New resume files (if workflow JSON is updated to store structured data)
- Mixed scenarios (transition period)

## Files Modified

- `D:\openai\modular\engine\workflow_manager.py`:
  - Enhanced `_extract_status_display_from_state()` with dual-format parsing

- `D:\openai\modular\engine\status_display.py`:
  - Added `force_print` parameter to `update()`
  - Updated all setter methods to use appropriate `force_print` values
  - Modified `load_state()` to print once after loading all fields
