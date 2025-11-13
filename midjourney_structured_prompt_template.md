# Midjourney Structured Prompt Template

## Template Structure

```
Art Style: [style description with rendering technique and visual qualities]

MANDATE: [List all core required elements that MUST appear in the frame. Specify what must not be omitted, cropped, or misread.]

Ordered description
[NUMBER]) [LAYER NAME] ([layer purpose/role])
- [Sub-element 1]: [detailed description with visual specifics]
- [Sub-element 2]: [detailed description with visual specifics]
- [Sub-element N]: [detailed description with visual specifics]

[Repeat for each layer, ordered by importance]

[COMPOSITION NUMBER]) Composition & framing
- [Camera specifications, aspect ratio, focal points, spatial relationships]

[LIGHTING NUMBER]) Lighting & atmosphere
- [Light sources, color temperature, atmospheric effects, key/fill/rim lighting]

[COLOR NUMBER]) Color palette
- [Primary colors, accent colors, contrast relationships]

[MOTION NUMBER]) Motion/technical notes
- [Animation timing, movement patterns, technical considerations, anti-flicker intent]

--niji 6 --ar 2:3 [additional parameters as needed]
```

## Layer Ordering Principles

### Priority Hierarchy
Layers are numbered and ordered from **most important to least important**:
1. **Hero/Primary Subject** - The main focus (character, creature, central object)
2. **Secondary Subject(s)** - Supporting elements that interact with or frame the hero
3. **Environment/Setting** - Background elements, props, atmosphere
4. **Composition & Framing** - Camera and spatial arrangement
5. **Lighting & Atmosphere** - Light quality and atmospheric effects
6. **Color Palette** - Color relationships and harmony
7. **Motion/Technical Notes** - Animation and technical specifications

### Detail Density Rule
**Higher importance = More detail**
- Top layers (1-2): Richest detail with specific measurements, textures, materials, spatial relationships
- Middle layers (3-4): Moderate detail focusing on key visual qualities
- Lower layers (5-7): Concise descriptions of overall qualities and relationships

---

## Character Description Guidelines

When describing a **person/main character**, use this subsection structure:

### Standard Character Subsections:

**Identity & build:**
- Character type (age, archetype, physique)
- Key personality/role indicators

**Pose & orientation:**
- Full-body or cropped view specification
- Position in frame (left/center/right, foreground/midground)
- Viewing angle (front, three-quarter, rear, profile)
- Body position and stance (mid-stride, seated, leaning, etc.)
- Lean/tilt angles if dynamic
- Movement direction and path
- Head/shoulder orientation and gaze direction

**Silhouette:**
- Silhouette clarity and readability
- Rim lighting and edge definition
- Limb separation and pose clarity

**Outfit:**
- Clothing style and materials
- Color and trim details
- Footwear and visible accessories
- Environmental effects on clothing (wetness, wind, dirt)
- Hair style and condition

**Gear carried:** (if applicable)
- Primary gear (bags, weapons, tools)
- Attachment method (cross-body, belt, harness)
- Size and profile (compact vs bulky)
- Special items or talismans
- Visual accents (glows, charms, emblems)

**Scale:**
- Character size relative to frame height (e.g., "12-18% of frame height")
- Relationship to other elements
- Hero subject clarity

---

## Art Style Section

**Format:** `Art Style: [aesthetic] + [rendering technique] + [visual qualities]`

**Examples:**
- `Art Style: anime/ghibli/lofi style, clean cel shading with soft natural gradients.`
- `Art Style: realistic cinematic, filmic depth with authentic lighting, camera realism with natural contrast.`
- `Art Style: painterly soft, romantic atmosphere with soft edges, semi-stylized textures.`
- `Art Style: hybrid photorealism, balanced realism with artistic color grading and atmospheric depth.`

---

## MANDATE Section

**Purpose:** Define core required elements that must appear in the frame. Prevent common misreads or omissions.

**Format:**
```
MANDATE: Include [ELEMENT A] AND [ELEMENT B] in the same frame.
Do not omit or crop [CRITICAL_ELEMENT].
Avoid [COMMON_MISREAD].
```

