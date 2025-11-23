"""
Update status_server.py (Rich-based) with cached token support
"""

with open('D:/openai/status_dev/status_server.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Update _calculate_cost signature
content = content.replace(
    '    def _calculate_cost(self, model: str, prompt_tokens: int, completion_tokens: int) -> dict:',
    '    def _calculate_cost(self, model: str, prompt_tokens: int, completion_tokens: int, cached_tokens: int = 0) -> dict:'
)

# Update docstring
content = content.replace(
    '        """Calculate cost for given model and tokens"""',
    '        """Calculate cost for given model and tokens, including cached tokens"""'
)

# Update the cost calculation section - find the prompt cost calculation
old_calc = '''                prompt_cost_per_token = entry['prompt']['cost'] / entry['prompt']['token_count']
                completion_cost_per_token = entry['completion']['cost'] / entry['completion']['token_count']

                prompt_cost = prompt_tokens * prompt_cost_per_token
                completion_cost = completion_tokens * completion_cost_per_token'''

new_calc = '''                prompt_cost_per_token = entry['prompt']['cost'] / entry['prompt']['token_count']
                completion_cost_per_token = entry['completion']['cost'] / entry['completion']['token_count']
                # Cached tokens are 90% cheaper (10% of normal cost)
                cached_cost_per_token = prompt_cost_per_token * 0.1

                prompt_cost = prompt_tokens * prompt_cost_per_token
                completion_cost = completion_tokens * completion_cost_per_token
                cached_cost = cached_tokens * cached_cost_per_token'''

content = content.replace(old_calc, new_calc)

# Update the return statements to include cached_cost
content = content.replace(
    "return {'prompt_cost': prompt_cost, 'completion_cost': completion_cost, 'total_cost': prompt_cost + completion_cost}",
    "return {'prompt_cost': prompt_cost, 'completion_cost': completion_cost, 'cached_cost': cached_cost, 'total_cost': prompt_cost + completion_cost + cached_cost}"
)

# Update any return statements with zeros
content = content.replace(
    "return {'prompt_cost': 0, 'completion_cost': 0, 'total_cost': 0}",
    "return {'prompt_cost': 0, 'completion_cost': 0, 'cached_cost': 0, 'total_cost': 0}"
)

# Write updated content
with open('D:/openai/status_dev/status_server.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Updated status_server.py with cached token cost calculation")
