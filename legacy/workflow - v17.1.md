# 🐾 Workflow 1 — Full Video Creation (SORA + MUSIC + TEXT + CAPTION)

---

## 🏁 PROJECT START COMMAND

**Instruction:** Read and analyze the full content of this step before executing any action or prompting the user.

To begin a new project, type one of the following commands depending on the desired duration:

```
start workflow 1 - 15s
start workflow 1 - 60s
```

### Behavior
- Initializes Workflow 1 — Full Video Creation with all default global rules.
- Displays Step 1 option tables (Tone, Theme, Clarifiers, Art Style).
- Waits for your input — the workflow never begins automatically.
- Each command activates a different pacing model:
  - 15 s: concise emotional moment (2 sentences)
  - 60 s: full cinematic narrative (4 sentences)

Once you have entered your selections for Step 1, the workflow continues normally through Steps 2 → 8.

---

## 0️⃣ Global Rules & Defaults

**Instruction:** Read and analyze the full content of this step before executing any action or prompting the user.

### 0.1 Workflow Scope
- Defines universal constants and system‑wide defaults for Workflow 1 and 2.  
- All steps depend on these directives for structural, aesthetic, and behavioral consistency.

---

### 0.2 Aspect Ratio & Resolution
- Default ratio: 2 : 3 (vertical).  
- Resolution target: 1152 × 1728 pixels (minimum).  
- No 16 : 9 mode permitted.  
- Composition optimized for portrait video use (TikTok, YouTube Shorts, Facebook Reels).

---

### 0.3 Tone & Emotion Handling
- Each workflow begins with user‑selected tone list (1–30).  
- Tone guides color palette, lighting, text mood, music tempo, and caption language.  
- Tone blends allowed (e.g., Bittersweet + Peaceful).  
- Pet type modifier (dog / cat / both) affects symbolism and environment scale.  
- Perspective (Owner / Observer / Mixed) defines camera position and emotional distance.

---

### 0.4 Lighting Defaults
- Daylight range color temp 5500 K ± 300 K.  
- Moonlight range color temp 4200 K ± 200 K.  
- Overcast tone neutral gray (ΔE ≤ 5 from D65).  
- No extreme contrast or high‑key lighting unless explicitly requested.

---

### 0.5 Camera & Composition Rules
- Default camera height = eye‑level unless overridden by concept.  
- Focal length reference = 50 mm equivalent.  
- Shallow depth (bokeh) only for background elements.  
- No artificial vignetting or chromatic aberration.  
- Camera movement = 0 by default (no panning, tilt, zoom unless defined in Motion 2.0).

---

### 0.6 Color Calibration & Realism Baseline
- Photoreal lighting priority: filmic contrast curve (log gamma).  
- Color grading aligned to cinematic neutral LUT (Rec 709 approximation).  
- No painterly textures, smudged edges, or AI‑stylized artifacts.  
- Surfaces must show natural micro‑contrast (wet stone, fur fibers, mist translucency).

---

### 0.7 Export & File Generation Standards
- All generated files (.md / .txt / .html) use UTF‑8 encoding with emoji support.  
- Filenames follow: `<ProjectName>_<Step>.ext`.  
- All exports must succeed before session ends; auto‑regenerate on failure.  
- Step 8 sanitization pipeline always runs before final TXT write.  
- Emoji characters preserved verbatim (no ASCII fallback).

---

### 0.8 Compliance & Content Restrictions
- No explicit content, violence, or real people depictions.  
- All pets represented symbolically or fictionally.  
- Environment must stay comforting and emotionally safe.  
- No references to specific religions or real‑world tragedies.  
- All text and visuals must evoke universal kindness and peace.

---

### 0.9 Process Integrity & Looping Control
- The word “loop” is never used in prompts (use “continuous motion” instead).  
- Motion loops are implemented by matching start and end frames in Motion 2.0.  
- Music continuity handled by ElevenLabs engine, not prompt language.  
- No explicit user‑side looping commands allowed.

---

### 0.10 Version Control & Cross‑Session Stability
- Each workflow export must be self‑contained (no external memory dependency).  
- All rules explicitly written in .md files so they can run on new accounts.  
- Step references numerically locked (1 → 8) for parsing compatibility.  
- Each step file must declare its header (`## Step X — Title`) for hierarchical recognition.

---

### 0.11 Failure Handling & Re‑execution
- If any file write fails, retry until confirmation string returned.  
- If HTML palette render fails, auto‑rebuild identical HTML structure in new file.  
- If sanitization collapses line breaks, re‑run with preserve mode enabled.  
- Always verify final file path exists before success message.

---

### 0.12 Summary of Non‑Duplicated Directives
- Ratio = 2 : 3 portrait.  
- Camera = static by default.  
- Lighting = cinematic neutral.  
- Exports = UTF‑8 emoji‑safe.  
- No painterly textures or AI stylization.  
- Self‑contained design (no memory needed).  
- Strict compliance with ethical content standards.

---

### 0.13 Workflow Operation Unit (WOU) System

**Definition:**  
A **Workflow Operation Unit (WOU)** is a single, complete generation sequence within any workflow step. Each WOU must finish entirely before user interaction resumes.

**Global Rules**
- Complete every WOU before requesting user input or feedback.  
- A WOU ends only when the full expected output for that process is rendered.  
- After a WOU completes, neutral workflow prompts (e.g., “Would you like to proceed to Step 2?”) are permitted.  
- If the user interjects mid‑WOU, finish the current WOU, then respond.  
- If multiple WOUs exist in one step, execute them sequentially in order of their table definition.

---

### 0.13.1 Subsection Mapping Rule
Each step must explicitly reference which **subsections** (e.g., 1.2–1.5) belong to each WOU.  
This ensures structural clarity and prevents incomplete execution.

**Guidelines:**
- The **“Subsections Covered”** column in each step’s WOU Table must list the subsection range included in that WOU.  
- All subsections within a WOU must execute as a single atomic process.  
- No user feedback or queries are permitted until the entire WOU’s subsections are complete.  
- If any subsection inside a WOU is skipped, the WOU is considered incomplete and must be re‑executed.  

**Example Reference Format:**
`WOU 1 = 1.2 – 1.5 (Display all selection tables)`

---

### 0.13.2 Step‑Level WOU Table Format
Each step file must include a **WOU Table** directly after its Step Purpose section.

| WOU # | Subsections Covered | Action | Input / Output | User Interaction Allowed After | Notes |
|:-|:-|:-|:-|:-|:-|
| 1 | 1.2 – 1.5 | Display all selection tables | Outputs Tone, Pet, Perspective, Lighting, Realism, Motion tables | After verifying counts (30/3/3/5/3/3) | No early questions |
| 2 | 1.6 – 1.10 | Generate five cinematic ideas | User input from WOU 1 → Five structured ideas | After all five ideas displayed | May ask to proceed to Step 2 |

**Compliance Rule:**  
All steps (1 – 8) must include a WOU Table referencing their internal subsection mapping.  
This subsection mapping ensures no mid‑process interruptions or early feedback prompts.

---

## 1️⃣ Tone → Video Concept Suggestions (CINEMATIC‑W1‑ISO v3)

**Instruction:** Read and analyze the full content of this step before executing any action or prompting the user.