**Examples:**
```
MANDATE: Include BOTH the colossal world turtle (head + one fore flipper visible)
AND a full-body human runner in the same frame. Do not omit or crop the runner.
Avoid island/rock misread.
```

```
MANDATE: Include the full memorial stone (inscribed text visible) AND the
resting cat in the foreground. Ensure moonlight illuminates both elements clearly.
Avoid silhouette-only rendering of the stone.
```

**When to use:**
- Multiple subjects that must coexist in frame
- Elements commonly cropped by composition AI
- Visual elements prone to misinterpretation
- Scale relationships that must be maintained

---

## Layer Description Patterns

### Pattern 1: Primary Subject (Creature/Character/Object)

```
1) [Subject Name] ([core role/relationship to scene])
- [Anatomy Part 1]: [size, placement, texture, detail level]; [visual accents, material properties]
- [Anatomy Part 2]: [position, distinctive features]; [lighting interaction, effects]
- [Anatomy Part N]: [relationship to other elements]; [atmospheric integration]
- [Environmental interaction]: [how subject affects surroundings - wakes, shadows, disturbances]
```

### Pattern 2: Secondary Subject (Supporting Character/Element)

```
2) [Subject Name] ([clarification of role and importance])
- Identity & build: [character type, physique, demeanor]
- Pose & orientation: [full-body/cropped, position, angle, stance, movement]
- Silhouette: [clarity, rim lighting, readability notes]
- Outfit: [clothing, materials, colors, environmental effects]
- Gear carried: [items, attachment, profile, special details]
- Scale: [size relative to frame and other elements]
```

### Pattern 3: Environment/Setting

```
3) Environment & props ([atmospheric role])
- [Surface/ground]: [material, texture, path/structure]; [details, weathering, micro-features]
- [Feature 1]: [placement, description, relationship to subjects]
- [Feature 2]: [materials, scale, visual accents]
- [Atmospheric elements]: [particles, effects, distant features]
```

### Pattern 4: Composition & Framing

```
N) Composition & framing
- [Camera type/style], [height/eye-level], [focal length equivalent]; [aspect ratio]
- [Horizon placement]; [subject positioning]; [focal points]
- [Depth/parallax elements]; [framing devices]
- [Scale/distance notes for key elements]
```

### Pattern 5: Lighting & Atmosphere

```
N) Lighting & atmosphere
- [Base lighting type] (~[color temp in K]) with [key light description] ([azimuth]°, [elevation]°)
- [Fill/bounce light sources] from [direction/surface]
- [Specular highlights] on [surfaces]; [atmospheric effects]
- [Visibility notes for clarity]; [special light sources and their role]
```

### Pattern 6: Color Palette

```
N) Color palette
- [Primary color relationships] vs [contrasting colors]
- [Material/surface colors]; [accent colors]
- [Atmospheric color shifts]
```

### Pattern 7: Motion/Technical Notes

```
N) Motion/technical notes
- [Element 1 motion]: ~[timing] s; [Element 2]: ~[timing] s; [Element 3]: [timing range] s with ~[phase] s offset
- [Longer period motions]; [looped effects]
- Anti-flicker intent via [technical approaches]
- [Geometry/spatial locks for stability]
```

---

## Midjourney Parameters

**Required:**
```
--niji 6 --ar 2:3
```

**Optional (add as needed):**
```
--style raw          # Raw style (less interpretation)
--style expressive   # More expressive/stylized
--style cute         # Cute/chibi aesthetic
--style scenic       # Scenic/landscape focus
--q 2               # Quality (default 1, max 2)
--s [0-1000]        # Stylization (default 100)
--c [0-100]         # Chaos/variation (default 0)
--weird [0-3000]    # Weirdness (default 0)
--tile              # Tileable pattern
--video             # Generate creation video
--iw [0.5-2]        # Image weight (when using image prompt)
```

**Aspect Ratio Options:**
- `--ar 2:3` - Vertical portrait (default for pet memorial workflow)
- `--ar 3:2` - Horizontal landscape
- `--ar 1:1` - Square
- `--ar 16:9` - Widescreen

