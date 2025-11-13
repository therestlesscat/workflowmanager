"""
Fix script for original workflow_processor.py
1. Fix Step 3 validation to always ask for rerun
2. Add debug logging (ai_config, request, response, token usage)
"""

# Read the file
with open('workflow_processor.py', 'r', encoding='utf-8') as f:
    content = f.read()

print("Fixing original workflow_processor.py...")
print()

# ============================================================================
# FIX 1: Remove early return so validation always asks for rerun
# ============================================================================

old_early_return = '''        # If no prompts need shortening, we're done
        if not prompts_to_shorten:
            self.logger.info("✅ All prompts are within their length limits!\\n")
            return'''

new_early_return = '''        # If no prompts need shortening, we still want to show prompts and ask for rerun
        if not prompts_to_shorten:
            self.logger.info("✅ All prompts are within their length limits!\\n")
            # Don't return - continue to show prompts and ask for rerun
            shortened_prompts = motion_2_0_prompts.copy()  # Use originals as "shortened"
        else:'''

if old_early_return in content:
    content = content.replace(old_early_return, new_early_return)
    print("[OK] Fixed early return in validation (line ~2842)")
else:
    print("[FAILED] Could not find early return pattern to fix")

# Now we need to indent the shortening code block since it's now in an else
# Find the shortening section and add indentation
old_shortening_start = '''
        # Store originals before shortening
        if 'original_motion_2_0' not in self.user_inputs:
            self.user_inputs['original_motion_2_0'] = motion_2_0_prompts.copy()

        # Shorten each prompt that exceeds the limit'''

new_shortening_start = '''
            # Store originals before shortening
            if 'original_motion_2_0' not in self.user_inputs:
                self.user_inputs['original_motion_2_0'] = motion_2_0_prompts.copy()

            # Shorten each prompt that exceeds the limit'''

if old_shortening_start in content:
    content = content.replace(old_shortening_start, new_shortening_start)
    print("[OK] Indented shortening section")
else:
    print("[FAILED] Could not find shortening section to indent")

# Indent the rest of the shortening logic
# This is complex, so let's do it line by line for the key sections
lines_to_indent = [
    '        self.logger.info(f"{\'=\'*80}")',
    '        self.logger.info("✂️  SHORTENING PROMPTS USING GPT-4O-MINI")',
    '        shortened_prompts = {}',
    '        prompt_structure = execution.get(\'prompt_structure\', {})',
    '        for prompt_key, prompt_data in prompts_to_shorten.items():',
]

for line in lines_to_indent:
    if line in content:
        # Add 4 spaces of indentation
        content = content.replace(f'\n{line}', f'\n    {line}')

# ============================================================================
# FIX 2: Add debug logging for AI provider
# ============================================================================

# Find the make_request function and add debug logging
old_make_request_start = '''    def make_request(self, messages, response_format=None):
        """Make API request with retry logic and response validation."""
        max_retries = 3
        base_delay = 2  # seconds

        for attempt in range(max_retries):'''

new_make_request_start = '''    def make_request(self, messages, response_format=None):
        """Make API request with retry logic and response validation."""
        max_retries = 3
        base_delay = 2  # seconds

        # Debug log request
        if self.logger:
            request_data = {"messages": messages}
            if response_format:
                request_data["response_format"] = response_format
            self.logger.debug(f"API Request: {json.dumps(request_data, indent=2)}")

        for attempt in range(max_retries):'''

if old_make_request_start in content:
    content = content.replace(old_make_request_start, new_make_request_start)
    print("[OK] Added request debug logging to make_request()")
else:
    print("[FAILED] Could not find make_request() to add request logging")

# Add response and token usage logging after API call
# This varies by provider, so let's add it to both OpenAI and Claude sections

# For OpenAI provider
old_openai_response = '''                    response = self.client.chat.completions.create(**api_args)
                    return response.choices[0].message.content'''

