# API Key Configuration

The refactored workflow processor supports two methods for providing API keys:

## Method 1: API Key File (Recommended)

This is the same method used by the original workflow processor.

1. **Create an API key file** containing your API key:
   ```
   OPENAI_API_KEY.txt  (for OpenAI)
   CLAUDE_API_KEY.txt  (for Claude)
   ```
   The file should contain only your API key as plain text (no quotes, no extra whitespace).

2. **Configure ai_config.json** to reference the key file:
   ```json
   {
     "provider": "openai",
     "model": "gpt-4o-2024-08-06",
     "api_key_file": "OPENAI_API_KEY.txt"
   }
   ```

3. **Run the workflow**:
   ```bash
   python main.py --workflow_template workflow.json --project_folder ./project
   ```

## Method 2: Environment Variables

Set environment variables:

**Windows (PowerShell):**
```powershell
$env:OPENAI_API_KEY = "your-api-key-here"
$env:ANTHROPIC_API_KEY = "your-api-key-here"
```

**Windows (Command Prompt):**
```cmd
set OPENAI_API_KEY=your-api-key-here
set ANTHROPIC_API_KEY=your-api-key-here
```

**Linux/Mac:**
```bash
export OPENAI_API_KEY="your-api-key-here"
export ANTHROPIC_API_KEY="your-api-key-here"
```

## Configuration File

The `ai_config.json` file supports these fields:

```json
{
  "provider": "openai",           // "openai" or "claude"
  "model": "gpt-4o-2024-08-06",  // Model name
  "api_key_file": "OPENAI_API_KEY.txt",  // Path to API key file (optional)
  "max_completion_tokens": 32768,  // Not used in refactored version
  "use_responses_api": false       // Not used in refactored version
}
```

## Priority Order

The workflow processor looks for API keys in this order:

1. **API key file** (if specified in ai_config.json via `api_key_file` field)
2. **Environment variable** (OPENAI_API_KEY or ANTHROPIC_API_KEY)
3. **Error** if neither is found

## Command-Line Options

You can override ai_config.json settings from the command line:

```bash
# Use a different AI config file
python main.py --workflow_template workflow.json --project_folder ./project --ai-config ./my_config.json

# Override provider from command line
python main.py --workflow_template workflow.json --project_folder ./project --provider claude

# Override model from command line
python main.py --workflow_template workflow.json --project_folder ./project --model gpt-4o-mini
```

## Example Setup

1. Create `OPENAI_API_KEY.txt` in the refactor directory:
   ```
   sk-proj-abcd1234...
   ```

2. Verify `ai_config.json` exists with correct settings:
   ```json
   {
     "provider": "openai",
     "model": "gpt-4o-2024-08-06",
     "api_key_file": "OPENAI_API_KEY.txt"
   }
   ```

3. Run the workflow:
   ```bash
   python main.py --workflow_template "D:\openai\workflow.json" --project_folder "D:\OMS\2025-11-13\oms1"
   ```

## Troubleshooting

**Error: "API key file not found"**
- Check that the file path in `api_key_file` is correct
- Use absolute path if the file is not in the same directory

**Error: "OpenAI API key not found"**
- Either create an API key file and specify it in ai_config.json, OR
- Set the OPENAI_API_KEY environment variable

**Error: "Invalid JSON in AI config file"**
- Check that ai_config.json is valid JSON (proper commas, quotes, brackets)
