"""
Worker entry point - Run with: python -m worker
"""

# Load .env file before other imports that might use env vars
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

import asyncio
import logging
import signal
import sys

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("worker")


def main():
    """Main entry point for the worker process."""
    from .loop import WorkerLoop

    logger.info("Starting worker process...")

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    worker = WorkerLoop()

    # Handle shutdown signals
    def shutdown(signum, frame):
        signame = signal.Signals(signum).name
        logger.info(f"Received {signame}, shutting down...")
        worker.stop()

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    try:
        loop.run_until_complete(worker.run())
    except KeyboardInterrupt:
        logger.info("Interrupted, shutting down...")
    finally:
        loop.close()
        logger.info("Worker stopped")


if __name__ == "__main__":
    main()
