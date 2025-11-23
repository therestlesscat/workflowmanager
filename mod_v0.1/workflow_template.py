import argparse
import json
import logging
import os
import requests
from colorlog import ColoredFormatter

def load_api_key(api_key_path="OPENAI_API_KEY.txt"):
    """Load OpenAI API key from a file."""
    with open(api_key_path, 'r') as file:
        return file.read().strip()

def setup_logging(verbose=False):
    """Configure colored logging."""
    log_level = logging.DEBUG if verbose else logging.INFO
    formatter = ColoredFormatter(
        "%(log_color)s%(asctime)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        log_colors={
            'DEBUG': 'cyan',
            'INFO': 'white',
            'WARNING': 'yellow',
            'ERROR': 'red',
            'CRITICAL': 'magenta'
        }
    )

    logger = logging.getLogger()
    logger.setLevel(log_level)
    
    # Remove existing handlers
    logger.handlers = []
    
    # Add new handler with our formatter
    handler = logging.StreamHandler()
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    
    return logger

def get_user_selection(options, prompt, multiple=False):
    """Helper function to get user selection from a list of options."""
    for idx, option in enumerate(options, 1):
        label = option.get('label', option)
        description = option.get('description', '')
        print(f"{idx}. {label}: {description}")
    
    if multiple:
        selection = input(f"\nSelect numbers for {prompt} (comma-separated): ")
        indices = [int(x.strip()) - 1 for x in selection.split(",")]
        return [options[i] for i in indices]
    else:
        selection = int(input(f"\nSelect a number for {prompt}: ")) - 1
        return options[selection]

def process_user_input_step(step, user_inputs, logger):
    """Process a user input step from the workflow template."""
    logger.info(f"Step: {step['goal']}")
    
    for param_name, param_details in step['user_input_parameters'].items():
        logger.info(f"\nProcessing: {param_name}")
        
        if isinstance(param_details, list):
            # Handle array-based parameters (like clarifiers)
            selections = []
            for field in param_details:
                selected = get_user_selection(
                    field['options'],
                    field['parameter']
                )
                selections.append(selected['label'])
            user_inputs[param_name] = selections
        else:
            # Handle single/multiple selection parameters
            is_multiple = param_details.get('is_multiple', False)
            selected = get_user_selection(
                param_details['options'],
                param_name,
                multiple=is_multiple
            )
            user_inputs[param_name] = [s['label'] for s in selected] if is_multiple else selected['label']
        
        logger.info(f"Selected for {param_name}: {user_inputs[param_name]}")

def call_openai_api(messages, logger):
    """Make a call to OpenAI API."""
    url = "https://api.openai.com/v1/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {load_api_key()}"
    }
    
    payload = {
        "model": "gpt-5",
        "messages": messages,
        "max_completion_tokens": 1000
    }
    
    try:
        logger.debug(f"API Request Payload:\n{json.dumps(payload, indent=2)}")
        response = requests.post(url, headers=headers, json=payload, timeout=30)
        response.raise_for_status()
        
        result = response.json()
        logger.debug(f"API Response:\n{json.dumps(result, indent=2)}")
        return result['choices'][0]['message']['content']
        
    except requests.exceptions.RequestException as e:
        logger.error(f"API Request Error: {str(e)}")
        if hasattr(e, 'response') and e.response is not None:
            logger.error(f"API Response: {e.response.text}")
        raise
    except (KeyError, json.JSONDecodeError) as e:
        logger.error(f"Error processing API response: {str(e)}")
        raise

def process_prompt_execution_step(step, user_inputs, duration, logger):
    """Process a prompt execution step from the workflow template."""
    logger.info(f"\nExecuting: {step['goal']}")
    
    # Ensure we have required inputs
    if "selected_idea" not in user_inputs:
        raise ValueError("No selected idea found. Please complete idea selection first.")

    # Format the dynamic prompt with user inputs
    dynamic_prompt = step['prompt_structure']['dynamic_prompt'].format(
        selected_idea=user_inputs["selected_idea"],
        tone_selection=', '.join(user_inputs.get('tone_selection', [])),
        theme_selection=user_inputs.get('theme_selection', ''),
        clarifiers=', '.join(user_inputs.get('clarifiers', []))
    )
    
    # Prepare messages for the API call
    messages = [
        {"role": "system", "content": "You are an AI that helps generate creative content based on user selections."},
        {"role": "user", "content": dynamic_prompt}
    ]
    
    # Make the API call and get response
    response_content = call_openai_api(messages, logger)
    logger.info(f"\nGenerated Response:\n{response_content}")
    return response_content

def main():
    parser = argparse.ArgumentParser(description="Process workflow template and generate content using OpenAI API.")
    parser.add_argument("--workflow_template", required=True, help="Path to the workflow template JSON file")
    parser.add_argument("--project_folder", required=True, help="Path to the project output folder")
    parser.add_argument("--verbose", action="store_true", help="Enable verbose logging")
    args = parser.parse_args()

    # Setup logging
    logger = setup_logging(args.verbose)
    
    try:
        # Load workflow template
        with open(args.workflow_template, 'r') as f:
            workflow = json.load(f)

        # Create project folder if it doesn't exist
        os.makedirs(args.project_folder, exist_ok=True)

        # Get duration selection
        logger.info(f"Available durations: {workflow['durations']}")
        duration = int(input("Select duration (in seconds): "))
        if duration not in workflow['durations']:
            logger.warning(f"Invalid duration. Using default: {workflow['durations'][0]}")
            duration = workflow['durations'][0]

        # Process workflow steps
        user_inputs = {}
        for step in workflow['steps']:
            for execution in step['execution']:
                if execution['type'] == 'user_input':
                    process_user_input_step(execution, user_inputs, logger)
                elif execution['type'] == 'prompt_execution':
                    process_prompt_execution_step(execution, user_inputs, duration, logger)

    except FileNotFoundError as e:
        logger.error(f"File not found: {e.filename}")
        return 1
    except json.JSONDecodeError:
        logger.error("Invalid JSON in workflow template file")
        return 1
    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}")
        return 1

    return 0

if __name__ == "__main__":
    exit(main())