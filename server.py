#!/usr/bin/env python
"""
Workflow API Server - HTTP REST API for workflow execution.

Starts a FastAPI server that provides REST endpoints for workflow management.
All workflow state is stored in MongoDB as events (event sourcing pattern).

Usage:
    python server.py [options]

Arguments:
    --host          Server host (default: 0.0.0.0)
    --port          Server port (default: 8000)
    --mongo         MongoDB connection URI (default: mongodb://localhost:27017)
    --db            MongoDB database name (default: workflow_db)
    -v, --verbose   Enable verbose logging

Endpoints:
    POST /workflow/start     - Start a new workflow
    POST /workflow/respond   - Respond to an interaction
    POST /workflow/retry     - Retry with feedback
    GET  /workflow/{id}/status - Get workflow status
    GET  /workflow/{id}/events - Get all workflow events
    GET  /health             - Health check
"""

import argparse
import logging
import os
import sys

# Add paths
sys.path.insert(0, os.path.dirname(__file__))

script_dir = os.path.dirname(os.path.abspath(__file__))
modular_path = os.path.join(script_dir, 'modular')
if modular_path not in sys.path:
    sys.path.insert(0, modular_path)


def main():
    parser = argparse.ArgumentParser(description="Start Workflow API Server")

    parser.add_argument(
        "--host",
        default="0.0.0.0",
        help="Server host (default: 0.0.0.0)"
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Server port (default: 8000)"
    )
    parser.add_argument(
        "--mongo",
        default="mongodb://localhost:27017",
        help="MongoDB connection URI (default: mongodb://localhost:27017)"
    )
    parser.add_argument(
        "--db",
        default="workflow_db",
        help="MongoDB database name (default: workflow_db)"
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose logging"
    )

    args = parser.parse_args()

    # Configure logging - always write to rotating file
    from logging.handlers import RotatingFileHandler

    log_dir = os.path.join(script_dir, 'server-logs')
    os.makedirs(log_dir, exist_ok=True)
    log_file = os.path.join(log_dir, 'server.log')

    # Console log level depends on -v flag
    console_level = logging.DEBUG if args.verbose else logging.WARNING

    # File always gets INFO level (includes timing logs)
    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=5*1024*1024,  # 5MB
        backupCount=3,
        encoding='utf-8'
    )
    file_handler.setLevel(logging.INFO)  # Always log INFO to file
    file_handler.setFormatter(logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    ))

    # Configure root logger
    logging.basicConfig(level=console_level)

    # Add file handler to workflow logger - always INFO level
    workflow_logger = logging.getLogger('workflow')
    workflow_logger.setLevel(logging.INFO)
    workflow_logger.addHandler(file_handler)

    # Also add to processor logger
    processor_logger = logging.getLogger('workflow.processor')
    processor_logger.setLevel(logging.INFO)
    processor_logger.addHandler(file_handler)

    print(f"Logs written to: {log_file}")

    # Set environment variables for the API
    os.environ["MONGODB_URI"] = args.mongo
    os.environ["MONGODB_DATABASE"] = args.db

    # Import uvicorn
    import uvicorn

    print("=" * 60)
    print("Workflow API Server")
    print("=" * 60)
    print(f"  Host: {args.host}")
    print(f"  Port: {args.port}")
    print(f"  MongoDB: {args.mongo}")
    print(f"  Database: {args.db}")
    print()
    print("Endpoints:")
    print(f"  POST http://{args.host}:{args.port}/workflow/start")
    print(f"  POST http://{args.host}:{args.port}/workflow/respond")
    print(f"  POST http://{args.host}:{args.port}/workflow/retry")
    print(f"  GET  http://{args.host}:{args.port}/workflow/{{id}}/status")
    print(f"  GET  http://{args.host}:{args.port}/workflow/{{id}}/events")
    print(f"  GET  http://{args.host}:{args.port}/health")
    print()
    print("Press Ctrl+C to stop")
    print("=" * 60)
    print()

    # Import and run the FastAPI app
    from api.workflow_api import app

    log_level = "debug" if args.verbose else "info"
    uvicorn.run(app, host=args.host, port=args.port, log_level=log_level)


if __name__ == "__main__":
    main()
