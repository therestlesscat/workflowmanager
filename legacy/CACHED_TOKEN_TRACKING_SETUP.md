# Cached Token Cost Tracking Implementation

## Overview
Added support for tracking and displaying cached token costs in `modular_dev` and `status_dev`. This allows you to see the cost savings from prompt caching when using the Responses API with `prompt_cache_retention='24h'`.

## Architecture

### Separation of Concerns
- **status** (port 29877) - Production status server for `modular`
- **status_dev** (port 29878) - Development status server for `modular_dev` with cached token support

### Cost Calculation
- **Normal prompt tokens**: Full cost (e.g., $0.000003 per token for gpt-5)
- **Cached prompt tokens**: 90% discount (10% of normal cost = $0.0000003 per token)
- **Completion tokens**: Full cost (unchanged)

## Changes Made

### 1. modular_dev/modules/api/openai_call.py

**Extraction of Cached Token Data:**
```python
# Extract cached token details if available (for prompt caching)
if hasattr(response.usage, 'prompt_tokens_details'):
    details = response.usage.prompt_tokens_details
    usage["cached_tokens"] = getattr(details, 'cached_tokens', 0)
else:
    usage["cached_tokens"] = 0
```

**Updated add_tokens Call:**
```python
cached = usage.get("cached_tokens", 0)
display.add_tokens(pt, ct, tt, model, cached)
```

**Enhanced Logging:**
```python
cached_tokens = usage.get("cached_tokens", 0)
context.logger.info(
    f"Token usage - Prompt: {usage['prompt_tokens']}, "
    f"Completion: {usage['completion_tokens']}, "
    f"Total: {usage['total_tokens']}"
    f"{f', Cached: {cached_tokens}' if cached_tokens > 0 else ''}"
)
```

### 2. modular_dev/engine/status_display.py

**Updated add_tokens Signature:**
```python
def add_tokens(self, prompt_tokens: int, completion_tokens: int, total_tokens: int,
               model: str = "unknown", cached_tokens: int = 0):
```

**Token Dictionary Structure:**
```python
{
    "model": "gpt-5.1",
    "prompt": 15000,
    "completion": 2000,
    "total": 17000,
    "cached": 13500  # NEW
}
```

### 3. status_dev/status_server_textual.py

**Updated Cost Calculation:**
```python
def _calculate_cost(model: str, prompt_tokens: int, completion_tokens: int,
                    cached_tokens: int = 0) -> dict:
    """Calculate cost for given model and tokens, including cached tokens"""
    # ... existing cost calculation ...

    # Cached tokens are 90% cheaper (10% of normal cost)
    cached_cost_per_token = prompt_cost_per_token * 0.1

    cached_cost = cached_tokens * cached_cost_per_token

    return {
        'prompt_cost': prompt_cost,
        'completion_cost': completion_cost,
        'cached_cost': cached_cost,  # NEW
        'total_cost': prompt_cost + completion_cost + cached_cost
    }
```

**Enhanced Display Format:**
```python
# Shows cached tokens and cost when present
cached_str = f", cached={cached:,} (${cost['cached_cost']:.10f})" if cached > 0 else ""
parts.append(f"{model}: prompt={prompt:,} (${cost['prompt_cost']:.10f}), "
             f"completion={completion:,} (${cost['completion_cost']:.10f})"
             f"{cached_str}, total={total:,} (${cost['total_cost']:.10f})")
```

### 4. modular_dev/run_workflow.py

**Port Configuration:**
```python
# Changed default port from 29877 to 29878
status_port = 29878  # Connect to status_dev instead of status
```

### 5. status_dev/run_status_server.py

**Default Port:**
```python
if '--port' not in sys.argv:
    sys.argv.extend(['--port', '29878'])
```

## Usage

### 1. Start Status Dev Server
```bash
cd D:/openai
python status_dev/run_status_server.py
```
The server will automatically start on port 29878.

### 2. Run Workflow with Caching
```bash
cd D:/openai/modular_dev
python run_workflow.py --workflow-template workflows/oms/workflow_v2.json \
                       --project-folder workflows/oms/projects/test \
                       --rich
```

The workflow will automatically connect to port 29878 (status_dev).

### 3. View Cached Token Costs
In the status display, you'll see output like:
```
Last Call: gpt-5.1: prompt=15,000 ($0.0000450000), completion=2,000 ($0.0000200000),
           cached=13,500 ($0.0000040500), total=17,000 ($0.0000690500)
```

## Cost Savings Example

### Without Caching:
- Prompt tokens: 15,000 × $0.000003 = $0.000045
- Completion tokens: 2,000 × $0.00001 = $0.00002
- **Total: $0.000065**

### With Caching (13,500 cached):
- Prompt tokens: 1,500 × $0.000003 = $0.0000045
- Cached tokens: 13,500 × $0.0000003 = $0.00000405
- Completion tokens: 2,000 × $0.00001 = $0.00002
- **Total: $0.00002855**

**Savings: $0.00003645 (56% reduction)**

## Files Modified

### modular_dev:
- `modules/api/openai_call.py` - Extract and pass cached tokens
- `engine/status_display.py` - Accept and track cached tokens
- `run_workflow.py` - Connect to port 29878

### status_dev:
- `status_server_textual.py` - Calculate and display cached token costs
- `run_status_server.py` - Default to port 29878

## Verification

To verify the setup is working:

1. **Check API Response**: Look for `prompt_tokens_details.cached_tokens` in OpenAI API responses
2. **Check Logs**: Cached token count should appear in workflow logs
3. **Check Status Display**: Cached tokens and costs should show in status_dev UI
4. **Check Port**: Ensure status_dev runs on 29878, modular_dev connects to 29878

## Troubleshooting

**Cached tokens not showing:**
- Verify `cache_system_message: true` in workflow JSON
- Check that `prompt_cache_retention='24h'` is in API request
- Ensure second+ calls to same prompt show cached tokens (first call won't have cache)

**Status server connection issues:**
- Verify status_dev is running on port 29878: `netstat -an | findstr 29878`
- Check modular_dev connects to 29878 (not 29877)
- Review connection logs for port mismatches

**Cost calculation seems wrong:**
- Verify status_config.json has correct pricing for your models
- Cached cost should be exactly 10% of normal prompt cost
- Total cost = prompt_cost + cached_cost + completion_cost

## Benefits

1. **Visibility**: See exactly how much you're saving with prompt caching
2. **Optimization**: Identify which calls benefit most from caching
3. **Debugging**: Verify caching is working as expected
4. **Cost Tracking**: Accurate total costs including cached tokens
5. **Isolation**: Dev environment separate from production (different ports)
