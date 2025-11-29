# Hardcoded Logic Analysis - modular folder

**Date:** 2025-11-28
**Status:** RESOLVED (2025-11-30)

## Overview

The modular engine contained workflow-specific hardcoded logic that violated the stated design principle of 100% generic engine code. This document tracks the findings and resolutions.

---

## RESOLVED ITEMS

### 1. Engine: Status Display State Extraction - FIXED
**File:** `engine/workflow_manager.py`

**Previous Problem:** Hardcoded OMS-specific state keys like `duration_selection`, `tone_selection`, `selected_concept`, etc.

**Resolution:**
- Replaced hardcoded extraction logic with generic config-driven approach
- Added `status_display_config.mappings` to workflow JSON that defines how to extract state values
- Supports nested field extraction (`extract: "value"`), array extraction (`selected_options[].label`), and fallback patterns (`split_before:-`)

---

### 2. Engine: Group-Based Retry Logic - FIXED
**File:** `engine/workflow_manager.py`

**Previous Problem:** Hardcoded `_all_prompt_groups` and `_all_video_groups` variable names.

**Resolution:**
- Changed to use generic `_current_groups` state variable
- Updated `review_video_prompts.py` and `review_grouped_prompts.py` to set `_current_groups`

---

### 3. Status Display Properties - PARTIALLY ADDRESSED
**Files:** Multiple router and status display files

**Previous Problem:** Hardcoded `aesthetic_title` and `aesthetic_description` properties.

**Resolution:**
- The workflow config `status_display_config` now maps workflow state to these display keys
- The actual property names remain but are now populated via configurable extraction
- For truly generic workflows, these could be made configurable display fields

---

### 4. Video Prompts Review - FIXED
**File:** `modules/user/review_video_prompts.py`

**Previous Problem:** Hardcoded `motion_2_0` and `midjourney_animate` group names.

**Resolution:**
- Auto-discovers groups from prompts data structure
- No more hardcoded defaults - any top-level key with a `prompt` field is treated as a group

---

### 5. Weighted Prompts Assembly - FIXED
**File:** `modules/prompt/assemble_weighted_prompts.py`

**Previous Problem:** Hardcoded segment order and weights.

**Resolution:**
- Added `segment_order` input parameter (default: `["subject", "environment", "objects", "motion", "atmosphere"]`)
- Added `merge_particles_into` input parameter (default: `"environment"`)
- Existing `weights` input already supported custom weights

---

### 6. Aesthetic History Modules - PARTIALLY FIXED
**File:** `modules/history/aesthetic_history.py`

**Previous Problem:** Hardcoded `aesthetic_title`, `aesthetic_description`, `aesthetic_concepts` field names.

**Resolution:**
- Added `title_field` and `description_field` input parameters to `SaveGeneratedAestheticsModule`
- Updated `_get_embeddings_batch` to use configurable field names
- Emotional summary field derived from title field pattern (`_title` -> `_emotional_summary`)
- Other modules in the file still have some hardcoded references for full completeness

---

### 7. Workflow-Specific Config - FIXED
**File:** `config.json` and workflow JSON files

**Previous Problem:** OMS-specific `keyword_history` and `aesthetic_history` config in global `config.json`.

**Resolution:**
- Moved `keyword_history` and `aesthetic_history` config to `workflow_v3.json` under `config` section
- Global `config.json` now only contains generic engine config (`rich_router`, `prompt_caching`)
- Updated `aesthetic_history.py` to first check workflow config, then fall back to global config
- `$config` parameter resolution in workflow modules automatically reads from workflow's `config` section

---

## Summary

| Issue | Status | Key Change |
|-------|--------|------------|
| Status display extraction | FIXED | `status_display_config.mappings` in workflow JSON |
| Group-based retry logic | FIXED | Generic `_current_groups` state variable |
| Status display properties | PARTIAL | Config-driven extraction, properties remain |
| Video prompts review | FIXED | Auto-discover groups from data structure |
| Weighted prompts assembly | FIXED | Configurable `segment_order` and `merge_particles_into` |
| Aesthetic history modules | PARTIAL | Configurable field names for main module |
| Workflow-specific config | FIXED | Moved to workflow JSON `config` section |

---

## Remaining Work

For complete generalization:

1. **Status display properties**: Make display field names themselves configurable (not just the extraction mapping)
2. **Aesthetic history**: Update `UpdateSelectedAestheticModule` and `EnrichAestheticsWithDuplicateInfo` to use configurable field names
3. **Module IDs**: Consider making module IDs more generic (e.g., `history.load` instead of `history.load_aesthetic_history`)

These are lower priority as they don't affect functionality for the OMS workflow.
