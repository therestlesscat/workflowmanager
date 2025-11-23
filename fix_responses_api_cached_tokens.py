"""
Fix cached token extraction for Responses API
"""

with open('D:/openai/modular_dev/modules/api/openai_call.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Find and replace the Responses API usage section
old_code = '''            # Get usage info
            if api_endpoint == 'responses':
                # Responses API may have different usage structure
                usage = {
                    "prompt_tokens": getattr(response.usage, 'input_tokens', 0) if hasattr(response, 'usage') else 0,
                    "completion_tokens": getattr(response.usage, 'output_tokens', 0) if hasattr(response, 'usage') else 0,
                    "total_tokens": getattr(response.usage, 'total_tokens', 0) if hasattr(response, 'usage') else 0
                }
            else:'''

new_code = '''            # Get usage info
            if api_endpoint == 'responses':
                # Responses API may have different usage structure
                usage = {
                    "prompt_tokens": getattr(response.usage, 'input_tokens', 0) if hasattr(response, 'usage') else 0,
                    "completion_tokens": getattr(response.usage, 'output_tokens', 0) if hasattr(response, 'usage') else 0,
                    "total_tokens": getattr(response.usage, 'total_tokens', 0) if hasattr(response, 'usage') else 0
                }

                # Extract cached token details if available (for prompt caching)
                if hasattr(response, 'usage') and hasattr(response.usage, 'input_tokens_details'):
                    details = response.usage.input_tokens_details
                    usage["cached_tokens"] = getattr(details, 'cached_tokens', 0)
                else:
                    usage["cached_tokens"] = 0
            else:'''

content = content.replace(old_code, new_code)

with open('D:/openai/modular_dev/modules/api/openai_call.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("OK - Added cached token extraction for Responses API")

# Also update modular (production)
with open('D:/openai/modular/modules/api/openai_call.py', 'r', encoding='utf-8') as f:
    content = f.read()

content = content.replace(old_code, new_code)

with open('D:/openai/modular/modules/api/openai_call.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("OK - Updated modular (production) as well")