### 1.1 Step Purpose
- Generate **five complete cinematic video concepts** from the selected tone, pet type, and context.  
- This step is **self‑contained** and follows all Workflow Operation Unit (WOU) rules from Step 0.  
- Cross‑workflow contamination (e.g., breed logic) is disabled.  
- All tables and outputs must render in full before asking for user selections.

---

### 1.2 Workflow Operation Units (WOUs)
| WOU # | Subsections Covered | Action | Input / Output | User Interaction Allowed After | Notes |
|:-|:-|:-|:-|:-|:-|
| 1 | 1.3 – 1.5 | Display all selection tables | Outputs Tone, Pet, Perspective, Lighting, Realism, Motion tables | After verifying counts (30/3/3/5/3/3) | No early questions or interactive bias |
| 2 | 1.6 – 1.10 | Generate five cinematic ideas | User input from WOU 1 → Five structured ideas | After five ideas and closing prompt are shown | May ask if user wants new ideas or to proceed to Step 2 |

---

### 1.3 Execution Sequence Enforcement
1) Display **all six selection tables** (Tone, Pet, Perspective, Lighting, Realism, Motion) before requesting input.  
2) Confirm counts = **30 / 3 / 3 / 5 / 3 / 3**.  
3) After all tables display, prompt once:  
```
All tables shown (30/3/3/5/3/3). Please now provide your selections in format:
1:[tone numbers] 
2:[pet type number] 
3:[perspective number] 
4:[lighting number] 
5:[realism number] 
6:[motion number]
```
4) Do not ask incrementally for each table or summarize results.

---

### 1.4 Non‑Summarization & Rendering Directives
- Always render full Markdown tables with names + descriptions.  
- If rendering fails, re‑emit tables in fenced code blocks.  
- If truncation occurs, paginate as:  
  - **Part A:** Tone + Pet.  
  - **Part B:** Perspective + Lighting + Realism + Motion.  
- Each part must include the text: “*This table is complete and not summarized.*”.  
- Confirm total counts before continuing.

---

### 1.5 Selection Tables (Complete — Not Summarized)
**This table is complete and not summarized.**

#### Tone / Mood (1–30)
| # | Tone | Description |
|:-|:-|:-|
| 1 | Sorrowful | Heavy emotional weight, grief still raw. |
| 2 | Joyful | Bright, active, filled with warmth and play. |
| 3 | Spiritual | Calm presence, transcendence, connection beyond physical. |
| 4 | Comforting | Soothing tone offering reassurance. |
| 5 | Hopeful | Positivity after loss, healing beginning. |
| 6 | Nostalgic | Memory‑based warmth, gentle longing. |
| 7 | Peaceful | Serenity and quiet acceptance. |
| 8 | Bittersweet | Joy wrapped in sadness, love remembered. |
| 9 | Cozy | Domestic intimacy, gentle and warm space. |
| 10 | Pure Sadness | Grief without comfort; silence and absence. |
| 11 | Hopelessness | Deep sorrow, sense of finality. |
| 12 | Mischief | Playful energy, curiosity, innocence. |
| 13 | Playful | Light‑hearted, joyful interaction. |
| 14 | Curious | Wondering tone, discovery and fascination. |
| 15 | Regal | Pride and poise, graceful strength. |
| 16 | Loyal | Devotion, steadfast bond. |
| 17 | Spirited | Energy, resilience, and joy of life. |
| 18 | Grateful | Appreciation and love expressed softly. |
| 19 | Content | Calm satisfaction, completeness. |
| 20 | Proud | Dignity, confidence, affection through admiration. |
| 21 | Wholesome | Innocence, kindness, moral purity. |
| 22 | Triumphant | Overcoming adversity; radiant emotion. |
| 23 | Longing | Desire, emptiness, distance. |
| 24 | Yearning | Deep emotional pull; wanting something gone. |
| 25 | Remorseful | Gentle regret; self‑reflection. |
| 26 | Lonely | Solitude, quiet emptiness with calm. |
| 27 | Mournful | Sad reflection with grace. |
| 28 | Rainbow | Reunion and transcendence symbolism. |
| 29 | Heavenly | Divine light, peace beyond. |
| 30 | Ethereal | Dreamlike, floating, delicate existence. |

**This table is complete and not summarized.**

#### Pet Type
| # | Pet | Description |
|:-|:-|:-|
| 1 | Dog | Loyalty, companionship, protection. |
| 2 | Cat | Independence, observation, grace. |
| 3 | Both | Dual symbolism; balance of energy and calm. |

**This table is complete and not summarized.**

#### Perspective
| # | Perspective | Description |
|:-|:-|:-|
| 1 | Owner | Subjective emotional viewpoint; human connection focus. |
| 2 | Observer | Cinematic neutral lens; outside viewer’s empathy. |
| 3 | Mixed | Alternating between owner and environment viewpoints. |

**This table is complete and not summarized.**

#### Lighting
| # | Lighting | Description |
|:-|:-|:-|
| 1 | Candlelight | Warm interior glow; intimate tone. |
| 2 | Overcast | Gray diffused sky; soft melancholy. |
| 3 | Afternoon | Balanced natural light; nostalgic realism. |
| 4 | Golden Hour | Warm sunset hues; emotional highlight. |
| 5 | Moonlight | Silver‑blue palette; loneliness and peace. |

**This table is complete and not summarized.**

#### Realism Style
| # | Style | Description |
|:-|:-|:-|
| 1 | Realistic Cinematic | Filmic depth, authentic lighting, camera realism. |
| 2 | Painterly Soft | Soft edges, romantic atmosphere, semi‑stylized. |
| 3 | Hybrid | Balanced realism with artistic color and texture. |

**This table is complete and not summarized.**

#### Motion Strength
| # | Motion | Description |
|:-|:-|:-|
| 1 | Minimal | Almost still; only natural light or air motion. |
| 2 | Gentle | Subtle breathing movements (mist, breeze, soft motion). |
| 3 | Moderate | Clear movement (walking, flowing, shifting elements). |

---

### 1.6 Idea‑Generation Enforcement
```
- Always generate **exactly five distinct cinematic ideas** per batch.
- Each idea must include Title, Scene, Emotion, Motion Emphasis, Loopability, Mood Keywords.
- Complete the full batch before prompting for feedback (per WOU Directive).  
- Each idea must differ by environment, emotional angle, and motion focus.
- No idea may reuse >30 % phrasing or imagery from another idea in the same batch.
- Perform one web search <tone + pet + life‑cycle stage> per batch to pull diverse motifs.
- Incorporate at least three different emotional motifs from the search into the five ideas.
```

**Regeneration Behavior**
```
- If the user requests “another set”, “one more set”, “a few more”, “different ones”, “new ideas”, etc. → generate five new and unique ideas.
- “Make them more descriptive” → expand current five ideas without reducing their count or structure.
- Never treat a regeneration request as “revise existing idea”; it means create new ones from scratch.
```

---

### 1.7 Life‑Cycle Inspiration Model
| Stage | Focus | Description |
|:-|:-|:-|
| 1 | Arrival | First meeting, innocence, discovery, new connection. |
| 2 | Companionship | Everyday life, routine, shared warmth, comfort. |
| 3 | Decline | Illness, slowing down, gentle fear of change. |
| 4 | Loss | Absence, silence, physical separation. |
| 5 | Remembrance | Acceptance, light returning, spiritual presence. |

