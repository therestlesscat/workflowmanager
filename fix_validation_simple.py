"""Simple fix: always store original_motion_2_0, even when not shortening"""

with open('workflow_processor.py', 'r', encoding='utf-8') as f:
    content = f.read()

print("Fixing validation to always store originals...")

# Find the section where we handle "no prompts need shortening"
# and add the storage of original_motion_2_0 there

old_code = '''        # If no prompts need shortening, we still want to show prompts and ask for rerun
        if not prompts_to_shorten:
            self.logger.info("✅ All prompts are within their length limits!\\n")
            # Don't return - continue to show prompts and ask for rerun
            shortened_prompts = motion_2_0_prompts.copy()  # Use originals as "shortened"
        else:'''

new_code = '''        # If no prompts need shortening, we still want to show prompts and ask for rerun
        if not prompts_to_shorten:
            self.logger.info("✅ All prompts are within their length limits!\\n")
            # Don't return - continue to show prompts and ask for rerun
            shortened_prompts = motion_2_0_prompts.copy()  # Use originals as "shortened"
            # Store originals even though we didn't shorten (needed for validation history)
            if 'original_motion_2_0' not in self.user_inputs:
                self.user_inputs['original_motion_2_0'] = motion_2_0_prompts.copy()
        else:'''

if old_code in content:
    content = content.replace(old_code, new_code)
    print("[OK] Added storage of original_motion_2_0 when no shortening needed")
else:
    print("[FAILED] Could not find the pattern")

# Also fix indentation issues in the for loop at line 2991-2999
# Line 2993 should be indented inside the for loop

old_for_loop = '''        for prompt_key in shortened_prompts.keys():
            original = self.user_inputs['original_motion_2_0'][prompt_key]
        shortened = shortened_prompts[prompt_key]
        self.logger.info(f"{prompt_key}:")
        self.logger.info(f"  Original: {len(original)} characters")
        self.logger.info(f"  Shortened: {len(shortened)} characters")
        self.logger.info(f"  Saved: {len(original) - len(shortened)} characters")
        self.logger.info(f"\\n  📝 Shortened Prompt:\\n")
        self.logger.info(f"  {shortened}\\n")'''

new_for_loop = '''        for prompt_key in shortened_prompts.keys():
            original = self.user_inputs['original_motion_2_0'][prompt_key]
            shortened = shortened_prompts[prompt_key]
            self.logger.info(f"{prompt_key}:")
            self.logger.info(f"  Original: {len(original)} characters")
            self.logger.info(f"  Shortened: {len(shortened)} characters")
            self.logger.info(f"  Saved: {len(original) - len(shortened)} characters")
            self.logger.info(f"\\n  📝 Shortened Prompt:\\n")
            self.logger.info(f"  {shortened}\\n")'''

if old_for_loop in content:
    content = content.replace(old_for_loop, new_for_loop)
    print("[OK] Fixed for loop indentation")
else:
    print("[FAILED] Could not find for loop pattern")

# Fix validation_history_entry indentation
old_dict = '''        # Store validation in history (both original and shortened)
        validation_history_entry = {
        'timestamp': datetime.now().isoformat(),'''

new_dict = '''        # Store validation in history (both original and shortened)
        validation_history_entry = {
            'timestamp': datetime.now().isoformat(),'''

if old_dict in content:
    content = content.replace(old_dict, new_dict)
    print("[OK] Fixed validation_history_entry indentation")
else:
    print("[FAILED] Could not find validation_history_entry pattern")

with open('workflow_processor.py', 'w', encoding='utf-8') as f:
    f.write(content)

print()
print("Validation fix complete!")
