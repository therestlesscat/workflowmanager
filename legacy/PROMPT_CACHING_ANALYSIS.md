# Prompt Caching Feasibility Analysis for OMS Workflow

## Executive Summary

**High Potential for Caching Savings**: The workflow has significant repetition of static instruction content across multiple API calls, making it an excellent candidate for prompt caching.

**Estimated Token Savings**: 60-80% of prompt tokens could be cacheable across the workflow.

---

## Current Workflow Structure

### Steps & API Calls Per Execution:
1. **user_input** - Aesthetic concepts generation (1 call)
2. **user_input** - Scene expansion (1 call)
3. **prompt_generation** - Image prompts (1+ calls if regenerating)
4. **video_prompt_generation** - Video animation prompts (1+ calls)
5. **text_overlays** - Narrative text overlays (1 call)
6. **titles_descriptions** - Captions/titles (1 call)
7. **text_colors** - Font/stroke/shadow colors (1 call)
8. **music_generation** - Music options (1 call)
9. **music_generation** - ElevenLabs prompts (1 call)
10. **workflow_summary** - Final summary (1 call)

**Total API calls per workflow**: ~10-15 (depending on regenerations)

---

## Prompt Caching Opportunities

### 1. **Static Instruction Templates** (HIGH VALUE)

**Templates with Large Static Sections:**
- `image_prompts_generation.txt`: **17,836 bytes** (~4,500 tokens)
  - Lines 53-345: Model-specific instructions (SORA_2_A, SORA_1_A, PHOENIX, LEONARDO, MIDJOURNEY, STABLE_DIFFUSION)
  - These are 100% static, never change between runs

- `video_animation_prompts.txt`: **11,042 bytes** (~2,800 tokens)
  - Motion 2.0 and MidJourney Animate instructions
  - Static format requirements

- `scene_expansion.txt`: **8,505 bytes** (~2,100 tokens)
  - Scene planning instructions

- `elevenlabs_prompts.txt`: **6,612 bytes** (~1,650 tokens)
  - Music prompt generation instructions

**Cache Strategy**: These static instructions should be placed at the **beginning** of the prompt to maximize cache hits.

---

### 2. **Repeated Context Across Steps** (MEDIUM-HIGH VALUE)

**Context Repeated in 8/16 prompts:**
```
- Tone: {{tone_name}}, impact: {{tone_description}}
- Theme: {{theme_name}}, impact: {{theme_description}}
- Brightness level: {{brightness_level}}, impact: {{brightness_level_description}}
- Visual style: {{visual_style}}, impact: {{visual_style_description}}
- Motion strength: {{motion_strength}}, impact: {{motion_strength_description}}
- Aesthetic Title: {{aesthetic_title}}
- Aesthetic Description: {{aesthetic_description}}
- Aesthetic Emotional Summary: {{aesthetic_emotional_summary}}
- Idea Title: {{idea_title}}
- Idea Visual Description: {{idea_visual_description}}
- Idea Emotional Summary: {{idea_emotional_summary}}
- Camera framing: {{idea_camera_framing}}
- Lighting palette: {{idea_lighting_pallete}}
- Motion emphasis: {{idea_motion_emphasis}}
```

**Estimated tokens per repetition**: ~300-500 tokens
**Number of times repeated**: 8 steps
**Total repeated tokens**: ~2,400-4,000 tokens

**Cache Strategy**: Structure prompts to place this context block in a cacheable position across all steps.

---

### 3. **Scene Summary Context** (MEDIUM VALUE)

**Scene details repeated across steps:**
```
Environment: {{summary_environment_type}}
Camera: {{summary_camera_framing}}
Lighting: {{summary_light_direction}}
Color Tone: {{summary_emotional_color_tone}}
Objects: {{summary_object_placement}}
Contrast: {{summary_visual_contrast}}

Motion Anchors:
- Layer 1-4: Element, Motion, Speed (12 variables)
```

**Estimated tokens**: ~200-300 tokens
**Repeated in**: 5-7 steps
**Total repeated tokens**: ~1,000-2,100 tokens

---

## OpenAI Prompt Caching Requirements

### API Compatibility:
- **Models supported**: gpt-4o, gpt-4o-mini, o1-preview, o1-mini
- **Current workflow uses**: gpt-5 (needs to verify if gpt-5 supports caching)
- **Minimum cacheable content**: 1,024 tokens
- **Cache duration**: 5-10 minutes (sufficient for sequential workflow execution)

### Technical Requirements:
1. Content must be marked with `cache_control` parameter
2. Cacheable content must appear in the **same position** across calls
3. Content must be **identical** byte-for-byte

---

## Recommended Implementation Strategy

### Option 1: **System Message Caching** (EASIEST)
**Approach**: Move all static instructions to a cached system message

**Structure**:
```json
{
  "model": "gpt-4o",
  "messages": [
    {
      "role": "system",
      "content": "<LARGE STATIC INSTRUCTION TEMPLATE>",
      "cache_control": {"type": "ephemeral"}
    },
    {
      "role": "user",
      "content": "<USER-SPECIFIC CONTEXT + REQUEST>"
    }
  ]
}
```