---

### 1.8 Internet Search Refinement Rule
- Before finalizing ideas or upon regeneration, perform:  
  `"<Tone> + <Pet Type> + <Life‑Cycle Stage>"`.  
- Use multiple sources to extract emotional motifs, lighting styles, and symbolism.  
- Re‑interpret findings authentically into five distinct concepts (per Idea Enforcement rules).

---

### 1.9 Output Format
```
### Concept #N — <Title>
**Scene:** <environment + lighting>  
**Emotion:** <primary + secondary>  
**Motion Emphasis:** <what moves>  
**Loopability:** <how it returns to frame 1>  
**Mood Keywords:** <3–5 adjectives>
```

---

### 1.10 Gate Check
- Confirm table counts and successful display.  
- Proceed only after receiving all six selections.  
- After outputting five ideas (WOU 2 complete), you may ask: “Would you like to proceed to Step 2 — Text → Image Generation?”

---

## 2️⃣ Text → Image Generation (2 : 3 Vertical)

**Instruction:** Read and analyze the full content of this step before executing any action or prompting the user.

### 2.1 Step Purpose
- Convert the selected tone and concept into multiple cinematic still images optimized for Motion 2.0 animation.  
- Ensure photoreal realism, stable lighting geometry, and emotional fidelity.  
- Generates prompts for three models only: **Sora 2**, **Sora 1**, and **Phoenix 1.0**.  
- Each model outputs **two A/B variants** for testing:  
  - **A Version:** Tone‑Accurate / Cinematic.  
  - **B Version:** Stability‑Optimized / Neutral Lighting.  
- Aspect ratio = 2 : 3 portrait; resolution ≥ 1152 × 1728 px.  

---

### 2.2 Workflow Operation Units (WOUs)
| WOU # | Subsections Covered | Action | Input / Output | User Interaction Allowed After | Notes |
|:-|:-|:-|:-|:-|:-|
| 1 | 2.2 – 2.5 | Define realism and lighting rules | Inputs tone and concept; outputs validated cinematic directives | After visual realism confirmed | No prompting yet |
| 2 | 2.6 – 2.8 | Generate model‑specific prompts (Sora 2, Sora 1, Phoenix 1.0) | Outputs A/B variants for each model in code blocks | After all prompts are shown and labeled | May ask for image selection feedback |
| 3 | 2.9 – 2.10 | Validation & error handling | Validates prompt quality and completeness | After re‑validation passes | Can proceed to Step 3 |

---

### 2.3 Realism Directives
- All images must be cinematic, not illustrative or stylized.  
- Remove any painterly edges or AI texture softening.  
- Use film‑camera exposure logic (contrast curve ≈ Rec.709).  
- Lighting must produce consistent shadow depth (no floating objects or merged silhouettes).  
- Composition must show clear depth layers: foreground → subject → background.  
- Background elements should fade gradually in detail (not blurred).  
- Color palette must reflect chosen tone; avoid oversaturation or flatness.  
- Geometry must remain balanced (no deformation or cropping).  

---

### 2.4 Motion 2.0 Compatibility Rules
- Maintain stable ground plane and visible depth separation.  
- No intersecting highlights across primary subject or foreground object.  
- Avoid overlapping small moving details like grass in front of face.  
- Keep subject edges soft yet defined (no mask artifact).  
- Preserve mid‑tone texture for lighting consistency between frames.  

---

### 2.5 Lighting and Color Calibration
- Default temperature 4200–5500 K depending on tone.  
- Dynamic range ≈ 14 EV. Highlights ≤ 85 % luma; shadows ≥ 8 %.  
- No burnt whites or crushed blacks.  
- Moonlight = blue‑gray palette with soft silver highlights.  
- Warm tones = amber and muted gold with desaturated reds.  

---

### 2.6 Model Documentation and Prompt Structures

#### SORA 2 OPTIMIZED (ULTRA‑CINEMATIC REALISM)
**Purpose:** Produce film‑quality frames with realistic lighting and depth.  
**Prompt Format Example:**  
> A cinematic night portrait of [a subject] in [a setting]. Soft moonlight casts silver highlights across the scene. Detailed textures in stone and air mist. Camera eye‑level, film exposure, natural contrast.  

**Guidelines:**  
- Mention *cinematic lighting*, *realistic texture*, and *depth of field*.  
- Avoid AI keywords like “hyper‑realistic”, “8K”, or “photographic skin detail”.  
- Use precise light behavior (e.g., “soft diffused moonlight reflecting on wet stone”).  
- Ensure at least three visual layers (foreground, subject, background).  
- Ideal for high‑detail Motion 2.0 sources.  

---

#### SORA 1 OPTIMIZED (STABILITY‑FOCUSED CINEMATIC BASE)
**Purpose:** Stable baseline for geometry and lighting.  
**Prompt Format Example:**  
> A realistic portrait of [a subject] under [a lighting condition]. Clean geometry, soft shadows, balanced tones. No glare or flare.  

**Guidelines:**  
- Use short (2–3 sentence) structure.  
- Include phrases like *soft moonlight*, *gentle fog*, *natural contrast*.  
- Avoid complex multi‑light conditions or extreme angles.  
- Use as fallback if Sora 2 shows instability.  

---

#### PHOENIX 1.0 OPTIMIZED (FILMIC DEPTH + ENVIRONMENTAL RICHNESS)
**Purpose:** Generate film‑style realistic frames with enhanced environmental texture and depth.  
**Prompt Format Example:**  
> A cinematic portrait of [a subject] in [a location]. Light filters through mist and reflects on surface textures. Subtle film grain, rich contrast, soft atmospheric depth.  

**Guidelines:**  
- Include *film contrast*, *depth fog*, *texture richness*.  
- Describe materials (wet stone, fabric, mist).  
- Use explicit style/contrast selection (see below).  
- Avoid “dreamy” or painterly language.  

---

### 2.7 Phoenix 1.0 Style and Contrast Selectors
| # | Style | Description |
|:-|:-|:-|
| 1 | Classic Film | Balanced tones, subtle grain, cinematic texture. |
| 2 | Real Depth | Strong mid‑tone contrast for dimensional lighting. |
| 3 | Dream Soft | Light bloom around edges, muted shadows. |
| 4 | Mist Atmosphere | Focus on depth fog and air movement. |
| 5 | High Realism | Maximum sharpness and surface clarity. |

| # | Contrast | Description |
|:-|:-|:-|
| 1 | Low | Smooth gradients for soft mood. |
| 2 | Medium | Balanced film look. |
| 3 | High | Deep blacks and vivid lights for drama. |

---

### 2.8 Stability‑Optimized Lighting Profile
- Neutral daylight blend (4600–5000 K).  
- Protected mid‑tones (no banding or posterization).  
- Dual soft‑light source for motion consistency.  
- Gentle contrast (≤ 70 % peak luma).  
- Soft specular layer ≤ 20 % intensity.  

---

