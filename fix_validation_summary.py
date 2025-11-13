"""Fix validation summary to handle case when no prompts were shortened"""

with open('workflow_processor.py', 'r', encoding='utf-8') as f:
    content = f.read()

print("Fixing validation summary...")

# The issue is that the comparison summary assumes original_motion_2_0 exists
# But it only exists when we actually shortened prompts
# We need to only show the comparison when we have originals

old_code = '''        # Display comparison summary with full shortened prompts
        self.logger.info(f"{'='*80}")
        self.logger.info("📊 VALIDATION SUMMARY")
        self.logger.info(f"{'='*80}\\n")

        for prompt_key in shortened_prompts.keys():
            original = self.user_inputs['original_motion_2_0'][prompt_key]
        shortened = shortened_prompts[prompt_key]
        self.logger.info(f"{prompt_key}:")
        self.logger.info(f"  Original: {len(original)} characters")
        self.logger.info(f"  Shortened: {len(shortened)} characters")
        self.logger.info(f"  Saved: {len(original) - len(shortened)} characters")
        self.logger.info(f"\\n  📝 Shortened Prompt:\\n")
        self.logger.info(f"  {shortened}\\n")

        # Store validation in history (both original and shortened)
        validation_history_entry = {
        'timestamp': datetime.now().isoformat(),
        'original_prompts': self.user_inputs['original_motion_2_0'].copy(),'''

new_code = '''        # Display comparison summary with full shortened prompts (only if we actually shortened)
        if 'original_motion_2_0' in self.user_inputs:
            self.logger.info(f"{'='*80}")
            self.logger.info("📊 VALIDATION SUMMARY")
            self.logger.info(f"{'='*80}\\n")

            for prompt_key in shortened_prompts.keys():
                original = self.user_inputs['original_motion_2_0'][prompt_key]
                shortened = shortened_prompts[prompt_key]
                self.logger.info(f"{prompt_key}:")
                self.logger.info(f"  Original: {len(original)} characters")
                self.logger.info(f"  Shortened: {len(shortened)} characters")
                self.logger.info(f"  Saved: {len(original) - len(shortened)} characters")
                self.logger.info(f"\\n  📝 Shortened Prompt:\\n")
                self.logger.info(f"  {shortened}\\n")

        # Store validation in history (both original and shortened)
        validation_history_entry = {
            'timestamp': datetime.now().isoformat(),
            'original_prompts': self.user_inputs.get('original_motion_2_0', motion_2_0_prompts).copy(),'''

if old_code in content:
    content = content.replace(old_code, new_code)
    print("[OK] Fixed validation summary to check for original_motion_2_0")
else:
    print("[FAILED] Could not find validation summary pattern")

with open('workflow_processor.py', 'w', encoding='utf-8') as f:
    f.write(content)

print()
print("Validation summary fix complete!")