**Pros**:
- Simple to implement
- Works for all steps
- Maximum cache hit rate

**Cons**:
- Requires restructuring prompts (move instructions from user to system)
- May need to test if system vs user affects output quality

**Estimated savings**: 3,000-4,500 tokens per API call × 10 calls = **30,000-45,000 tokens per workflow**

---

### Option 2: **Context Block Caching** (MEDIUM COMPLEXITY)
**Approach**: Create a standardized context block that appears at the same position in all prompts

**Structure**:
```json
{
  "model": "gpt-4o",
  "messages": [
    {
      "role": "user",
      "content": [
        {
          "type": "text",
          "text": "=== WORKFLOW CONTEXT (CACHED) ===\n<USER SELECTIONS>\n<AESTHETIC CONCEPT>\n<SCENE SUMMARY>",
          "cache_control": {"type": "ephemeral"}
        },
        {
          "type": "text",
          "text": "=== TASK INSTRUCTIONS ===\n<STEP-SPECIFIC INSTRUCTIONS>"
        }
      ]
    }
  ]
}
```

**Pros**:
- Caches repeated user context across steps
- Less prompt restructuring needed
- Can cache both static instructions AND user selections

**Cons**:
- Requires careful ordering to ensure cache hits
- Need to ensure context block is identical across steps

**Estimated savings**: 500-800 tokens per API call × 8 calls = **4,000-6,400 tokens per workflow**

---

### Option 3: **Prefix Caching for Regenerations** (HIGH VALUE FOR ITERATIONS)
**Approach**: Cache the entire prompt prefix when user regenerates content

**Use cases**:
- Image prompt regeneration (user says "regenerate SORA_2_A")
- Video prompt refinement
- Music option regeneration

**Structure**: Same as Option 1 or 2, but benefits are multiplied when user iterates

**Pros**:
- Huge savings on regeneration loops (common user behavior)
- Stacks with other caching strategies

**Cons**:
- Only beneficial when users iterate (but they often do)

**Estimated savings**: Full prompt cache on 2nd+ iterations = **5,000-10,000 tokens saved per regeneration**

---

## Implementation Roadmap

