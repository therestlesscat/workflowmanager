# Optional Direction Input Feature

## Overview
Added an optional user direction input field to Step 1 (after Motion Strength selection) that allows users to provide specific guidance for aesthetic and idea generation.

## Implementation Details

### 1. Workflow Changes (Both modular and modular_dev)

**Location:** After Motion Strength selection in Step 1

**New Modules Added:**
- Separator (visual divider)
- `user.text_input` module with:
  - Prompt: "Optional: Enter any specific direction or guidance for aesthetic/idea generation (press Enter to skip)"
  - `allow_empty: true` - User can skip by pressing Enter
  - Output saved to: `$state.user_direction`

**Modified Modules:**
- `aesthetic_concepts_prompt_template` - Added `user_direction` variable
- `scene_expansion` prompt template - Added `user_direction` variable

### 2. Template Updates

#### Aesthetic Concepts Generation
**Files:**
- `modular/workflows/oms/prompts/aesthetic_concepts_generation.txt`
- `modular_dev/workflows/oms/prompts/aesthetic_concepts_generation.txt`

**Added Section (lines 18-21):**
```
{{#user_direction}}
- User Direction: {{user_direction}}
  ⚠️ CRITICAL: This user-provided direction MUST be treated as a top priority consideration when generating aesthetics and ideas. Ensure all concepts strongly align with this guidance while still respecting the tone, theme, and clarifiers above.
{{/user_direction}}
```

#### Scene Expansion
**Files:**
- `modular/workflows/oms/prompts/scene_expansion.txt`
- `modular_dev/workflows/oms/prompts/scene_expansion_user.txt`

**Added Section (lines 10-13):**
```
{{#user_direction}}
- User Direction: {{user_direction}}
  ⚠️ CRITICAL: This user-provided direction MUST be considered as you expand the scene. Ensure the expansion aligns with this guidance while still preserving the original idea's integrity.
{{/user_direction}}
```

## User Experience

### Workflow Flow
1. User selects Video Duration
2. User selects Tone(s)
3. User selects Theme
4. User selects Brightness Level
5. User selects Visual Style
6. User selects Motion Strength
7. **NEW:** User optionally enters direction/guidance (or presses Enter to skip)
8. System generates aesthetic concepts (incorporating direction if provided)
9. User selects aesthetic and idea
10. System expands scene (incorporating direction if provided)

### Example Usage

**User enters:** "Focus on underwater themes with bioluminescence"
- Aesthetic generation will prioritize underwater settings and glowing elements
- Scene expansion will ensure these elements are preserved and emphasized

**User presses Enter (skips):**
- Workflow proceeds normally without additional direction
- Templates handle empty value gracefully with Mustache conditional blocks

## Technical Implementation

### Mustache Conditional Syntax
The `{{#user_direction}}...{{/user_direction}}` syntax ensures:
- Section only renders if `user_direction` has a value
- Empty values (when user skips) don't create blank sections
- No "None" or "null" text appears in prompts

### State Management
- Variable stored in workflow state as `user_direction`
- Available to all subsequent steps
- Passed to both aesthetic generation and scene expansion prompts

## Files Modified

### Workflows
- `modular/workflows/oms/workflow_v2.json`
- `modular_dev/workflows/oms/workflow_v2.json`

### Templates
- `modular/workflows/oms/prompts/aesthetic_concepts_generation.txt`
- `modular_dev/workflows/oms/prompts/aesthetic_concepts_generation.txt`
- `modular/workflows/oms/prompts/scene_expansion.txt`
- `modular_dev/workflows/oms/prompts/scene_expansion_user.txt`

## Verification
All changes verified with `verify_direction_feature.py` - all checks passed.

## Notes
- Feature is identical in both `modular` and `modular_dev` folders
- Compatible with existing prompt caching implementation in `modular_dev`
- CRITICAL markers ensure AI models prioritize user direction appropriately
- Preserves existing workflow behavior when direction is not provided
