"""Add debug logging enhancements to original workflow_processor.py"""
import json

# Read the file
with open('workflow_processor.py', 'r', encoding='utf-8') as f:
    content = f.read()

print("Adding debug logging enhancements...")
print()

# ============================================================================
# Enhancement 1: Add AI config logging to OpenAI Provider __init__
# ============================================================================

old_openai_init = '''class OpenAIProvider(AIProvider):
    """OpenAI API provider implementation."""

    def __init__(self, config: Dict, logger: logging.Logger):
        super().__init__(config, logger)
        # Parse timeout configuration'''

new_openai_init = '''class OpenAIProvider(AIProvider):
    """OpenAI API provider implementation."""

    def __init__(self, config: Dict, logger: logging.Logger):
        super().__init__(config, logger)

        # Debug log AI config (without API key)
        if self.logger:
            config_display = {k: v for k, v in self.config.items() if 'key' not in k.lower()}
            self.logger.debug(f"AI Config: {json.dumps(config_display, indent=2)}")
            self.logger.debug(f"Model: {self.config.get('model', 'not specified')}")

        # Parse timeout configuration'''

if old_openai_init in content:
    content = content.replace(old_openai_init, new_openai_init)
    print("[OK] Added AI config logging to OpenAI Provider")
else:
    print("[FAILED] Could not find OpenAI Provider __init__ pattern")

# ============================================================================
# Enhancement 2: Add AI config logging to Claude Provider __init__
# ============================================================================

old_claude_init = '''class ClaudeProvider(AIProvider):
    """Anthropic Claude API provider implementation."""

    def __init__(self, config: Dict, logger: logging.Logger):
        super().__init__(config, logger)
        # Parse timeout configuration'''

new_claude_init = '''class ClaudeProvider(AIProvider):
    """Anthropic Claude API provider implementation."""

    def __init__(self, config: Dict, logger: logging.Logger):
        super().__init__(config, logger)

        # Debug log AI config (without API key)
        if self.logger:
            config_display = {k: v for k, v in self.config.items() if 'key' not in k.lower()}
            self.logger.debug(f"AI Config: {json.dumps(config_display, indent=2)}")
            self.logger.debug(f"Model: {self.config.get('model', 'not specified')}")

        # Parse timeout configuration'''

if old_claude_init in content:
    content = content.replace(old_claude_init, new_claude_init)
    print("[OK] Added AI config logging to Claude Provider")
else:
    print("[FAILED] Could not find Claude Provider __init__ pattern")

# ============================================================================
# Enhancement 3: Enhance OpenAI _log_response to extract token usage
# ============================================================================

old_openai_log_response = '''    def _log_response(self, result: Dict, api_type: str = "Chat Completions"):
        """Log response details."""
        self.logger.debug("="*80)
        self.logger.debug(f"OPENAI {api_type.upper()} API RESPONSE:")
        self.logger.debug("="*80)
        self.logger.debug(json.dumps(result, indent=2))
        self.logger.debug("="*80)'''

new_openai_log_response = '''    def _log_response(self, result: Dict, api_type: str = "Chat Completions"):
        """Log response details."""
        self.logger.debug("="*80)
        self.logger.debug(f"OPENAI {api_type.upper()} API RESPONSE:")
        self.logger.debug("="*80)

        # Extract and format the actual response content
        choices = result.get('choices', [])
        if choices:
            content = choices[0].get('message', {}).get('content', '')
            # Try to format as indented JSON if possible
            try:
                parsed_json = json.loads(content)
                formatted_response = json.dumps(parsed_json, indent=2)
                self.logger.debug("API Response:\\n" + formatted_response)
            except (json.JSONDecodeError, TypeError):
                # Not JSON, log as-is
                self.logger.debug(f"API Response: {content}")

        # Log token usage separately for clarity
        if 'usage' in result:
            usage = result['usage']
            self.logger.debug("\\nToken Usage:")
            self.logger.debug(json.dumps(usage, indent=2))

        self.logger.debug("="*80)'''

if old_openai_log_response in content:
    content = content.replace(old_openai_log_response, new_openai_log_response)
    print("[OK] Enhanced OpenAI response logging with token usage")
else:
    print("[FAILED] Could not find OpenAI _log_response pattern")

# ============================================================================
# Enhancement 4: Enhance Claude _log_response to extract token usage
# ============================================================================

old_claude_log_response = '''    def _log_response(self, result: Dict):
        """Log response details."""
        self.logger.debug("="*80)
        self.logger.debug("CLAUDE API RESPONSE:")
        self.logger.debug("="*80)
        self.logger.debug(json.dumps(result, indent=2))
        self.logger.debug("="*80)'''

new_claude_log_response = '''    def _log_response(self, result: Dict):
        """Log response details."""
        self.logger.debug("="*80)
        self.logger.debug("CLAUDE API RESPONSE:")
        self.logger.debug("="*80)

        # Extract and format the actual response content
        if 'content' in result and result['content']:
            content_text = result['content'][0].get('text', '')
            # Try to format as indented JSON if possible
            try:
                parsed_json = json.loads(content_text)
                formatted_response = json.dumps(parsed_json, indent=2)
                self.logger.debug("API Response:\\n" + formatted_response)
            except (json.JSONDecodeError, TypeError):
                # Not JSON, log as-is
                self.logger.debug(f"API Response: {content_text}")

        # Log token usage separately for clarity
        if 'usage' in result:
            usage = result['usage']
            self.logger.debug("\\nToken Usage:")
            self.logger.debug(json.dumps(usage, indent=2))

        self.logger.debug("="*80)'''

if old_claude_log_response in content:
    content = content.replace(old_claude_log_response, new_claude_log_response)
    print("[OK] Enhanced Claude response logging with token usage")
else:
    print("[FAILED] Could not find Claude _log_response pattern")

# Write back
with open('workflow_processor.py', 'w', encoding='utf-8') as f:
    f.write(content)

print()
print("=" * 70)
print("DEBUG LOGGING ENHANCEMENTS APPLIED")
print("=" * 70)
print()
print("Added:")
print("  - AI config logging (without API keys) to both providers")
print("  - Enhanced response logging with JSON formatting")
print("  - Separate token usage display for better readability")
print()