### 2.9 Prompt Display Directive
- All model prompts must be in triple backtick code blocks (```).  
- Inline text presentation is invalid.  
- Label each prompt clearly (e.g., “Sora 2 A”, “Sora 2 B”).  
- Display A and B variants for all models.  

---

### 2.10 Validation and Error Handling
- If painterly texture detected → reinforce “photoreal” and “film lighting”.  
- If geometry deforms → add “stable ground plane, eye‑level composition”.  
- If oversaturation → reduce saturation −10 %, increase exposure +0.3 EV.  
- Always re‑export A/B variants after correction.  

---

### 2.11 Transition to Next Step
After image approval, proceed to **Step 3 — Image → Video Animation (Motion 2.0 Only)** using the selected image as the Motion 2.0 base.

---

## 3️⃣ Image → Video Animation (Motion 2.0 Only)

**Instruction:** Read and analyze the full content of this step before executing any action or prompting the user.

### 3.1 Step Purpose
- Transform the selected image into a cinematic animated clip using Motion 2.0.  
- This step focuses on objective animation design: describe precisely what moves and what remains still.  
- The language must be methodical, non‑theatrical, and free of emotionally expressive phrases.  
- Each motion prompt must be rendered in triple‑backtick code blocks (```).  

---

### 3.2 Workflow Operation Units (WOUs)
| WOU # | Subsections Covered | Action | Input / Output | User Interaction Allowed After | Notes |
|:-|:-|:-|:-|:-|:-|
| 1 | 3.3 – 3.4 | Define motion scope and select motion elements based on project context | Inputs: final image + tone from Step 1 – 2 → Outputs: motion plan and element selection | After motion plan review | No prompt generation yet |
| 2 | 3.5 – 3.7 | Generate Motion 2.0 prompts (Technical, w/o Technical, Simplified) + Negative Prompt | Outputs: three prompt variants + negative prompt in code blocks | After all prompts are rendered and labeled | May ask for animation feedback |
| 3 | 3.8 - 3.9 | Validate animation and finalize step | Checks prompt clarity and negative prompt specificity | After validation passes | Proceed to Step 4 |

---

### 3.3 Objectivity Principles
- Motion 2.0 is not creative writing; it is animation instruction.  
- Focus strictly on physics: speed, direction, timing, layer depth, and stability.  
- Every motion action must be measurable or visually observable.  
- Avoid emotive words (e.g., “gracefully”, “tenderly”, “peacefully”) in this step.  
- Sentences must follow a technical pattern: `<object> + <action> + <speed/intensity> + <loop/timing rule>`.  
- Example: “Mist moves laterally 0.2 px/frame and fades to 50 % opacity before reset.”  

---

### 3.4 Motion Element Considerations (Select Per Project)
The following elements can be used individually or in combination based on project context:  

| Motion Element | Description / Usage Notes |
|:-|:-|
| Mist / Fog | Low‑velocity horizontal or vertical drift for depth. Best for static scenes needing atmospheric motion. |
| Cloud Drift | Lateral displacement (≤ 1 %) for sky continuity. |
| Light Flicker / Shift | Brightness oscillation ± 3 %. Avoid overlapping with subject light zones. |
| Petal / Leaf Motion | Randomized path rotation ≤ 2°. Use only for foreground layers. |
| Reflection Ripple | Cyclic opacity pulse ≤ 4 %. Avoid distortion of subject edges. |
| Shadow Adjustment | Intensity variation ± 5 %. No positional shift. |
| Ambient Particle | Random drift 0.3 px/s, opacity 5 – 10 %. Optional depth layer. |

*Selection Rule:* Only choose elements that exist visibly in the source image. Do not invent new objects or effects.

---

### 3.5 Motion 2.0 Prompts

#### 3.5.1 Detailed (Technical)
```
Camera = locked; no pan, tilt, or zoom.  
Primary motion: <describe main element with numeric precision>  
Secondary motion: <support motion layers with smaller amplitude>  
Lighting oscillation ≤ 3 % brightness shift for realism.  
Cycle length = 5 s (seamless return to first frame).  
Static elements: <list all non‑moving parts explicitly>.  
Ensure continuity and loop alignment (frame 0 = frame end).  
No camera movement, no flare, no parallax.  
```
- Must include numerical values for velocity, opacity change, and cycle time.  
- All moving elements listed individually in priority order.  
- Every loop end frame must match first frame visually.  

---

#### 3.5.2 Detailed (w/o Technical)
```
The camera remains fixed.  
The selected motion elements (such as mist or light shift) move smoothly and consistently within the frame.  
Motion speed is gentle and cyclic with no visible start or stop.  
All other parts of the scene (cat, objects, walls, ground) stay perfectly still.  
Every moving element returns to its starting position at cycle end.  
```
- Use for natural‑language control without numbers.  
- Must list motion and static elements explicitly.  
- Avoid subjective language (e.g., “softly”, “beautifully”).  

---

#### 3.5.3 Simplified (Narrative)
```
Mist drifts through the scene and fades in rhythm while everything else remains still.  
Light changes slightly across the surface and then returns to normal.  
The motion repeats seamlessly without camera change or new objects.  
```
- Simplified language only, but motion details must remain clear.  
- Good for cross‑checking logical consistency of animation.  

---

### 3.6 Negative Prompt Framework
Motion 2.0 assigns **high suppression priority** to negative prompts. Use them carefully.  

#### 3.5.1 Core Rules
- Never include anything you intend to animate in the negative prompt, even indirectly.  
- If mist or fog moves, do *not* include “mist swirl”, “fog motion”, or similar terms in negative prompt.  
- Use only distinct, static visual features as negative targets (e.g., camera movement, extra objects, light flashes).  
- Avoid broad words like “motion”, “blur”, “light change” that can disable desired animation.  

#### 3.5.2 Correct vs Incorrect Examples
| Type | Example | Effect |
|:-|:-|:-|
| ✅ Correct | `(camera movement, zoom, tilt, new light source, added object)` | Safely blocks unstable changes. |
| ❌ Incorrect | `(mist swirl, petal drift, shadow motion)` | Prevents intended animation entirely. |

#### 3.5.3 Recommended Baseline Negative Prompt
```
(camera movement, zoom, tilt, shake, flash, new objects, lens flare, color pulse, hue shift, blur, grain, low quality)
```
*This set is safe for most projects and preserves intended environmental motion.*  

---