### Phase 1: Basic System Message Caching
1. Identify which prompts have >1,024 tokens of static instructions
2. Move static instructions to system messages
3. Add `cache_control` parameter to system messages
4. Test output quality (ensure system vs user doesn't degrade results)

**Effort**: 4-6 hours
**Expected savings**: 60-70% of prompt tokens

---

### Phase 2: Context Block Standardization
1. Extract common context (tone, theme, aesthetic, idea, scene) into standardized block
2. Ensure block appears at identical position across all prompts
3. Mark context block as cacheable
4. Refactor templates to use standardized context format

**Effort**: 6-8 hours
**Expected savings**: Additional 10-15% of prompt tokens

---

### Phase 3: Regeneration Optimization
1. Track which steps users regenerate most often
2. Implement full-prompt caching for regeneration loops
3. Add cache warmup on first call to ensure hits on subsequent calls

**Effort**: 3-4 hours
**Expected savings**: 80-90% savings on regenerations

---

## Code Changes Required

### 1. `openai_call.py` Module Updates

**Add cache_control support**:
```python
def execute(self, inputs, context):
    # ... existing code ...

    # Get cache configuration
    cache_system_message = self.get_input_value(inputs, 'cache_system_message')
    cache_user_prefix = self.get_input_value(inputs, 'cache_user_prefix')

    # Build messages with cache control
    if cache_system_message and system:
        # Responses API format
        api_messages.append({
            "role": "developer",
            "content": [
                {
                    "type": "input_text",
                    "text": system,
                    "cache_control": {"type": "ephemeral"}  # OpenAI caching
                }
            ]
        })
```

### 2. Workflow JSON Updates

**Add caching flags to api.openai modules**:
```json
{
  "module_id": "api.openai",
  "inputs": {
    "system": "<STATIC INSTRUCTIONS>",
    "input": "<DYNAMIC CONTENT>",
    "cache_system_message": true,  // NEW FLAG
    "cache_user_prefix": false      // NEW FLAG (for Phase 2)
  }
}
```

### 3. Template Restructuring

**Before** (current structure):
```
You are generating prompts...
[3,000 tokens of static instructions]

=== SELECTED AESTHETIC ===
[300 tokens of user context]

Generate following requirements:
[1,500 tokens of model-specific instructions]
```

**After** (optimized for caching):
```
SYSTEM MESSAGE (cached):
You are generating prompts...
[3,000 tokens of static instructions]
Generate following requirements:
[1,500 tokens of model-specific instructions]

USER MESSAGE:
=== SELECTED AESTHETIC ===
[300 tokens of user context]
Please generate based on above instructions.
```

---

## Cost-Benefit Analysis

### Current Costs (Estimated):
- Average prompt: 5,000 tokens
- Average completion: 2,000 tokens
- API calls per workflow: 10
- **Total prompt tokens per workflow**: 50,000 tokens
- **Cost at $2.50/1M prompt tokens**: $0.125 per workflow

### With Caching (Phase 1):
- Cached tokens: 30,000 tokens (60%)
- Cache write cost: $3.75/1M tokens = $0.1125 (first call)
- Cache read cost: $0.375/1M tokens = $0.01125 (subsequent 9 calls)
- Uncached tokens: 20,000 tokens @ $2.50/1M = $0.05
- **Total cost**: $0.1125 + $0.01125 + $0.05 = **$0.174 per workflow**

**Wait, that's MORE expensive?**

Let me recalculate...

### Corrected Calculation:
- First call: 5,000 tokens prompt (3,500 cached @ $3.75/1M + 1,500 uncached @ $2.50/1M)
  - Cached write: $0.013125
  - Uncached: $0.00375
  - Subtotal: $0.016875

- Calls 2-10 (9 calls): Each uses 5,000 tokens prompt
  - Cached read: 3,500 tokens @ $0.375/1M = $0.0013125 per call × 9 = $0.0118125
  - Uncached: 1,500 tokens @ $2.50/1M = $0.00375 per call × 9 = $0.03375
  - Subtotal: $0.0455625

- **Total prompt cost with caching**: $0.016875 + $0.0455625 = **$0.0624375**
- **Total prompt cost without caching**: 50,000 × $2.50/1M = **$0.125**
- **Savings**: $0.0625625 (**50% reduction**)

### With Regenerations (Common Scenario):
User regenerates image prompts 3 times = 3 additional calls

**Without caching**: 3 × 5,000 × $2.50/1M = $0.0375 extra
**With caching**: 3 × (3,500 × $0.375/1M + 1,500 × $2.50/1M) = $0.0142 extra
**Regeneration savings**: 62% reduction

---

## Risks & Considerations

### 1. **Cache Miss Rate**
- **Risk**: If context changes slightly between steps, cache misses
- **Mitigation**: Strict standardization of context format
- **Impact**: Medium - would negate benefits

### 2. **Model Compatibility**
- **Risk**: gpt-5 may not support caching yet
- **Mitigation**: Fallback to gpt-4o for cached calls
- **Impact**: Low - gpt-4o is cheaper anyway

### 3. **Output Quality Changes**
- **Risk**: Moving instructions to system vs user may affect output
- **Mitigation**: A/B test outputs before deploying
- **Impact**: High - would require reverting changes

### 4. **Implementation Complexity**
- **Risk**: Refactoring 16 prompt templates is time-consuming
- **Mitigation**: Start with highest-value prompts (image, video, scene)
- **Impact**: Medium - but one-time effort

### 5. **Cache Expiration**
- **Risk**: 5-10 minute cache window might be too short for slow users
- **Mitigation**: Encourage faster workflow completion, or batch calls
- **Impact**: Low - most workflows complete in <5 min

---

## Recommendation

**PROCEED with phased implementation**:

1. **Phase 1** (Week 1): Implement system message caching for top 5 largest prompts
   - Expected effort: 6-8 hours
   - Expected savings: 40-50% of prompt costs
   - Risk: Low

2. **Phase 2** (Week 2): Standardize context blocks across all prompts
   - Expected effort: 8-10 hours
   - Expected savings: Additional 10-15%
   - Risk: Medium (requires extensive testing)

3. **Phase 3** (Week 3): Optimize regeneration flows
   - Expected effort: 4-6 hours
   - Expected savings: 60-80% on regenerations
   - Risk: Low

**Total implementation time**: 18-24 hours
**Total cost savings**: 50-65% reduction in prompt token costs
**ROI**: Positive after ~200-300 workflow executions

---

## Next Steps

1. **Verify gpt-5 caching support** - Check OpenAI docs
2. **Audit current token usage** - Get actual numbers from logs
3. **Prototype Phase 1** - Implement on image_prompts_generation first
4. **A/B test quality** - Ensure output quality is maintained
5. **Measure cache hit rate** - Verify assumptions in production
6. **Roll out gradually** - Deploy to other prompts if successful

---

## Appendix: Prompt Template Analysis

### Templates by Cacheable Static Content:

| Template | Total Size | Static Content | Cacheable % | Priority |
|----------|-----------|----------------|-------------|----------|
| image_prompts_generation.txt | 17,836 | ~15,000 | 84% | **HIGH** |
| video_animation_prompts.txt | 11,042 | ~9,500 | 86% | **HIGH** |
| scene_expansion.txt | 8,505 | ~7,000 | 82% | **HIGH** |
| elevenlabs_prompts.txt | 6,612 | ~5,500 | 83% | MEDIUM |
| font_stroke_shadow_colors.txt | 4,599 | ~4,000 | 87% | MEDIUM |
| captions_titles_descriptions.txt | 4,107 | ~3,500 | 85% | MEDIUM |
| music_dynamic_options.txt | 4,028 | ~3,500 | 87% | MEDIUM |
| narrative_text_overlays.txt | 3,897 | ~3,300 | 85% | LOW |

**Total cacheable static content**: ~51,300 bytes (~12,800 tokens)
**Reused across**: 10+ API calls
**Total cache savings potential**: 12,800 × 9 cache reads = **115,200 tokens per workflow**

---

*Analysis completed: 2025-11-20*
