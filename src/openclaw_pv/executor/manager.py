"""Execution Manager - Runs tasks, tracks state, handles retries."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import datetime
from typing import Any

from openclaw_pv.core.config import get_settings
from openclaw_pv.core.logging import get_logger
from openclaw_pv.core.models import ProgressSnapshot, Task, TaskGraph, TaskStatus

log = get_logger(__name__)


class TaskRunner:
    """Base class for task execution runners."""

    async def run(self, task: Task, context: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError

    async def validate(self, task: Task, output: dict[str, Any]) -> bool:
        """Validate task output meets completion criteria."""
        return True


class ExecutionManager:
    """Manages task execution with state tracking, retries, and progress reporting."""

    def __init__(
        self,
        runners: dict[str, TaskRunner] | None = None,
        progress_callback: Callable[[ProgressSnapshot], None] | None = None,
    ):
        self.settings = get_settings()
        self.runners = runners or {}
        self.progress_callback = progress_callback
        self._running = False
        self._cancelled = False

    async def execute_plan(
        self,
        graph: TaskGraph,
        context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Execute all tasks in the graph in dependency order."""
        self._running = True
        self._cancelled = False
        context = context or {}

        completed = set()
        results = {}

        # Get execution waves (parallelizable groups)
        waves = self._compute_waves(graph)

        for wave_idx, wave in enumerate(waves):
            if self._cancelled:
                break

            # Run tasks in this wave in parallel
            wave_results = await self._execute_wave(wave, graph, context, completed)
            results.update(wave_results)
            completed.update(wave_results.keys())

            # Report progress
            await self._report_progress(graph, completed, wave_idx, len(waves))

        self._running = False
        return results

    def _compute_waves(self, graph: TaskGraph) -> list[list[Task]]:
        """Compute parallelizable execution waves."""
        waves = []
        completed = set()
        remaining = set(graph.tasks.keys())

        while remaining:
            ready = [
                t for t in graph.tasks.values()
                if t.id in remaining and t.can_run(completed)
            ]
            if not ready:
                # Circular dependency or all blocked
                log.warning("executor.circular_dependency", remaining=list(remaining))
                ready = [t for t in graph.tasks.values() if t.id in remaining]
            waves.append(ready)
            for t in ready:
                completed.add(t.id)
                remaining.remove(t.id)
        return waves

    async def _execute_wave(
        self,
        wave: list[Task],
        graph: TaskGraph,
        context: dict[str, Any],
        completed: set[str],
    ) -> dict[str, Any]:
        """Execute a wave of tasks in parallel."""
        async def run_task(task: Task) -> tuple[str, dict[str, Any]]:
            return await self._run_task(task, graph, context, completed)

        # Run all tasks in wave concurrently
        tasks = [run_task(t) for t in wave]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        wave_results = {}
        for task, result in zip(wave, results, strict=False):
            if isinstance(result, Exception):
                log.error("executor.task_failed", task_id=task.id, error=str(result))
                task.status = TaskStatus.FAILED
                task.error = str(result)
                wave_results[task.id] = {"error": str(result)}
            else:
                task_id, output = result
                wave_results[task_id] = output
        return wave_results

    async def _run_task(
        self,
        task: Task,
        graph: TaskGraph,
        context: dict[str, Any],
        completed: set[str],
    ) -> tuple[str, dict[str, Any]]:
        """Run a single task with retries."""
        runner = self.runners.get(task.type.value) if hasattr(task.type, 'value') else self.runners.get(str(task.type))

        if not runner:
            # Generic runner
            runner = self.runners.get("default")

        if not runner:
            raise ValueError(f"No runner for task type: {task.type}")

        task.status = TaskStatus.RUNNING
        task.started_at = datetime.utcnow()

        # Build task context
        task_context = {
            **context,
            "task": task.model_dump(),
            "completed_tasks": {
                tid: graph.tasks[tid].output_data
                for tid in completed if tid in graph.tasks
            },
        }

        for attempt in range(task.max_retries + 1):
            try:
                log.info("executor.running", task_id=task.id, attempt=attempt + 1)
                output = await runner.run(task, task_context)

                # Validate output
                if await runner.validate(task, output):
                    task.status = TaskStatus.COMPLETED
                    task.output_data = output
                    task.completed_at = datetime.utcnow()
                    log.info("executor.completed", task_id=task.id)
                    return task.id, output
                raise ValueError("Output validation failed")

            except Exception as e:
                task.retry_count = attempt + 1
                task.error = str(e)

                if attempt < task.max_retries:
                    task.status = TaskStatus.RETRYING
                    wait_time = 2 ** attempt  # Exponential backoff
                    log.warning("executor.retry", task_id=task.id, wait=wait_time, error=str(e))
                    await asyncio.sleep(wait_time)
                else:
                    task.status = TaskStatus.FAILED
                    task.completed_at = datetime.utcnow()
                    log.error("executor.failed", task_id=task.id, error=str(e))
                    raise

        raise RuntimeError(f"Task {task.id} failed after {task.max_retries} retries")

    async def _report_progress(
        self,
        graph: TaskGraph,
        completed: set[str],
        current_wave: int,
        total_waves: int,
    ) -> None:
        """Report progress via callback."""
        if not self.progress_callback:
            return

        statuses = [t.status for t in graph.tasks.values()]
        snapshot = ProgressSnapshot(
            plan_id=graph.plan_id,
            total_tasks=len(graph.tasks),
            completed=sum(1 for s in statuses if s == TaskStatus.COMPLETED),
            failed=sum(1 for s in statuses if s == TaskStatus.FAILED),
            running=sum(1 for s in statuses if s == TaskStatus.RUNNING),
            pending=sum(1 for s in statuses if s == TaskStatus.PENDING),
            blocked=sum(1 for s in statuses if s == TaskStatus.BLOCKED),
            phase="execution",
        )
        self.progress_callback(snapshot)

    def cancel(self) -> None:
        """Cancel execution."""
        self._cancelled = True
        log.info("executor.cancelled")
