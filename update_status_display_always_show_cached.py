"""
Update status display to always show cached tokens (even when 0)
"""

with open('D:/openai/status_dev/status_server_textual.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace the conditional cached display with always-show version
# For Last Call
content = content.replace(
    'cached_str = f", cached={cached:,} (${cost[\'cached_cost\']:.10f})" if cached > 0 else ""',
    'cached_str = f", cached={cached:,} (${cost[\'cached_cost\']:.10f})"'
)

with open('D:/openai/status_dev/status_server_textual.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("OK - Updated status_dev to always show cached tokens")

# Also update status (production)
with open('D:/openai/status/status_server_textual.py', 'r', encoding='utf-8') as f:
    content = f.read()

content = content.replace(
    'cached_str = f", cached={cached:,} (${cost[\'cached_cost\']:.10f})" if cached > 0 else ""',
    'cached_str = f", cached={cached:,} (${cost[\'cached_cost\']:.10f})"'
)

with open('D:/openai/status/status_server_textual.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("OK - Updated status (production) to always show cached tokens")