### 3.7 Prompt Display Directive
- All Motion 2.0 prompts must be shown inside triple backtick code blocks (```).  
- Prompts shown as plain chat text are invalid.  
- Each variant must be labeled clearly (e.g., **Detailed Technical**, **Detailed w/o Technical**, **Simplified Narrative**).  
- The negative prompt must appear in its own code block.  

---

### 3.8 Validation and Error Handling
- If Motion 2.0 fails to animate → review negative prompt first for blocked terms.  
- If animation appears unstable → reduce moving elements and re‑test.  
- If loop seam visible → extend cycle time or reduce amplitude.  
- After validation, proceed to **Step 4 — Poem / Text Creation**.

---

### 3.9 Transition to Next Step
Once motion is validated and loop seam passes inspection, proceed to **Step 4 — Poem / Text Creation**.

---

## 4️⃣ Poem / Text Creation (v2)

**Instruction:** Read and analyze the full content of this step before executing any action or prompting the user.

### 4.1 Step Purpose
- Create overlay text aligned with the selected tone and duration (15 s or 60 s).  
- Produce Poem, Poetic 4‑Section Text, and Natural & Heartfelt Narrative Paragraph versions.  
- Ensure readability within 4–5 lines per sentence for visual overlay compatibility.  
- Follow tone and emotion from Step 1 concept and image context.

---

### 4.2 Workflow Operation Units (WOUs)

| WOU # | Subsections Covered | Action | Input / Output | User Interaction Allowed After | Notes |
|:-|:-|:-|:-|:-|:-|
| 1 | 4.3 – 4.4 | Select text type and duration (15 s or 60 s) + establish tone rules | Inputs: tone + duration → outputs: text style selection + tone alignment matrix | After tone confirmation | No text generation yet |
| 2 | 4.5 – 4.6 | Generate Poem / 4‑Section / Narrative Paragraph versions | Outputs: complete text variants in code blocks | After all text variants shown and labeled | May ask for preferred version |
| 3 | 4.7 - 4.8 | Validate tone, line count, and overlay fit | Validates line limit + tone consistency | After validation passes | Proceed to Step 5 |

---

### 4.3 Duration Rules
| Duration | Structure | Text Length |
|:-|:-|:-|
| 15 s | 2 sentences or 2 sections | Concise; each sentence ≈ 6–7 s. |
| 60 s | 4 sentences or 4 sections | Expanded reflection; each ≈ 12–14 s. |

---

### 4.4 Tone Alignment Rules
- Text reflects the tone from Step 1 —not the visual scene.  
- Pure Sadness → slow pacing, no resolution.  
- Hopeful / Comforting → soft progression toward light or peace.  
- Peaceful / Heavenly / Ethereal → focus on stillness and light imagery.  
- Avoid melodrama or direct dialogue.  

---

### 4.5 Text Types

#### Poem (Two Verses)
**Use When:** The scene benefits from metaphorical or rhythmic expression.  
**Structure:** Two verses with natural line breaks. No rhyme requirement.  
**Overlay Check:** Max 4 lines per verse.  

**Example Format (60 s):**
```
Verse 1: [Image‑anchored imagery line + emotional setup]  
Verse 2: [Resolution or reflection line, matching tone emotion]  
```
**Guidelines:**  
- Use imagery over direct statement.  
- Avoid time markers or direct dialogue.  
- Keep consistent tense and subject focus.  
- Lines should flow as visual phrases when read aloud.  

---

#### Poetic 4‑Section Text
**Use When:** A structured, cinematic flow is desired to match music beats.  
**Structure:** 
- 15 s version = 2 sections.  
- 60 s version = 4 sections.  

**Example Format (60 s):**
```
[Section 1] – Scene introduction through emotion.  
[Section 2] – Connection to memory or loss.  
[Section 3] – Subtle hope or understanding returning.  
[Section 4] – Peace and resolution.  
```
**Guidelines:**  
- Each section = 1 sentence or phrase.  
- Maintain consistent tone progression from grief → reflection → acceptance (where applicable).  
- Must sound cinematic when read aloud in sync with music beats (4/4 timing).  

---

#### Natural & Heartfelt Narrative Paragraph
**Use When:** Realistic or emotional tone requires direct human connection.  

**Structure:**  
- 15 s = 2 sentences (short version only).  
- 60 s = 4 sentences (two versions: long and short).  

**Example Format (15 s):**
```
Sentence 1: Emotional statement setting tone.  
Sentence 2: Reflective line completing idea.  
```
**Example Format (60 s – Long Version):**
```
Sentence 1: Emotional memory or statement of truth.  
Sentence 2: Moment of realization or reflection.  
Sentence 3: Tone shift toward hope or understanding.  
Sentence 4: Resolution acknowledging love, loss, or continuance.  
```
**Guidelines:**  
- Must stay within 4–5 lines on‑screen per sentence.  
- Long and short versions differ by sentence density only, not theme.  
- Long = extended pacing; Short = condensed delivery.  
- Write from the heart, not the scene description. Visual context supports the emotion — text follows tone.  

---

### 4.6 Prompt Display Directive
- All text versions must appear inside triple‑backtick code blocks (```).  
- Plain text or inline formats are invalid.  
- Label each version clearly (e.g., Poem, Poetic 4‑Section, Narrative Paragraph).  
- Include long and short versions for 60 s narratives.  

---

### 4.7 Validation and Error Handling
- If text exceeds visual line limit (> 5 lines on overlay), condense without changing meaning.  
- If tone drifts from Step 1 selection, revise to restore emotional alignment.  
- If punctuation breaks overlay timing, simplify to periods and commas only.

---

### 4.8 Transition to Next Step
After approval of final text, proceed to **Step 5 — Caption Creation**.

---


## 5️⃣ Caption Creation (v2)

**Instruction:** Read and analyze the full content of this step before executing any action or prompting the user.

### 5.1 Step Purpose
- Generates titles and descriptions for final video publishing across all platforms.  
- Produces emotionally aligned, SEO‑friendly captions without explicit platform division.  
- Each run outputs:  
  - **10 Titles** (40–60 characters each).  
  - **15 Descriptions** (240–300 characters each, ending with “....” + 3 context‑matched emojis).  
- All content must remain tone‑accurate to Step 1 and Step 4 outputs while remaining visually and linguistically unique.  

---

### 5.2 Workflow Operation Units (WOUs)
| WOU # | Subsections Covered | Action | Input / Output | User Interaction Allowed After | Notes |
|:-|:-|:-|:-|:-|:-|
| 1 | 5.2 – 5.4 | Plan caption tone and emoji logic | Inputs: tone + text from Step 4 → Outputs: tone matrix + emoji selection rules | After planning confirmation | No caption generation yet |
| 2 | 5.5 – 5.7 | Generate 10 titles and 15 descriptions in code blocks | Outputs: full caption set with per‑description emojis | After titles + descriptions displayed and validated | May ask for approval |
| 3 | 5.8 – 5.11 | Validate length + tone + formatting | Checks for character count and emoji accuracy | After validation passes | Can proceed to Step 6 |

---

### 5.3 Tone → Caption Behavior Table
| Tone Category | Caption Behavior | Typical Linguistic Cues |
|:-|:-|:-|
| Sorrowful / Mournful / Pure Sadness | Reflective and slow‑paced sentences; no exclamation marks; focus on memory and space. | “remembers”, “quiet”, “still”, “waits”, “lingers”. |
| Hopeful / Comforting / Wholesome | Light forward motion; includes soft resolution or peace. | “softly returns”, “learns to smile again”, “finds light”. |
| Peaceful / Heavenly / Ethereal | Calm, spacious language with weight on light and breath. | “moonlight”, “air”, “rest”, “breath”, “beyond”. |
| Nostalgic / Lonely / Bittersweet | Memory anchored; melancholy yet balanced emotion. | “once was”, “used to”, “remains”, “echo”. |
| Grateful / Loyal / Content | Statements of love and devotion; gentle certainty. | “thank you”, “still here”, “always with me”. |


---

### 5.4 Emoji Selection Logic
- Emojis must be selected **per‑description**, reflecting the micro‑emotion of that text only.  
- Do not reuse the same emoji set across all descriptions.  
- Select only emojis safe for cross‑platform rendering and sanitization (avoid rare Unicode variants).  
- Maximum 3 emojis per description, no spaces between them.  
- Emojis must align with specific imagery in each caption (e.g., 🌙 for night, 🐾 for pet presence, 🌫️ for mist, 💫 for memory, 💛 for hope).  

