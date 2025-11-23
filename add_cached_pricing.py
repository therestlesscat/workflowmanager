"""
Add cached token pricing to status configs
"""
import json

def update_config(config_path):
    with open(config_path, 'r', encoding='utf-8') as f:
        config = json.load(f)

    # Add cached pricing to each model
    for model_config in config['token_cost']:
        model_name = model_config['model']

        # Cached tokens are typically 10% of prompt cost (90% discount)
        # But we'll make it explicit in config
        prompt_cost = model_config['prompt']['cost']
        token_count = model_config['prompt']['token_count']

        # Calculate 10% of prompt cost
        cached_cost = prompt_cost * 0.1

        model_config['cached'] = {
            'cost': cached_cost,
            'token_count': token_count
        }

        print(f"Added cached pricing for {model_name}: ${cached_cost} per {token_count:,} tokens")

    with open(config_path, 'w', encoding='utf-8') as f:
        json.dump(config, f, indent=2, ensure_ascii=False)

    print(f"Updated {config_path}")

# Update both configs
update_config('D:/openai/status_dev/status_config.json')
print()
update_config('D:/openai/status/status_config.json')

print("\nNOTE: Cached token cost is set to 10% of prompt cost (90% discount)")
print("You can manually adjust these values in the config files if needed.")
