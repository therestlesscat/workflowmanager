import requests
import json
import os
import argparse
import logging
from colorlog import ColoredFormatter

# Load the API key from a file
def load_api_key(api_key_path="OPENAI_API_KEY.txt"):
    with open(api_key_path, 'r') as file:
        return file.read().strip()

# Set up verbose logging (if --verbose is provided)
def setup_logging(verbose):
    log_format = "%(asctime)s - %(levelname)s - %(message)s"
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

    logging.basicConfig(level=log_level, format=log_format)
    logger = logging.getLogger()
    handler = logging.StreamHandler()
    handler.setFormatter(formatter)
    logger.addHandler(handler)

    return logger

# Execute the user input steps
def execute_user_input_step(step, user_inputs, logger):
    logger.info(f"Executing User Input Step: {step['goal']}")
    user_input_parameters = step['user_input_parameters']
    
    # Ask the user for input based on available options
    for parameter, details in user_input_parameters.items():
        if isinstance(details, list):  # This is for array-based parameters like clarifiers
            logger.info(f"\nSelect values for {parameter}:")
            # For each array (like clarifiers), prompt the user for their selection
            user_inputs[parameter] = []
            for field in details:
                logger.info(f"\nSelect {field['parameter']}:")
                for idx, option in enumerate(field['options']):
                    logger.info(f"{idx+1}. {option['label']}: {option['description']}")
                
                selected_option = int(input(f"Select a number for {field['parameter']}: ")) - 1
                user_inputs[parameter].append(field['options'][selected_option]['label'])
            
            logger.info(f"You selected: {user_inputs[parameter]}")
        
        else:  # Regular single selection parameters
            is_multiple = details.get('is_multiple', False)
            if is_multiple:  # For multiple selection parameters (like tone_selection)
                logger.info(f"\nSelect multiple values for {parameter} (comma-separated):")
                for idx, option in enumerate(details['options']):
                    logger.info(f"{idx+1}. {option['label']}: {option['description']}")
                
                selected_values = input(f"Select numbers for {parameter} (comma-separated): ")
                selected_indices = [int(x.strip()) - 1 for x in selected_values.split(",")]
                user_inputs[parameter] = [details['options'][idx]['label'] for idx in selected_indices]
                logger.info(f"You selected: {user_inputs[parameter]}")
            else:  # For single selection
                logger.info(f"\nSelect {parameter}:")
                options = details['options']
                for idx, option in enumerate(options):
                    logger.info(f"{idx+1}. {option['label']}: {option['description']}")

                selected_option = int(input(f"Select a number for {parameter}: ")) - 1
                user_inputs[parameter] = options[selected_option]['label']
                logger.info(f"You selected: {user_inputs[parameter]}")

# Execute the prompt execution steps
def execute_prompt_execution_step(step, user_inputs, duration, logger):
    logger.info(f"\nExecuting Prompt Execution Step: {step['goal']}")
    
    if "selected_idea" not in user_inputs:
        logger.error("No selected idea found. Please ensure an idea is selected in the previous step.")
        return

    selected_idea = user_inputs["selected_idea"]

    # Build the dynamic prompt using the user inputs
    dynamic_prompt = step['prompt_structure']['dynamic_prompt'].format(
        selected_idea=selected_idea,  # Use the selected idea here
        tone_selection=', '.join([str(t) for t in user_inputs.get('tone_selection', [])]),
        theme_selection=user_inputs.get('theme_selection', ''),
        clarifiers=', '.join(user_inputs.get('clarifiers', []))  # Join selected clarifiers
    )
    
    logger.info(f"Generated Prompt:\n{dynamic_prompt}")

    # Convert dynamic prompt into the format required by OpenAI API v1.0+
    messages = [
        {"role": "system", "content": "You are an AI that helps generate creative content based on user selections."},
        {"role": "user", "content": dynamic_prompt}
    ]

    # Define API endpoint and headers
    url = "https://api.openai.com/v1/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {load_api_key()}"
    }

    # Create the request payload
    payload = {
        "model": "gpt-5",  # Use GPT-5 as per the correct model name
        "messages": messages,
        "max_completion_tokens": 1000  # Use max_completion_tokens instead of max_tokens
    }

    try:
        # Make the HTTP request to OpenAI's API
        logger.debug(f"API Request Payload:\n{json.dumps(payload, indent=2)}")
        response = requests.post(url, headers=headers, json=payload, timeout=30)
        
        response.raise_for_status()  # Raise an exception for bad status codes
        
        result = response.json()
        logger.info(f"Generated Response:\n{json.dumps(result, indent=2)}")
        logger.info(f"Response Content:\n{result['choices'][0]['message']['content']}")
        
    except requests.exceptions.RequestException as e:
        logger.error(f"API Request Error: {str(e)}")
        if hasattr(e.response, 'text'):
            logger.error(f"API Response: {e.response.text}")
        raise
    except (KeyError, json.JSONDecodeError) as e:
        logger.error(f"Error processing API response: {str(e)}")
        raise

# Main execution flow
def main(workflow_template_path, project_folder, verbose):
    # Set up logging
    logger = setup_logging(verbose)
    
    # Load the workflow template
    with open(workflow_template_path, 'r') as f:
        workflow_template = json.load(f)

    # Ask for duration selection
    logger.info(f"Available durations: {workflow_template['durations']}")
    selected_duration = int(input(f"Please select a duration (in seconds): "))
    if selected_duration not in workflow_template['durations']:
        logger.warning(f"Invalid duration selected. Defaulting to {workflow_template['durations'][0]}")
        selected_duration = workflow_template['durations'][0]

    # Initialize user input data
    user_inputs = {}

    # Execute the steps one by one
    for step in workflow_template['steps']:
        for execution in step['execution']:
            if execution['type'] == 'user_input':
                execute_user_input_step(execution, user_inputs, logger)
            elif execution['type'] == 'prompt_execution':
                execute_prompt_execution_step(execution, user_inputs, selected_duration, logger)

if __name__ == "__main__":
    # Set up command line argument parsing
    parser = argparse.ArgumentParser(description="Execute workflow for generating motivational videos.")
    parser.add_argument("--workflow_template", required=True, help="Path to the workflow template JSON file.")
    parser.add_argument("--project_folder", required=True, help="Path to the project folder.")
    parser.add_argument("--verbose", action="store_true", help="Enable verbose logging for API requests and responses.")
    
    # Parse the command line arguments
    args = parser.parse_args()

    # Execute the main function with the parsed arguments
    main(args.workflow_template, args.project_folder, args.verbose)
