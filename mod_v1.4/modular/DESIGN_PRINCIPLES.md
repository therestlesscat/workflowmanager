# CRITICAL DESIGN PRINCIPLES - MODULAR WORKFLOW SYSTEM

## 🚨 ABSOLUTE RULE: ZERO HARDCODED WORKFLOW-SPECIFIC VALUES 🚨

This system is designed to be **100% generic and reusable** across ANY workflow type (video generation, e-commerce, content creation, data processing, etc.).

### ❌ NEVER DO THIS:

```python
# ❌ WRONG - Hardcoded workflow-specific field names
if 'aesthetic_concepts' in data:
    concepts = data['aesthetic_concepts']

# ❌ WRONG - Hardcoded workflow-specific values
groups = ['sora', 'leonardo', 'midjourney']

# ❌ WRONG - Hardcoded workflow-specific logic
if field_name == 'aesthetic_title':
    display_name = "Aesthetic Title"
```

### ✅ ALWAYS DO THIS:

```python
# ✅ CORRECT - Configurable from workflow JSON
parent_key = inputs['parent_array_key']  # Could be 'aesthetic_concepts', 'products', 'categories'
if parent_key in data:
    items = data[parent_key]

# ✅ CORRECT - Retrieved dynamically from state/config
groups = self.state.get('_all_groups') or []

# ✅ CORRECT - Generic formatting
display_name = field_name.replace('_', ' ').title()
```

---

## Core Principles

### 1. Configuration Over Code
**ALL workflow-specific logic belongs in workflow JSON files, NOT in Python code.**

- Field names → JSON configuration
- Group definitions → JSON configuration
- Display labels → JSON configuration
- Prompts → JSON configuration
- Validation rules → JSON configuration

### 2. Generic Module Design
Every module must work with **ANY** data structure, not just one specific workflow.

**Required Module Design Pattern:**
```python
class GenericModule(Module):
    """
    Generic module that works with configurable data structures.

    ❌ BAD: "Module for aesthetic concept selection"
    ✅ GOOD: "Module for hierarchical data selection"
    """

    @property
    def inputs(self):
        return [
            ModuleInput(
                name="data_key",  # ✅ Configurable key name
                type="string",
                required=True,
                description="Key name in data object (e.g., 'products', 'concepts')"
            ),
            ModuleInput(
                name="display_fields",  # ✅ Configurable fields
                type="array",
                required=True,
                description="Array of field names to display"
            )
        ]
```

### 3. Dynamic Field Access
Always access fields dynamically using configurable keys.

```python
# ✅ CORRECT - Dynamic field access
for field_name in display_fields:
    value = item.get(field_name, '')
    print(f"{field_name}: {value}")

# ❌ WRONG - Hardcoded field access
print(f"Title: {item['aesthetic_title']}")
print(f"Description: {item['aesthetic_description']}")
```

### 4. State-Based Group Management
Groups must be defined in workflow JSON and stored/retrieved from state.

```python
# ✅ CORRECT - Groups from workflow JSON config
groups = inputs['groups']  # Defined in workflow JSON
self.state.set('_all_groups', list(groups.keys()))

# Later...
all_groups = self.state.get('_all_groups', [])

# ❌ WRONG - Hardcoded groups
groups = ['sora', 'leonardo', 'midjourney']
```

### 5. No Workflow Assumptions
Never assume a specific workflow structure, field names, or data format.

```python
# ❌ WRONG - Assumes aesthetic concepts workflow
if 'aesthetic_concepts' in data:
    for concept in data['aesthetic_concepts']:
        title = concept['aesthetic_title']

# ✅ CORRECT - Works with any workflow
parent_key = inputs['parent_array_key']
title_field = inputs['title_field']
if parent_key in data:
    for item in data[parent_key]:
        title = item.get(title_field, 'Untitled')
```

---

## Code Review Checklist

Before committing ANY code to engine/ or modules/, verify:

- [ ] ✅ No hardcoded field names (like 'aesthetic_title', 'sora', 'video_prompts')
- [ ] ✅ No hardcoded data structure assumptions
- [ ] ✅ All workflow-specific values come from inputs or configuration
- [ ] ✅ Module works with at least 2 different theoretical workflows
- [ ] ✅ No hardcoded groups, categories, or classification names
- [ ] ✅ Module documentation doesn't mention specific workflows
- [ ] ✅ Error messages don't mention workflow-specific terms

---

## Examples of Generic vs. Workflow-Specific Code

### Example 1: Data Selection Module

