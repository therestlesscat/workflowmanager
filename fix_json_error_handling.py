"""Improve JSON parsing error messages to show the malformed content"""

with open('workflow_processor.py', 'r', encoding='utf-8') as f:
    content = f.read()

print("Improving JSON error handling...")

# Improve the error handling to show more useful information
old_code = '''    def _parse_json_response(self, content_str: str) -> dict:
        """Parse JSON from API response, handling various formats."""
        try:
            return json.loads(content_str)
        except json.JSONDecodeError:
            self.logger.debug("Direct JSON parsing failed, trying to extract JSON content")
            # Look for content between the outermost { and }
            json_start = content_str.find('{')
            if json_start >= 0:
                brace_count = 0
                json_end = -1
                for i in range(json_start, len(content_str)):
                    if content_str[i] == '{':
                        brace_count += 1
                    elif content_str[i] == '}':
                        brace_count -= 1
                        if brace_count == 0:
                            json_end = i + 1
                            break

                if json_end > json_start:
                    json_str = content_str[json_start:json_end]
                    try:
                        return json.loads(json_str)
                    except json.JSONDecodeError as e:
                        self.logger.error(f"Found JSON-like content but failed to parse: {e}")
                        raise ValueError("Found malformed JSON in response")

            self.logger.error("Response content:")
            self.logger.error(content_str)
            raise ValueError("No JSON content found in response")'''

new_code = '''    def _parse_json_response(self, content_str: str) -> dict:
        """Parse JSON from API response, handling various formats."""
        try:
            return json.loads(content_str)
        except json.JSONDecodeError as e:
            self.logger.debug(f"Direct JSON parsing failed: {e}")
            self.logger.debug("Trying to extract JSON content from response")

            # Look for content between the outermost { and }
            json_start = content_str.find('{')
            if json_start >= 0:
                brace_count = 0
                json_end = -1
                for i in range(json_start, len(content_str)):
                    if content_str[i] == '{':
                        brace_count += 1
                    elif content_str[i] == '}':
                        brace_count -= 1
                        if brace_count == 0:
                            json_end = i + 1
                            break

                if json_end > json_start:
                    json_str = content_str[json_start:json_end]
                    try:
                        return json.loads(json_str)
                    except json.JSONDecodeError as parse_error:
                        self.logger.error(f"Found JSON content but it's malformed: {parse_error}")
                        # Show a preview of the malformed JSON
                        preview_length = min(500, len(json_str))
                        self.logger.error(f"Malformed JSON preview (first {preview_length} chars):")
                        self.logger.error(json_str[:preview_length])
                        if len(json_str) > preview_length:
                            self.logger.error(f"... ({len(json_str) - preview_length} more characters)")
                        raise ValueError(f"Malformed JSON in response: {parse_error}")

            self.logger.error("No JSON content found in response")
            self.logger.error(f"Response content (first 500 chars):")
            self.logger.error(content_str[:500])
            raise ValueError("No JSON content found in response")'''

if old_code in content:
    content = content.replace(old_code, new_code)
    print("[OK] Improved JSON error handling")
else:
    print("[FAILED] Could not find the pattern")

with open('workflow_processor.py', 'w', encoding='utf-8') as f:
    f.write(content)

print()
print("JSON error handling improved!")
print()
print("Now when JSON parsing fails, you'll see:")
print("  1. The specific JSON parsing error")
print("  2. A preview of the malformed JSON content")
print("  3. Better context for debugging")
