"""Fix _calculate_cost signature in status_server_textual.py"""

with open('D:/openai/status_dev/status_server_textual.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Fix the signature
content = content.replace(
    '    def _calculate_cost(self, model: str, prompt_tokens: int, completion_tokens: int) -> dict:',
    '    def _calculate_cost(self, model: str, prompt_tokens: int, completion_tokens: int, cached_tokens: int = 0) -> dict:'
)

with open('D:/openai/status_dev/status_server_textual.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("OK - Fixed _calculate_cost signature")
