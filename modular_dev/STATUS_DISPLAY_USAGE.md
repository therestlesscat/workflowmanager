# Status Display Usage Guide

The status display module provides a fixed header at the top of the terminal showing workflow context, progress, and token usage.

## Features

- **Fixed header** - Stays at top of terminal as content scrolls
- **Real-time updates** - Token usage updates automatically after each API call
- **Workflow context** - Shows duration, tones, aesthetic, and idea selections
- **Current step tracking** - Displays which step is currently executing
- **Thread-safe** - Can be updated from multiple modules safely

## Module: `display.status_header`

### Actions

#### Start the display
```json
{
  "module_id": "display.status_header",
  "inputs": {
    "action": "start"
  }
}
```

#### Stop the display
```json
{
  "module_id": "display.status_header",
  "inputs": {
    "action": "stop"
  }
}
```

#### Set video duration
```json
{
  "module_id": "display.status_header",
  "inputs": {
    "action": "set_duration",
    "duration": "$state.duration_selection.video_duration"
  }
}
```

#### Set emotional tones
```json
{
  "module_id": "display.status_header",
  "inputs": {
    "action": "set_tones",
    "tones": ["Peaceful", "Centered", "Mindful"]
  }
}
```

Or from state with selected_options array:
```json
{
  "module_id": "display.status_header",
  "inputs": {
    "action": "set_tones",
    "tones": "$state.tone_selection.selected_options[*].label"
  }
}
```

#### Set aesthetic concept
```json
{
  "module_id": "display.status_header",
  "inputs": {
    "action": "set_aesthetic",
    "aesthetic_title": "$state.selected_concept.aesthetic_title",
    "aesthetic_description": "$state.selected_concept.aesthetic_description"
  }
}
```

#### Set selected idea
```json
{
  "module_id": "display.status_header",
  "inputs": {
    "action": "set_idea",
    "idea_title": "$state.selected_idea.title",
    "idea_visual": "$state.selected_idea.visual_description"
  }
}
```

#### Set current step
```json
{
  "module_id": "display.status_header",
  "inputs": {
    "action": "set_step",
    "step_id": "step2_prompt_generation",
    "step_name": "Step 2: Text-to-Image Prompt Generation"
  }
}
```

## Integration Example

Add these modules at key points in your workflow:

### At workflow start (before Step 1):
```json
{
  "module_id": "display.status_header",
  "inputs": {
    "action": "start"
  }
}
```

### After duration selection:
```json
{
  "module_id": "display.status_header",
  "inputs": {
    "action": "set_duration",
    "duration": "$state.duration_selection.video_duration"
  }
}
```

### After tone selection:
```json
{
  "module_id": "display.status_header",
  "inputs": {
    "action": "set_tones",
    "tones": "$state.tone_selection.selected_options[*].label"
  }
}
```

### At beginning of each step:
```json
{
  "module_id": "display.status_header",
  "inputs": {
    "action": "set_step",
    "step_id": "step2_prompt_generation",
    "step_name": "Step 2: Text-to-Image Prompt Generation"
  }
}
```

### At workflow end:
```json
{
  "module_id": "display.status_header",
  "inputs": {
    "action": "stop"
  }
}
```

## Automatic Token Tracking

Token usage is **automatically** updated by the `api.openai` module. No additional configuration needed!

## Display Format

The status header will look like this:

```
┌─────────────────────── OMS Video Generator ───────────────────────┐
│ Duration: 30s | Tones: Peaceful, Centered, Mindful                │
│ Aesthetic: Golden Hour Serenity                                   │
│ Idea: Person reading by window with soft morning light            │
│ Tokens: 45,234 prompt | 12,456 completion | 57,690 total         │
│ Current: Step 2 - Text-to-Image Prompt Generation                 │
└───────────────────────────────────────────────────────────────────┘
```

## Notes

- The display is **loosely coupled** - if it fails, workflow continues normally
- The display automatically truncates long text to fit the terminal width
- Color coding: cyan for labels, yellow for current step, bold for totals
- Works best with modern terminals that support ANSI colors and Unicode

## Installation

Make sure you have the `rich` library installed:

```bash
pip install rich
```
