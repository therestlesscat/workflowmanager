"""
Workflow Processor - Refactored Version

Main entry point for the refactored workflow processor.

Usage:
    python main.py --workflow_template workflow.json --project_folder ./project [options]

Options:
    --workflow_template: Path to workflow JSON file (required)
    --project_folder: Path to project output folder (required)
    --provider: AI provider to use (openai or claude, default: from ai_config.json)
    --model: Model to use (default depends on provider or from ai_config.json)
    --ai-config: Path to AI config file (default: ai_config.json)
    --verbose: Enable verbose logging
    --ask-for-refinement: Enable prompt refinement for steps 2, 3, 6

AI Configuration:
    Create an ai_config.json file with:
    {
        "provider": "openai",
        "model": "gpt-4o-2024-08-06",
        "api_key_file": "OPENAI_API_KEY.txt"
    }

    The api_key_file should contain your API key as plain text.
"""

import argparse
import sys
import os
import json

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from workflow_orchestrator import WorkflowOrchestrator
from api import OpenAIProvider, ClaudeProvider
from utils import setup_logging


def parse_arguments():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Process creative workflow template (Refactored Version)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py --workflow_template workflow.json --project_folder ./project
  python main.py --workflow_template workflow.json --project_folder ./project --verbose
  python main.py --workflow_template workflow.json --project_folder ./project --provider claude
  python main.py --workflow_template workflow.json --project_folder ./project --ask-for-refinement
  python main.py --workflow_template workflow.json --project_folder ./project --ai-config ./my_config.json

Notes:
  - API keys are loaded from the file specified in ai_config.json (api_key_file field)
  - Falls back to OPENAI_API_KEY or ANTHROPIC_API_KEY environment variables if no file is specified
        """
    )

    parser.add_argument(
        "--workflow_template",
        required=True,
        help="Path to workflow template JSON file"
    )

    parser.add_argument(
        "--project_folder",
        required=True,
        help="Path to project output folder"
    )

    parser.add_argument(
        "--provider",
        choices=['openai', 'claude'],
        default='openai',
        help="AI provider to use (default: openai)"
    )

    parser.add_argument(
        "--model",
        help="Model to use (overrides provider default)"
    )

    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose logging"
    )

    parser.add_argument(
        "-afr", "--ask-for-refinement",
        action="store_true",
        help="Enable prompt refinement option for steps 2, 3, and 6"
    )

    parser.add_argument(
        "--ai-config",
        default="ai_config.json",
        help="Path to AI configuration file (default: ai_config.json)"
    )

    return parser.parse_args()


def load_ai_config(config_path, logger):
    """Load AI configuration from JSON file."""
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        logger.info(f"Loaded AI config from: {config_path}")
        return config
    except FileNotFoundError:
        logger.warning(f"AI config file not found: {config_path}")
        logger.warning("Will attempt to use environment variables for API keys")
        return {}
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in AI config file: {config_path}")
        logger.error(f"Error: {e}")
        raise


def create_ai_provider(args, ai_config_path, logger):
    """Create AI provider based on arguments."""
    # Load AI config
    ai_config = load_ai_config(ai_config_path, logger)

    # Determine provider and model
    # Priority: command-line args > ai_config.json > defaults
    provider = args.provider or ai_config.get('provider', 'openai')

    if provider == 'openai':
        model = args.model or ai_config.get('model', 'gpt-4o-2024-08-06')
        logger.info(f"Using OpenAI provider with model: {model}")
        return OpenAIProvider(model=model, logger=logger, config=ai_config)
    elif provider == 'claude':
        model = args.model or ai_config.get('model', 'claude-3-5-sonnet-20241022')
        logger.info(f"Using Claude provider with model: {model}")
        return ClaudeProvider(model=model, logger=logger, config=ai_config)
    else:
        raise ValueError(f"Unknown provider: {provider}")


def main():
    """Main entry point."""
    # Parse arguments
    args = parse_arguments()

    # Resolve AI config path (absolute or relative to project_folder)
    ai_config_path = args.ai_config
    if not os.path.isabs(ai_config_path):
        # If relative path, make it relative to project_folder
        ai_config_path = os.path.join(args.project_folder, ai_config_path)

    # Setup logging
    logger = setup_logging(verbose=args.verbose)

    # Display banner
    logger.info("="*80)
    logger.info("WORKFLOW PROCESSOR (Refactored Version)")
    logger.info("="*80)
    logger.info(f"Workflow: {args.workflow_template}")
    logger.info(f"Project: {args.project_folder}")
    logger.info(f"Provider: {args.provider}")
    logger.info(f"Refinement: {'Enabled' if args.ask_for_refinement else 'Disabled'}")
    logger.info("="*80)

    try:
        # Create AI provider
        ai_provider = create_ai_provider(args, ai_config_path, logger)

        # Create orchestrator
        orchestrator = WorkflowOrchestrator(
            workflow_file=args.workflow_template,
            project_folder=args.project_folder,
            ai_provider=ai_provider,
            logger=logger,
            ask_for_refinement=args.ask_for_refinement
        )

        # Run workflow
        success = orchestrator.run()

        # Cleanup
        orchestrator.cleanup()

        # Exit with appropriate code
        sys.exit(0 if success else 1)

    except KeyboardInterrupt:
        logger.warning("\n⚠️  Interrupted by user")
        sys.exit(130)  # Standard exit code for Ctrl+C
    except Exception as e:
        logger.error(f"\n❌ Fatal error: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