```python
# ❌ WORKFLOW-SPECIFIC
class SelectAestheticConceptModule(Module):
    """Select from aesthetic concepts"""

    def execute(self, inputs, context):
        concepts = data['aesthetic_concepts']  # ❌ Hardcoded key
        for concept in concepts:
            title = concept['aesthetic_title']  # ❌ Hardcoded field
            ideas = concept['ideas']            # ❌ Hardcoded field

# ✅ GENERIC
class SelectFromHierarchicalDataModule(Module):
    """Select from any two-level hierarchical data structure"""

    def execute(self, inputs, context):
        parent_key = inputs['parent_key']           # ✅ Configurable
        child_key = inputs['child_key']             # ✅ Configurable
        display_fields = inputs['display_fields']   # ✅ Configurable

        parents = data.get(parent_key, [])
        for parent in parents:
            for field in display_fields:
                value = parent.get(field, '')
```

### Example 2: Group-Based Retry

```python
# ❌ WORKFLOW-SPECIFIC
def build_retry_message(retry_groups):
    all_groups = ['sora', 'leonardo', 'midjourney']  # ❌ Hardcoded
    for group in all_groups:
        if group in retry_groups:
            message += f"Regenerate {group}"

# ✅ GENERIC
def build_retry_message(retry_groups, all_groups):
    all_groups = self.state.get('_all_groups', [])  # ✅ From state
    for group in all_groups:
        if group in retry_groups:
            message += f"Regenerate {group}"
```

---

## File-Specific Guidelines

### Engine Files (`D:\openai\modular\engine\`)
**CRITICAL**: These files are the CORE of the system and must be 100% generic.

- **NEVER** reference specific workflows, field names, or data structures
- **NEVER** hardcode groups, categories, or classifications
- **ALWAYS** retrieve workflow-specific data from state or configuration
- **ALWAYS** use generic variable names (parent/child, not concept/idea)

### Module Files (`D:\openai\modular\modules\`)
**CRITICAL**: Each module must work with ANY workflow.

- **NEVER** name modules after specific workflows (e.g., "AestheticConceptModule")
- **NEVER** hardcode field names in module logic
- **ALWAYS** make field names, keys, and structures configurable via inputs
- **ALWAYS** test mentally: "Could this module work for e-commerce? For blog posts?"

### Workflow Files (`D:\openai\modular\workflows\`)
**ACCEPTABLE**: This is WHERE workflow-specific configuration belongs.

- ✅ Hardcode field names HERE (in JSON config)
- ✅ Define groups HERE (in JSON config)
- ✅ Specify prompts HERE (in JSON config)
- ✅ Define data structures HERE (in JSON config)

---

## Violation Examples to Watch For

### 🚨 Common Violations:

1. **Field Name Hardcoding**
   ```python
   # ❌ BAD
   title = data['aesthetic_title']

   # ✅ GOOD
   title_field = inputs['title_field']
   title = data.get(title_field, '')
   ```

2. **Key Name Hardcoding**
   ```python
   # ❌ BAD
   concepts = data['aesthetic_concepts']

   # ✅ GOOD
   array_key = inputs['array_key']
   items = data.get(array_key, [])
   ```

3. **Group Hardcoding**
   ```python
   # ❌ BAD
   groups = ['sora', 'leonardo', 'midjourney']

   # ✅ GOOD
   groups = inputs.get('groups', {})
   # or
   groups = self.state.get('_all_groups', [])
   ```

4. **Conditional Logic on Workflow-Specific Values**
   ```python
   # ❌ BAD
   if group_name == 'sora':
       prompt_keys = ['SORA_1_A', 'SORA_2_A']

   # ✅ GOOD
   group_config = inputs['groups']
   prompt_keys = group_config.get(group_name, [])
   ```

5. **Error Messages with Workflow Terms**
   ```python
   # ❌ BAD
   raise Error("No aesthetic_concepts found")

   # ✅ GOOD
   array_key = inputs['array_key']
   raise Error(f"No '{array_key}' found in data")
   ```

---

## Testing for Generic Design

Every module should pass this test:

**Can this module work for these scenarios?**
1. ✅ Anime video generation workflow
2. ✅ E-commerce product catalog workflow
3. ✅ Blog post generation workflow
4. ✅ Recipe creation workflow
5. ✅ Real estate listing workflow

If the answer is NO to any of these, the module is TOO SPECIFIC and needs to be refactored.

---

## Enforcement

1. **Code Review**: Every PR must verify zero hardcoded workflow values
2. **Testing**: Test modules with multiple different data structures
3. **Documentation**: Module docs must not mention specific workflows
4. **Naming**: Generic names only (SelectFromList, not SelectAestheticConcept)

---

## Summary

**The Golden Rule**:
> If you're writing code in `engine/` or `modules/` and you type a field name, group name, or data structure that's specific to ONE workflow... STOP. Make it configurable instead.

**Remember**:
- Code = Generic
- Configuration = Specific
- Workflow JSON = Where all the specifics live
