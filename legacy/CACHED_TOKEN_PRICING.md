# Cached Token Pricing Configuration

## Overview
Cached tokens now have configurable pricing in `status_config.json`. By default, they're set to **10% of prompt token cost** (90% discount).

## Configuration Location
- `D:/openai/status_dev/status_config.json`

## Current Pricing (per 1M tokens)

| Model | Prompt | Completion | Cached | Cached % |
|-------|--------|------------|--------|----------|
| gpt-5.1 | $1.25 | $10.00 | $0.125 | 10% |
| gpt-5 | $1.25 | $10.00 | $0.125 | 10% |
| gpt-5-mini | $0.25 | $2.00 | $0.025 | 10% |
| gpt-5-nano | $0.05 | $0.40 | $0.005 | 10% |
| gpt-4.1 | $2.00 | $8.00 | $0.200 | 10% |
| gpt-4.1-mini | $0.40 | $1.60 | $0.040 | 10% |
| gpt-4.1-nano | $0.10 | $0.40 | $0.010 | 10% |
| gpt-4o | $2.50 | $10.00 | $0.250 | 10% |
| gpt-4o-mini | $0.15 | $0.60 | $0.015 | 10% |

## How to Customize

Edit `status_config.json` for each model:

```json
{
  "model": "gpt-5.1",
  "prompt": {
    "cost": 1.25,
    "token_count": 1000000
  },
  "completion": {
    "cost": 10,
    "token_count": 1000000
  },
  "cached": {
    "cost": 0.125,        // Change this value
    "token_count": 1000000
  }
}
```

## Example: Setting Different Cached Discount

If you want cached tokens to be **5% of prompt cost** instead:

For gpt-5.1:
- Prompt cost: $1.25 per 1M
- 5% of that: $0.0625 per 1M

```json
"cached": {
  "cost": 0.0625,
  "token_count": 1000000
}
```

## After Changing Config

**Restart the status server** for changes to take effect:

```bash
# Kill existing server
taskkill /F /PID <pid>

# Restart
python D:/openai/status_dev/run_status_server.py
```

## Notes

- Cached token pricing is based on OpenAI's model where cached tokens are typically 90% cheaper
- The default 10% is set automatically when configs are created
- You can adjust per-model if needed
- Changes take effect immediately after server restart
