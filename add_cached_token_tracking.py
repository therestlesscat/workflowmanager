#!/usr/bin/env python
"""
Add cached token tracking support to modular_dev and status_dev
"""

print("=" * 70)
print("Adding Cached Token Tracking Support")
print("=" * 70)

# Step 1: Update openai_call.py to extract cached token details
print("\n1. Updating modular_dev/modules/api/openai_call.py...")

with open('D:/openai/modular_dev/modules/api/openai_call.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Find the usage extraction section and add cached token extraction
old_usage_section = '''            else:
                # Chat completions format
                usage = {
                    "prompt_tokens": response.usage.prompt_tokens,
                    "completion_tokens": response.usage.completion_tokens,
                    "total_tokens": response.usage.total_tokens
                }'''

new_usage_section = '''            else:
                # Chat completions format
                usage = {
                    "prompt_tokens": response.usage.prompt_tokens,
                    "completion_tokens": response.usage.completion_tokens,
                    "total_tokens": response.usage.total_tokens
                }

                # Extract cached token details if available (for prompt caching)
                if hasattr(response.usage, 'prompt_tokens_details'):
                    details = response.usage.prompt_tokens_details
                    usage["cached_tokens"] = getattr(details, 'cached_tokens', 0)
                else:
                    usage["cached_tokens"] = 0'''

content = content.replace(old_usage_section, new_usage_section)

# Update the add_tokens call to include cached tokens
old_add_tokens = '''                pt = usage["prompt_tokens"]
                ct = usage["completion_tokens"]
                tt = usage["total_tokens"]
                context.logger.debug(f"Calling display.add_tokens(prompt={pt}, completion={ct}, total={tt}, model={model})")
                display.add_tokens(pt, ct, tt, model)'''

new_add_tokens = '''                pt = usage["prompt_tokens"]
                ct = usage["completion_tokens"]
                tt = usage["total_tokens"]
                cached = usage.get("cached_tokens", 0)
                context.logger.debug(f"Calling display.add_tokens(prompt={pt}, completion={ct}, total={tt}, cached={cached}, model={model})")
                display.add_tokens(pt, ct, tt, model, cached)'''

content = content.replace(old_add_tokens, new_add_tokens)

# Update the token_usage_detailed section
old_detailed = '''                "token_usage_detailed": {
                    "model_used": model,  # Use requested model name (normalized)
                    "prompt_tokens": usage["prompt_tokens"],
                    "completion_tokens": usage["completion_tokens"],
                    "total_tokens": usage["total_tokens"]
                }'''

new_detailed = '''                "token_usage_detailed": {
                    "model_used": model,  # Use requested model name (normalized)
                    "prompt_tokens": usage["prompt_tokens"],
                    "completion_tokens": usage["completion_tokens"],
                    "total_tokens": usage["total_tokens"],
                    "cached_tokens": usage.get("cached_tokens", 0)
                }'''

content = content.replace(old_detailed, new_detailed)

# Update the logging
old_log = '''            context.logger.info(
                f"Token usage - Prompt: {usage['prompt_tokens']}, "
                f"Completion: {usage['completion_tokens']}, "
                f"Total: {usage['total_tokens']}"
            )'''

new_log = '''            cached_tokens = usage.get("cached_tokens", 0)
            context.logger.info(
                f"Token usage - Prompt: {usage['prompt_tokens']}, "
                f"Completion: {usage['completion_tokens']}, "
                f"Total: {usage['total_tokens']}"
                f"{f', Cached: {cached_tokens}' if cached_tokens > 0 else ''}"
            )'''

content = content.replace(old_log, new_log)

with open('D:/openai/modular_dev/modules/api/openai_call.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("   - Updated usage extraction to include cached_tokens")
print("   - Updated add_tokens call to pass cached tokens")
print("   - Updated token_usage_detailed to include cached_tokens")
print("   - Updated logging to show cached tokens")

print("\n" + "=" * 70)
print("Next steps:")
print("1. Update status_display to accept cached tokens parameter")
print("2. Update status_server to track and display cached token costs")
print("=" * 70)