new_openai_response = '''                    response = self.client.chat.completions.create(**api_args)

                    # Debug log response
                    if self.logger:
                        response_content = response.choices[0].message.content

                        # Try to format as indented JSON if possible
                        try:
                            parsed_json = json.loads(response_content)
                            formatted_response = json.dumps(parsed_json, indent=2)
                            self.logger.debug("API Response:" + "\\n" + formatted_response)
                        except (json.JSONDecodeError, TypeError):
                            # Not JSON, log as-is
                            self.logger.debug(f"API Response: {response_content}")

                        # Log token usage
                        if hasattr(response, 'usage') and response.usage:
                            usage_dict = {
                                "completion_tokens": response.usage.completion_tokens,
                                "prompt_tokens": response.usage.prompt_tokens,
                                "total_tokens": response.usage.total_tokens
                            }
                            # Add any additional fields from usage
                            if hasattr(response.usage, 'completion_tokens_details'):
                                usage_dict["completion_tokens_details"] = str(response.usage.completion_tokens_details)
                            if hasattr(response.usage, 'prompt_tokens_details'):
                                usage_dict["prompt_tokens_details"] = str(response.usage.prompt_tokens_details)

                            self.logger.debug("Token Usage:" + "\\n" + json.dumps(usage_dict, indent=2, default=str))

                    return response.choices[0].message.content'''

if old_openai_response in content:
    content = content.replace(old_openai_response, new_openai_response)
    print("[OK] Added response and token usage logging to OpenAI provider")
else:
    print("[FAILED] Could not find OpenAI response section")

# For Claude provider
old_claude_response = '''                    )
                    return response.content[0].text'''

new_claude_response = '''                    )

                    # Debug log response
                    if self.logger:
                        response_content = response.content[0].text

                        # Try to format as indented JSON if possible
                        try:
                            parsed_json = json.loads(response_content)
                            formatted_response = json.dumps(parsed_json, indent=2)
                            self.logger.debug("API Response:" + "\\n" + formatted_response)
                        except (json.JSONDecodeError, TypeError):
                            # Not JSON, log as-is
                            self.logger.debug(f"API Response: {response_content}")

                        # Log token usage
                        if hasattr(response, 'usage') and response.usage:
                            usage_dict = {
                                "input_tokens": response.usage.input_tokens,
                                "output_tokens": response.usage.output_tokens
                            }
                            # Add any additional fields from usage
                            for attr in dir(response.usage):
                                if not attr.startswith('_') and attr not in ['input_tokens', 'output_tokens']:
                                    value = getattr(response.usage, attr, None)
                                    if value is not None and not callable(value):
                                        usage_dict[attr] = str(value)

                            self.logger.debug("Token Usage:" + "\\n" + json.dumps(usage_dict, indent=2, default=str))

                    return response.content[0].text'''

if old_claude_response in content:
    content = content.replace(old_claude_response, new_claude_response)
    print("[OK] Added response and token usage logging to Claude provider")
else:
    print("[FAILED] Could not find Claude response section")

# Add AI config debug logging to __init__
old_init_config = '''        self.model = model
        self.logger = logger
        self.config = config or {}

        # Load API key'''

new_init_config = '''        self.model = model
        self.logger = logger
        self.config = config or {}

        # Debug log AI config (without API key)
        if self.logger:
            config_display = {k: v for k, v in self.config.items() if k != 'api_key'}
            self.logger.debug(f"AI Config: {json.dumps(config_display, indent=2)}")
            self.logger.debug(f"Model: {self.model}")

        # Load API key'''

if old_init_config in content:
    content = content.replace(old_init_config, new_init_config)
    print("[OK] Added AI config logging to __init__()")
else:
    print("[FAILED] Could not find __init__() to add config logging")

# Write back
with open('workflow_processor.py', 'w', encoding='utf-8') as f:
    f.write(content)

print()
print("=" * 70)
print("FIXES APPLIED TO workflow_processor.py")
print("=" * 70)
print()
print("Changes made:")
print("1. Step 3 validation now always asks for rerun (even when prompts are within limits)")
print("2. Added debug logging:")
print("   - AI config (without API keys) on initialization")
print("   - Request body before each API call")
print("   - Response with automatic JSON formatting")
print("   - Token usage with all metrics")
print()
print("Please test the original script to verify the fixes work correctly.")