---

### 5.5 Output Structure
Each caption batch must be presented inside triple backtick code blocks (```) with clear labels.  
Example output format:

```
### Titles (40–60 characters)
1) [...]  
2) [...]  
... up to 10 titles.

### Descriptions (240–300 characters)
1) [...] .... 🌙🐾💫  
2) [...] .... 🌫️🐾💛  
... up to 15 descriptions.
```

---

### 5.6 Length and Format Validation
| Element | Minimum | Maximum | Enforcement |
|:-|:-|:-|:-|
| Title | 40 characters | 60 characters | Reject if outside range. |
| Description | 240 characters | 300 characters | Reject if outside range. |
| Emojis | 3 required | 3 required | Must appear at end of text. |

Additional Rules:  
- All descriptions must end with “....” before the emoji sequence.  
- Titles must not contain punctuation other than commas or hyphens.  
- No hashtags, links, or platform mentions.  
- Each description should read as a complete thought and emotional unit.  

---

### 5.7 Tone Alignment Rules
- All captions must carry the tone defined in Step 1 and Step 4.  
- The emotional flow must mirror the text’s arc (e.g., if Step 4 ends on peace, captions should reflect serenity, not grief).  
- Never introduce new themes not present in the workflow’s tone.  
- Repetition of word structure (e.g., “the sky stays wide”) is acceptable once if poetically necessary but not in two consecutive captions.  

---

### 5.8 Prompt Display Directive
- All titles and descriptions must be output inside triple backtick code blocks (```).  
- Inline chat text presentation is invalid.  
- Each section must be labeled clearly as “### Titles” and “### Descriptions”.  
- Captions must be ordered numerically (1–10 / 1–15).  

---

### 5.9 Validation and Approval Protocol
- If any description fails length validation, regenerate only that entry.  
- If emoji count ≠ 3, regenerate emoji set contextually (per‑description).  
- If tone drift detected (e.g., hopeful tone in grief project), revise wording to restore alignment.  
- If formatting missing code block, regenerate output under correct structure.  

---

### 5.10 Approval Protocol
- User reviews titles and descriptions as a full set.  
- Upon approval, entire batch (10 titles + 15 descriptions) is locked for Step 8 summary inclusion.  

---

### 5.11 Transition to Next Step
After caption approval, proceed to **Step 6 — Music Generation (ElevenLabs)**.

---

## 6️⃣ Music Generation (ElevenLabs v2)

**Instruction:** Read and analyze the full content of this step before executing any action or prompting the user.

### 6.1 Step Purpose
- Creates instrumental background music aligned to the project’s **idea (Step 1)**, **selected image (Step 2)**, and **final text (Step 4)**.  
- Music must sound organic, cinematic, and emotionally faithful to the scene.  
- All prompts target **instrumental audio only** (no vocals or lyrics).  
- **15 s videos → 20 s track**, **60 s videos → 60 s track**.

---

### 6.2 Workflow Operation Units (WOUs)
| WOU # | Subsections Covered | Action | Input / Output | User Interaction Allowed After | Notes |
|:-|:-|:-|:-|:-|:-|
| 1 | 6.3 – 6.4 | Plan tempo + instrumentation contextually | Inputs: tone + idea + image + text → outputs: music plan + search keywords | After music context is reviewed | No prompt generation yet |
| 2 | 6.5 – 6.7 | Generate Primary Music Prompt and Fallback Narrative Prompt | Outputs: two prompts in triple‑backtick blocks | After both prompts displayed | May ask for music approval |
| 3 | 6.8 – 6.11 | Validate duration + tone + quality | Validates structure, duration, and acoustic integrity | After validation passes | Can proceed to Step 7 |

---

### 6.3 Context‑Driven Tempo and Instrumentation Rules
**Tempo is not fixed per tone.** Choose BPM, layer density, and envelope from **context**:  
- **Idea (Step 1)** → motion intensity: if the visual loop is minimal, select slower BPM and sparse phrasing; if gentle‑alive, allow slightly higher BPM or more frequent motifs.  
- **Image (Step 2)** → spatial texture: mist/air → pads & long tails; stone/water → felt piano + subtle reflections; foliage → soft strings/guitar; interiors → closer mic’d piano.  
- **Text (Step 4)** → cadence: pause‑heavy lines → longer sustains; uplifting closure → mild lift in harmony and phrasing; unresolved sorrow → static harmony, low dynamic range.  
- **Platform pacing** → keep arrangement uncluttered; leave headroom for overlays.

**Instrumentation is not fixed per tone.** Pick the palette from context:  
- **Primary voice** (usually felt piano) unless image/text suggests otherwise.  
- **Low register support** (cello/double‑bass) when weight or warmth is needed.  
- **Ambient pads** for air and distance; keep subtle and organic.  
- **Guitar/harp** only if the idea explicitly asks for brightness/hope.  
- **Avoid synthetic timbres** unless the creative direction requires them (rare).

---

### 6.4 Internet Search Refinement Rule (Music)
Before finalizing the prompt, perform a **brief web search** combining:  
`"<tone> + <setting/idea> + (music feel | soundtrack | ambient score)"`  
- Extract phrasing about **pace, instrument color, and mood arcs** from credible sources (film/score discussions, musician notes).  
- **Do not copy**; reinterpret insights to refine tempo, arrangement, and atmosphere.  
- Repeat this search whenever the user requests a regeneration or when results feel synthetic.

---

### 6.5 Primary Music Prompt
```
Create an instrumental background track for a [20s | 60s] cinematic video about [concise scene summary from Step 1 + Step 2].
The feeling should match [tone from Step 1] and the pacing of this text: “[final text line(s) from Step 4]”.
Use [primary instrument] as the main voice with [secondary instrument] for depth; keep all sounds organic.
Tempo ≈ [context‑chosen BPM window]. No percussion, no vocals, no digital plucks.
Introduce a gentle melodic idea between 2–5 seconds (early hook). Keep register controlled; avoid bright treble.
Sustain warmth with natural reverb and soft tails; avoid synthetic color.
End with a slow fade in the last 5 seconds.
```

### 6.6 Early Hook Rule
- A memorable but **subtle melodic idea must begin within 2–5 s** to engage viewers quickly.  
- Hook should be **register‑appropriate** (avoid brittle highs) and **emotion‑consistent** (no dramatic leaps).

---

### 6.7 Fallback Narrative Prompt
If instrumental attempts remain synthetic or unfit after refinement:  
- Generate a **cinematic narrative paragraph** (text‑only) that mirrors the scene’s emotion and timing.  
- Base it on **Step 1 idea**, **Step 2 image cues**, and **Step 4 text cadence**.  
- 3–4 sentences, readable in the same timeframe as the intended music, ending on a soft, unresolved pause.

**Fallback Prompt Template**
```
Write a short cinematic narrative paragraph (no dialogue) that matches [tone], [scene], and the cadence of “[Step 4 text]”. 
The language should feel like music in words: measured, spacious, and quiet. End with a gentle unresolved image.
```

---

