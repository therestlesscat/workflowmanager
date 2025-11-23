#!/usr/bin/env python
"""
Update status_dev to support cached token cost tracking
"""

print("=" * 70)
print("Updating status_dev for Cached Token Support")
print("=" * 70)

# Update status_server_textual.py
print("\n1. Updating status_server_textual.py...")

with open('D:/openai/status_dev/status_server_textual.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Update _calculate_cost method signature
content = content.replace(
    '    def _calculate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> dict:',
    '    def _calculate_cost(model: str, prompt_tokens: int, completion_tokens: int, cached_tokens: int = 0) -> dict:'
)

# Update docstring
content = content.replace(
    '        """Calculate cost for given model and tokens"""',
    '        """Calculate cost for given model and tokens, including cached tokens"""'
)

# Update early return
content = content.replace(
    "return {'prompt_cost': 0, 'completion_cost': 0, 'total_cost': 0}",
    "return {'prompt_cost': 0, 'completion_cost': 0, 'cached_cost': 0, 'total_cost': 0}"
)

# Update model found section
old_calc = '''                prompt_cost = prompt_tokens * prompt_cost_per_token
                completion_cost = completion_tokens * completion_cost_per_token

                return {
                    'prompt_cost': prompt_cost,
                    'completion_cost': completion_cost,
                    'total_cost': prompt_cost + completion_cost
                }'''

new_calc = '''                # Cached tokens are 90% cheaper (10% of normal cost)
                cached_cost_per_token = prompt_cost_per_token * 0.1

                prompt_cost = prompt_tokens * prompt_cost_per_token
                completion_cost = completion_tokens * completion_cost_per_token
                cached_cost = cached_tokens * cached_cost_per_token

                return {
                    'prompt_cost': prompt_cost,
                    'completion_cost': completion_cost,
                    'cached_cost': cached_cost,
                    'total_cost': prompt_cost + completion_cost + cached_cost
                }'''

content = content.replace(old_calc, new_calc)

# Update all cost calculation calls to include cached tokens
# Pattern: cost = self._calculate_cost(model, prompt, completion)
import re

# Update calls in update_content method
content = re.sub(
    r'cost = self\._calculate_cost\(model, prompt, completion\)',
    r'cached = e.get("cached", 0)\n                    cost = self._calculate_cost(model, prompt, completion, cached)',
    content
)

# Update display format to show cached tokens
old_display = 'parts.append(f"{model}: prompt={prompt:,} (${cost[\'prompt_cost\']:.10f}), completion={completion:,} (${cost[\'completion_cost\']:.10f}), total={total:,} (${cost[\'total_cost\']:.10f})")'

new_display = '''cached = e.get("cached", 0)
                    cached_str = f", cached={cached:,} (${cost['cached_cost']:.10f})" if cached > 0 else ""
                    parts.append(f"{model}: prompt={prompt:,} (${cost['prompt_cost']:.10f}), completion={completion:,} (${cost['completion_cost']:.10f}){cached_str}, total={total:,} (${cost['total_cost']:.10f})")'''

content = content.replace(old_display, new_display)

with open('D:/openai/status_dev/status_server_textual.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("   - Updated _calculate_cost to support cached tokens (90% discount)")
print("   - Updated display format to show cached token costs")

# Update modular_dev to use status_dev port
print("\n2. Checking modular_dev status server port configuration...")

port_files = [
    'D:/openai/modular_dev/engine/workflow_manager.py',
    'D:/openai/modular_dev/run_workflow.py'
]

for file_path in port_files:
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()

        # Check if it's using default port 29877
        if 'status_port = 29877' in content or 'default=29877' in content:
            # Change to 29878 for status_dev
            content = content.replace('status_port = 29877', 'status_port = 29878')
            content = content.replace('default=29877', 'default=29878')

            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)

            print(f"   - Updated {file_path.split('/')[-1]} to use port 29878 (status_dev)")
    except:
        pass

print("\n" + "=" * 70)
print("Update Complete!")
print("=" * 70)
print("\nNext steps:")
print("1. Start status_dev server on port 29878:")
print("   python status_dev/run_status_server.py --port 29878")
print("2. Run modular_dev workflow - it will connect to status_dev")
print("3. Cached tokens will show in cost display")
print("=" * 70)
