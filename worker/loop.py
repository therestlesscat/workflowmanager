"""
Worker Loop - Main processing loop for the task queue worker.

This module provides the WorkerLoop class that:
- Polls the database for queued tasks
- Checks concurrency limits via actors
- Claims and processes tasks
- Updates heartbeat during processing
- Handles stale task recovery on startup
"""

import os
import asyncio
import logging
import socket
import traceback
from datetime import datetime, timedelta
from typing import Optional

from .queue import TaskQueue, Task
from .actors import ActorRegistry, ensure_actors_registered

logger = logging.getLogger("worker.loop")

# Configuration from environment with defaults
HEARTBEAT_INTERVAL = int(os.environ.get("WORKER_HEARTBEAT_INTERVAL", "5"))
STALE_THRESHOLD = int(os.environ.get("WORKER_STALE_THRESHOLD", "30"))
POLL_INTERVAL = float(os.environ.get("WORKER_POLL_INTERVAL", "1"))


class WorkerLoop:
    """
    Main worker processing loop.

    The worker continuously:
    1. Checks for stale tasks on startup
    2. Polls for queued tasks
    3. Asks actor for concurrency info
    4. Claims task if under concurrency limit
    5. Executes task via actor
    6. Updates heartbeat during execution
    7. Marks task complete or failed

    Usage:
        worker = WorkerLoop()
        await worker.run()  # Runs until stopped
        worker.stop()       # Signal to stop
    """

    def __init__(self):
        self.queue = TaskQueue()
        self.worker_id = self._generate_worker_id()
        self._running = True
        self._current_task: Optional[Task] = None
        self._heartbeat_task: Optional[asyncio.Task] = None

    def _generate_worker_id(self) -> str:
        """Generate unique worker identifier."""
        hostname = socket.gethostname()
        pid = os.getpid()
        return f"{hostname}-{pid}"

    def stop(self):
        """Signal worker to stop gracefully."""
        logger.info("Stop requested")
        self._running = False
        if self._heartbeat_task:
            self._heartbeat_task.cancel()

    async def run(self):
        """
        Main worker loop.

        Runs until stop() is called or an unrecoverable error occurs.
        """
        logger.info(f"Worker {self.worker_id} starting")
        logger.info(
            f"Configuration: heartbeat={HEARTBEAT_INTERVAL}s, "
            f"stale_threshold={STALE_THRESHOLD}s, poll_interval={POLL_INTERVAL}s"
        )

        # Ensure actors are registered
        ensure_actors_registered()
        logger.info(f"Registered actors: {ActorRegistry.names()}")

        # Recover stale tasks on startup
        await self._recover_stale_tasks()

        while self._running:
            try:
                # Try to get and process a task
                task = await self._try_claim_task()

                if task:
                    await self._process_task(task)
                else:
                    # No task available, wait before polling again
                    await asyncio.sleep(POLL_INTERVAL)

            except asyncio.CancelledError:
                logger.info("Worker loop cancelled")
                break
            except Exception as e:
                logger.exception(f"Error in worker loop: {e}")
                # Wait before retrying to avoid tight error loop
                await asyncio.sleep(POLL_INTERVAL)

        logger.info(f"Worker {self.worker_id} stopped")

    async def _recover_stale_tasks(self):
        """Reset stale tasks for retry on startup."""
        stale_cutoff = datetime.utcnow() - timedelta(seconds=STALE_THRESHOLD)
        recovered = self.queue.recover_stale_tasks(stale_cutoff)
        if recovered:
            logger.info(f"Recovered {recovered} stale task(s)")

    async def _try_claim_task(self) -> Optional[Task]:
        """
        Try to claim the next available task.

        Checks concurrency limits via the actor before claiming.

        Returns:
            Claimed Task or None if no task available/claimable
        """
        # Get next queued task (peek, don't claim yet)
        task = self.queue.peek_next_task()
        if not task:
            return None

        # Get actor for this task
        actor = ActorRegistry.get(task.actor)
        if not actor:
            logger.error(f"No actor registered for: {task.actor}")
            self.queue.fail_task(
                task.task_id,
                error_type="ConfigurationError",
                message=f"No actor registered for: {task.actor}",
                details={"actor": task.actor},
                stack_trace=""
            )
            return None

        # Get concurrency info from actor
        concurrency_id, max_concurrent = actor.get_concurrency_info(task.payload)

        # Check current concurrency
        current_count = self.queue.count_processing(concurrency_id)
        if current_count >= max_concurrent:
            # At concurrency limit, can't process this task yet
            logger.debug(
                f"Concurrency limit reached for {concurrency_id}: "
                f"{current_count}/{max_concurrent}"
            )
            return None

        # Claim the task
        claimed = self.queue.claim_task(
            task.task_id,
            self.worker_id,
            concurrency_id,
            max_concurrent
        )

        if claimed:
            logger.info(
                f"Claimed task {task.task_id} "
                f"(actor={task.actor}, concurrency={concurrency_id})"
            )

        return claimed

    async def _process_task(self, task: Task):
        """
        Process a claimed task.

        Runs the actor's execute method and handles completion/failure.
        """
        logger.info(f"Processing task {task.task_id} (actor={task.actor})")

        self._current_task = task

        # Start heartbeat background task
        self._heartbeat_task = asyncio.create_task(
            self._heartbeat_loop(task.task_id)
        )

        try:
            # Get actor
            actor = ActorRegistry.get(task.actor)
            if not actor:
                raise RuntimeError(f"Actor not found: {task.actor}")

            # Progress callback updates the queue
            def progress_callback(elapsed_ms: int, message: str):
                self.queue.update_progress(task.task_id, elapsed_ms, message)

            # Execute in thread pool (providers are synchronous)
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None,
                lambda: actor.execute(task.payload, progress_callback)
            )

            # Mark completed
            self.queue.complete_task(task.task_id, result)
            logger.info(f"Task {task.task_id} completed successfully")

        except Exception as e:
            # Mark failed with full error info
            error_type = type(e).__name__
            error_message = str(e)
            error_details = getattr(e, '__dict__', {})
            stack_trace = traceback.format_exc()

            self.queue.fail_task(
                task.task_id,
                error_type=error_type,
                message=error_message,
                details=error_details,
                stack_trace=stack_trace
            )
            logger.error(f"Task {task.task_id} failed: {error_message}")

        finally:
            self._current_task = None

            # Cancel heartbeat task
            if self._heartbeat_task:
                self._heartbeat_task.cancel()
                try:
                    await self._heartbeat_task
                except asyncio.CancelledError:
                    pass
                self._heartbeat_task = None

    async def _heartbeat_loop(self, task_id: str):
        """
        Update heartbeat periodically while processing a task.

        Runs as a background task and is cancelled when task completes.
        """
        try:
            while True:
                await asyncio.sleep(HEARTBEAT_INTERVAL)
                self.queue.update_heartbeat(task_id)
                logger.debug(f"Heartbeat updated for task {task_id}")
        except asyncio.CancelledError:
            # Expected when task completes
            pass