---

## Example Prompt Breakdown

### Simple Scene (3 core layers + standard sections)

```
Art Style: anime/ghibli/lofi style, clean cel shading with soft natural gradients.

MANDATE: Include both the memorial stone (full inscription visible) AND the
resting cat in the foreground. Ensure moonlight illuminates both elements.

Ordered description
1) Cat (primary subject, peaceful rest)
- Body: curled sleeping pose, left-of-center foreground; fluffy long-haired tortoiseshell with amber/black patches; tail wrapped around body; gentle rise-fall breathing motion
- Head: resting on paws, eyes closed, whiskers catching moonlight rim; peaceful expression
- Environmental interaction: soft grass depression beneath, light dew on fur tips

2) Memorial stone (emotional anchor, background right-third)
- Form: rounded river stone, waist-height, moss-edged base; smooth granite with warm gray tone
- Inscription: carved name with dates, readable script; wildflower offerings at base
- Lighting: direct moonlight on inscription surface; soft glow effect on lettering

3) Environment & setting (peaceful night garden)
- Ground: soft grass meadow with scattered wildflowers; gentle slope
- Background: distant tree line silhouette; star field; wispy clouds
- Atmosphere: light ground mist, firefly specks, still air

4) Composition & framing
- Eye-level, 50mm equivalent; vertical 2:3
- Cat foreground left; stone background right-third; rule-of-thirds balance
- Horizon at upper-third; clear sightline from cat to stone

5) Lighting & atmosphere
- Moonlight key (~4200K) from upper-right (60° azimuth, 45° elevation)
- Soft ambient fill from sky scatter; blue-silver highlights
- Warm glow on inscription (subtle, not key light)
- Clear air with light mist at ground level

6) Color palette
- Cool blue-silver moonlight vs warm amber cat fur
- Muted gray stone; moss greens; soft flower pastels
- Deep blue night sky with lighter horizon band

7) Motion/technical notes
- Breathing motion: ~4s cycle, subtle rise-fall
- Mist drift: ~8s lateral movement; fireflies: random flicker 0.8-1.2s
- Shadow crawl: 12s slow progression
- Locked geometry; stable exposure for anti-flicker

--niji 6 --ar 2:3 --style raw --q 2
```

### Complex Scene (5+ layers)

Use the world turtle example provided as reference - it demonstrates:
- Highly detailed primary subject (turtle) with multiple anatomical subsections
- Character subject with full subsection breakdown (runner)
- Rich environmental layer with props and mystical elements
- Standard composition, lighting, color, and motion sections
- Appropriate level of detail for each layer priority

---

## Tips for Using This Template

1. **Start with MANDATE** - Identify core required elements first
2. **Count your layers** - Typically 3-7 depending on scene complexity
3. **Order by visual importance** - What draws the eye first?
4. **Add detail proportionally** - Top layers get the most description
5. **Use character guidelines** - When describing people, follow the 6-subsection pattern
6. **Be specific with measurements** - Use angles, percentages, distances where helpful
7. **Describe spatial relationships** - How elements relate in 3D space
8. **Consider lighting interactions** - How light reveals or conceals elements
9. **End with motion notes** - Even for still images, describe implied motion or stability
10. **Test and iterate** - Adjust layer count and detail based on results

---

## Template Variations

### Minimal Scene (3 layers)
1. Primary Subject
2. Environment & Setting
3. Composition/Lighting/Color/Motion (can be combined)

### Standard Scene (5 layers)
1. Primary Subject
2. Secondary Subject/Environment
3. Environment/Props
4. Composition & Framing
5. Lighting/Color/Motion (combined or separate)

### Complex Scene (7+ layers)
1. Primary Subject (detailed anatomy)
2. Secondary Subject (character with full subsections)
3. Tertiary Elements
4. Environment & Props
5. Composition & Framing
6. Lighting & Atmosphere
7. Color Palette
8. Motion/Technical Notes

Adjust based on scene needs!