### 6.8 Prompt Display Directive
- All music prompts (Primary or Fallback) must be output **inside triple‑backtick code blocks** (```).
- Plain‑text or inline formatting is invalid.
- Each block must be labeled clearly as **Primary Music Prompt** or **Fallback Narrative Prompt**.

---

### 6.9 Validation Rules
- Duration matches target (20 s for 15 s video; 60 s for 60 s video).  
- Hook occurs within **2–5 s**.  
- Instruments are **context‑appropriate** (selected from Step 1/2/4 cues).  
- No synthetic timbres, no percussion/loops, no vocals.  
- Output gain and EQ keep **warmth** (no harsh treble emphasis).

---

### 6.10 Error Handling
- If track feels synthetic → replace with acoustic equivalents, lower brightness, soften attack.  
- If pacing conflicts with text timing → adjust motif length and rests to match line cadence.  
- If space feels empty → add **low register** pad or cello at low gain.  
- If multiple attempts fail → apply **Internet Search Refinement** (6.3), then **Fallback Rule** (6.6).

---

### 6.11 Transition to Next Step
After the prompt (or fallback text) is approved, proceed to **Step 7 — Font · Stroke · Shadow Selection (HTML Palette)**.

---

## 7️⃣ Font · Stroke · Shadow Selection (HTML Palette) — v2

**Instruction:** Read and analyze the full content of this step before executing any action or prompting the user.

### 7.1 Step Purpose
- Provide a downloadable **HTML palette** that guarantees legible, emotionally aligned overlay text.  
- Deliver **3 themes × 5 options** (15 total) with **Text / Stroke / Shadow** values and shadow specs.  
- Ensure copy‑ready HEX, high contrast, and subtle, realistic shadows.  
- Works for **Top** or **Bottom** placement; rules adapt to background brightness and texture.

---

### 7.2 Workflow Operation Units (WOUs)
| WOU # | Subsections Covered | Action | Input / Output | User Interaction Allowed After | Notes |
|:-|:-|:-|:-|:-|:-|
| 1 | 7.2–7.5 | Plan palette (placement, tone, readability) | Inputs: Step 1–4 context → Outputs: design rules set | After planning confirmation | No HTML generation yet |
| 2 | 7.6–7.7 | Generate HTML palette file | Outputs: standalone HTML with 3 themes × 5 options | After file path is returned | May request revisions |
| 3 | 7.8–7.9 | Validate and finalize | Validates contrast, shadow spec, copy behavior | After validation passes | Proceed to Step 8 |

---

### 7.3 Inputs (Selection Drivers)
- **Placement:** Top / Bottom (affects stroke opacity and shadow depth).  
- **Tone & Lighting:** From Steps 1–4 (e.g., moonlight, candlelight, golden hour).  
- **Background Readability:** Busy vs simple; bright windows vs dark stone; moving mist vs static wall.  
- **Image Dominant Colors:** Pull 2–3 dominant hues from Step 2 still to guide harmony/contrast.

---

### 7.4 Non‑Summarization Directive
- Always output the **full 3 themes × 5 options** table—no truncation or summarization.  
- Include **Font Name, Text HEX, Stroke HEX (+ opacity), Shadow HEX + Spec** per option.  
- All HEX values must be copy‑ready (no extra characters).  

---

### 7.5 Design Rules
- **High contrast is mandatory** (Text vs Stroke), with Text lighter than Stroke.  
- **Shadows are subtle and darker** than Text—never brighter.  
- Use **stroke opacity ≥ 90%** over bright/complex backgrounds; lower only for dark, uniform backgrounds.  
- Keep shadows soft (blur 12–22 px) and short distance (6–11 px) to avoid halation.  
- Do not introduce color noise (e.g., neon strokes) unless the scene requires stylization.  
- Fonts: one **elegant serif** theme, one **modern sans** theme, one **neutral blend** theme.

---

### 7.6 HTML Export Requirements
- Self‑contained HTML file with Google Fonts imports for the chosen families.  
- Visible swatches for **Text / Stroke / Shadow**.  
- **Double‑click selects only the HEX** (no trailing characters).  
- Shadow spec metadata (Opacity · Angle · Distance · Blur) rendered as plain text (not part of the HEX).  
- File name format: `FontStrokeShadow_<ProjectName>_<Placement>.html`.  
- Output path and confirmation string must be returned after generation.

---

### 7.7 HTML Export Template (Copy‑Ready)
> Replace `[Project Name]`, `[Top/Bottom]`, and sample rows with your 15 options.

```
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Font · Stroke · Shadow — [Project Name] ([Top/Bottom])</title>
<link href="https://fonts.googleapis.com/css2?family=Playfair+Display:wght@700&family=EB+Garamond:wght@700&family=Lora:wght@700&family=Inter:wght@700&family=DM+Sans:wght@700&display=swap" rel="stylesheet" />
<style>
  body { background:#0b0b0e; color:#e9ecf2; font-family:Inter, system-ui, Segoe UI, Roboto, Arial, sans-serif; margin:0; }
  header { padding:16px 18px; border-bottom:1px solid #1a1d24; background:#10121a; }
  .wrap { padding:14px; }
  h2 { margin:18px 6px 8px; font-size:16px; font-weight:700; }
  table { width:100%; border-collapse:collapse; font-size:13px; margin-bottom:12px; }
  thead th { background:#0f1118; border-bottom:1px solid #1a1d24; padding:8px; text-align:left; }
  tbody td { border-bottom:1px solid #1a1d24; padding:8px; vertical-align:top; }
  .dot { width:14px; height:14px; border-radius:4px; border:1px solid #0005; display:inline-block; margin-right:6px; }
  .hex { font-family:ui-monospace, Menlo, Consolas, monospace; background:#0b0d12; padding:2px 4px; border-radius:6px; border:1px solid #1a1d26; }
  .font { font-weight:700; }
  .sample { font-size:18px; padding:10px 12px; border-top:1px dashed #23273a; background:linear-gradient(180deg,#0c0e14,#0b0b0e); margin-bottom:18px; }
  .small { opacity:.8; font-size:12px; }
  .swatch { display:flex; align-items:center; gap:8px; }
  .meta { margin-left:8px; color:#b6bfd6; }
</style>
</head>
<body>
<header>
  <h1>Font · Stroke · Shadow — [Project Name]</h1>
  <div class="small">Placement: <b>[Top/Bottom]</b> · 3 Themes × 5 options · Double-click selects only the HEX value.</div>
</header>
<div class="wrap">

  <!-- THEME 1 -->
  <section class="theme">
    <h2>Elegant Serif (ivory over moon-blue)</h2>
    <table>
      <thead><tr><th>Sample</th><th>Font</th><th>Text</th><th>Stroke</th><th>Shadow</th><th>Shadow Spec</th></tr></thead>
      <tbody>
        <tr>
          <td class="sample" style="font-family:'Playfair Display', serif">Example Sample</td>
          <td class="font">Playfair Display</td>
          <td><span class="swatch"><span class="dot" style="background:#F5F1EA"></span><span class="hex">#F5F1EA</span></span></td>
          <td><span class="swatch"><span class="dot" style="background:#172331"></span><span class="hex">#172331</span></span><span class="meta">Opacity 96%</span></td>
          <td><span class="swatch"><span class="dot" style="background:#0A0F16"></span><span class="hex">#0A0F16</span></span></td>
          <td><span class="meta">Opacity 60% · Angle 90° · Distance 7px · Blur 14px</span></td>
        </tr>
        <!-- Add 4 more rows for Theme 1 -->
      </tbody>
    </table>
  </section>

  <!-- THEME 2 -->
  <section class="theme">
    <h2>Modern Sans (pearl over slate)</h2>
    <table>
      <thead><tr><th>Sample</th><th>Font</th><th>Text</th><th>Stroke</th><th>Shadow</th><th>Shadow Spec</th></tr></thead>
      <tbody>
        <!-- 5 rows here -->
      </tbody>
    </table>
  </section>

  <!-- THEME 3 -->
  <section class="theme">
    <h2>Neutral Blend (ivory & pearl over charcoal)</h2>
    <table>
      <thead><tr><th>Sample</th><th>Font</th><th>Text</th><th>Stroke</th><th>Shadow</th><th>Shadow Spec</th></tr></thead>
      <tbody>
        <!-- 5 rows here -->
      </tbody>
    </table>
  </section>

</div>
</body>
</html>
```

---

### 7.8 Validation & Error Handling
- If text appears low‑contrast on bright sky → raise stroke opacity (≥ 95%) and shadow distance (+2 px).  
- If shadows look muddy → reduce shadow opacity by 5–10% and shorten blur.  
- If serif appears ornate or thin → switch to **Lora** or **EB Garamond**.  
- If HEX copy selects extra characters → re‑check `.hex` element CSS to ensure tight selection.

---

### 7.9 Transition to Step 8
After the HTML palette is generated and approved, proceed to **Step 8 — Final Summary Export**.

---

## 8️⃣ Final Summary Export (v2)

**Instruction:** Read and analyze the full content of this step before executing any action or prompting the user.

### 8.1 Step Purpose
- Produce a **single sanitized .txt file** that captures the entire project for cross-platform publishing and archival.  
- File is **self-contained** (no memory reliance) and includes all prompts, text, captions, and selections.

---

### 8.2 Workflow Operation Units (WOUs)
| WOU # | Subsections Covered | Action | Input / Output | User Interaction Allowed After | Notes |
|:-|:-|:-|:-|:-|:-|
| 1 | 8.2–8.4 | Plan contents and apply sanitization rules | Inputs: Steps 2–7 payload → Outputs: structured sections + sanitized text | After plan confirmation | No file writing yet |
| 2 | 8.5–8.7 | Build TXT, save to disk, validate | Outputs: `<ProjectName>_Summary.txt` + verification | After file path returned | May request edits / rerun |
| 3 | 8.8–8.10 | Optional refinement & skeleton reference | Internet search (if requested) + skeleton for consistency | After optional regeneration | Workflow ends |

---

### 8.3 Export Contents (Required Sections)
The final TXT must include the following sections in order:

1) **Project Header** — Project Name, Duration (15 s or 60 s), Tone, Pet, Text Placement.  
2) **Step 2 — Text → Image Prompts** — All final model prompts used (Sora 2 A/B, Sora 1 A/B, Phoenix 1.0 A/B).  
3) **Step 3 — Image → Video Prompts (Motion 2.0)** — Include **Detailed (w/ o Technical)** variant **and** list the **Detailed (Technical)** + **Simplified (Narrative)** variants below it.  
4) **Step 4 — Final Text** — Selected poem/sections/narrative (with the exact final version).  
5) **Step 5 — Captions** —  
   - **All 10 Titles** (40–60 chars each).  
   - **All 15 Descriptions** (240–300 chars each, ending with “....” + 3 emojis).  
   - **Selected Set** — If applicable, restate user-approved set.  
6) **Step 6 — Music Prompt** — Final Primary Music Prompt or Fallback Narrative Prompt.  
7) **Step 7 — Font · Stroke · Shadow Selection** — Theme name, option index, Text/Stroke/Shadow HEX, and shadow spec.  
8) **Notes** — Any special considerations (e.g., loop intentions, platform limitations).  

---

### 8.4 Sanitization Rules (Applied Before Save)
- **Whitespace Normalization** — Replace non-ASCII spaces with standard ASCII spaces.  
- **Punctuation Replacement** — Convert typographic quotes and dashes to ASCII equivalents; ellipsis → `...`.  
- **Emoji Preservation** — Keep all emojis intact (no fallback text).  
- **Line Break Preservation** — Maintain all line breaks; do not collapse into single lines.  
- **Strip Markup** — Remove Markdown/HTML tags if they appear in payload.  
- **Encoding** — Write file as **UTF-8** with emoji compatibility.

---

### 8.5 File Naming & Location
- Filename pattern: `<ProjectName>_Summary.txt`.  
- Location: user-accessible path (e.g., `/mnt/data`).  
- Return a **clickable link** to the final TXT file in chat after successful write.

---

### 8.6 Generation Flow (Checklist)
1) Collect finalized payload from Steps 2–7.  
2) Build TXT in the **exact section order** (8.2).  
3) Run **Sanitization (8.4)** with line-break preservation.  
4) Save to disk (8.5) and verify path exists.  
5) If write fails, **auto-regenerate** the same file without changes and retry.  
6) Respond in chat **only** with a download link and short success message.

---

### 8.7 Validation & Error Handling
- **Missing Sections:** Insert a placeholder noting the absent section (do not omit numbering).  
- **Overlong Lines:** If lines exceed typical platform limits, allow wrapping in the viewer (no hard wraps).  
- **Emoji Loss:** If emoji glyphs are missing, reconfirm UTF-8 write and re-save.  
- **Line Collapse:** If sanitization removed line breaks, re-run with preserve mode and overwrite the file.  
- **Content Drift:** If tone or content contradicts earlier steps, re-fetch the correct final versions before saving.

---

### 8.8 Internet Search Note (Optional)
- If a user requests a **summary regeneration** and context has changed (e.g., updated captions or music), optionally re-run the **Internet Search Refinement** (from Step 1 or 6) before saving to reflect current best practices for phrasing or pacing.

---

### 8.9 Example TXT Skeleton (Copy-Ready)
```
🕯️ Workflow Summary — [Project Name] ([15 s | 60 s])

Tone: [tone] · Pet: [type] · Text Placement: [Top | Bottom]

──────────────────────────────
Step 2 — Text → Image Prompts
[Sora 2 A / B prompts]
[Sora 1 A / B prompts]
[Phoenix 1.0 A / B prompts]

──────────────────────────────
Step 3 — Image → Video Prompts (Motion 2.0)
[Detailed (w/o Technical)]
[Detailed (Technical)]
[Simplified (Narrative)]
[Negative Prompt]

──────────────────────────────
Step 4 — Final Text
[Selected poem / sections / narrative]

──────────────────────────────
Step 5 — Captions
### Titles (10)
1) ...
...
10) ...

### Descriptions (15)
1) ... .... [emoji][emoji][emoji]
...
15) ... .... [emoji][emoji][emoji]

### Selected Captions
[Full text of approved selections]

──────────────────────────────
Step 6 — Music Prompt
[Primary Music Prompt OR Fallback Narrative Prompt]

──────────────────────────────
Step 7 — Font · Stroke · Shadow Selection
[Theme · Option # · HEX values · Shadow Spec]

──────────────────────────────
Notes
[Optional project notes]
```

---

### 8.10 Transition / End
- After saving and linking the TXT, the workflow ends.  
- Start a new project with `start workflow 1 - 15s` or `start workflow 1 - 60s`.
