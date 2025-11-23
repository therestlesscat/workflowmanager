"""
Update cost calculation to use cached pricing from config instead of hardcoding 10%
"""

def update_file(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()

    # Replace hardcoded 10% calculation with config-based
    old_code = """                prompt_cost_per_token = entry['prompt']['cost'] / entry['prompt']['token_count']
                completion_cost_per_token = entry['completion']['cost'] / entry['completion']['token_count']
                # Cached tokens are 90% cheaper (10% of normal cost)
                cached_cost_per_token = prompt_cost_per_token * 0.1"""

    new_code = """                prompt_cost_per_token = entry['prompt']['cost'] / entry['prompt']['token_count']
                completion_cost_per_token = entry['completion']['cost'] / entry['completion']['token_count']
                # Get cached cost from config, fallback to 10% of prompt cost if not defined
                if 'cached' in entry:
                    cached_cost_per_token = entry['cached']['cost'] / entry['cached']['token_count']
                else:
                    cached_cost_per_token = prompt_cost_per_token * 0.1"""

    if old_code in content:
        content = content.replace(old_code, new_code)

        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)

        print(f"OK - Updated {filepath}")
        return True
    else:
        print(f"SKIP - Pattern not found in {filepath}")
        return False

# Update both status servers
updated_dev = update_file('D:/openai/status_dev/status_server_textual.py')
updated_prod = update_file('D:/openai/status/status_server_textual.py')

if updated_dev or updated_prod:
    print("\nCached token cost calculation now uses config values!")
    print("Edit status_config.json to adjust cached pricing per model.")
