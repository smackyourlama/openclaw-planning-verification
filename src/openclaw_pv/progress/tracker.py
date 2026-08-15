"""Progress Tracker - Real-time progress tracking and display."""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Callable
from datetime import datetime

from openclaw_pv.core.config import get_settings
from openclaw_pv.core.logging import get_logger
from openclaw_pv.core.models import Plan, ProgressSnapshot, Task, TaskStatus

log = get_logger(__name__)


class ProgressTracker:
    """Tracks and reports execution progress."""

    def __init__(
        self,
        display_callback: Callable[[ProgressSnapshot], None] | None = None,
    ):
        self.settings = get_settings()
        self.display_callback = display_callback
        self._current_plan: Plan | None = None
        self._tasks: dict[str, Task] = {}
        self._phase = "planning"
        self._start_time = datetime.utcnow()
        self._last_update = 0.0
        self._update_task: asyncio.Task | None = None

    def start(self, plan: Plan, tasks: dict[str, Task]) -> None:
        """Start tracking a new plan."""
        self._current_plan = plan
        self._tasks = tasks
        self._phase = "planning"
        self._start_time = datetime.utcnow()
        self._last_update = 0.0
        log.info("progress.start", plan_id=plan.id)

    def set_phase(self, phase: str) -> None:
        """Update current phase."""
        self._phase = phase
        self._maybe_update()

    def update_task(self, task: Task) -> None:
        """Update a task's status."""
        self._tasks[task.id] = task
        self._maybe_update()

    def _maybe_update(self) -> None:
        """Throttled update."""
        try:
            loop = asyncio.get_running_loop()
            now = loop.time()
        except RuntimeError:
            now = 0
        if now - self._last_update >= self.settings.progress_update_interval:
            self._last_update = now
            self._emit()

    def _emit(self) -> None:
        """Emit progress snapshot."""
        snapshot = self.get_snapshot()
        if self.display_callback:
            self.display_callback(snapshot)

    def get_snapshot(self) -> ProgressSnapshot:
        """Get current progress snapshot."""
        if not self._current_plan:
            return ProgressSnapshot(
                plan_id="",
                total_tasks=0,
                completed=0,
                failed=0,
                running=0,
                pending=0,
                blocked=0,
                phase="planning",
            )

        tasks = list(self._tasks.values())
        total = len(tasks)
        completed = sum(1 for t in tasks if t.status == TaskStatus.COMPLETED)
        failed = sum(1 for t in tasks if t.status == TaskStatus.FAILED)
        running = sum(1 for t in tasks if t.status == TaskStatus.RUNNING)
        pending = sum(1 for t in tasks if t.status == TaskStatus.PENDING)
        blocked = sum(1 for t in tasks if t.status == TaskStatus.BLOCKED)

        # Current running task
        current = next(
            (t.name for t in tasks if t.status == TaskStatus.RUNNING),
            None
        )

        # Estimate completion
        elapsed = (datetime.utcnow() - self._start_time).total_seconds()
        estimated = None
        if completed > 0 and total > 0:
            rate = completed / elapsed if elapsed > 0 else 0
            remaining = total - completed
            if rate > 0:
                from datetime import timedelta
                estimated = datetime.utcnow() + timedelta(seconds=remaining / rate)

        return ProgressSnapshot(
            plan_id=self._current_plan.id,
            total_tasks=total,
            completed=completed,
            failed=failed,
            running=running,
            pending=pending,
            blocked=blocked,
            current_task=current,
            phase=self._phase,
            estimated_completion=estimated,
        )

    def get_display_string(self) -> str:
        """Get human-readable progress string."""
        snap = self.get_snapshot()
        if snap.total_tasks == 0:
            return "No tasks"

        bar_width = 30
        filled = int(bar_width * snap.completed / snap.total_tasks) if snap.total_tasks > 0 else 0
        bar = "█" * filled + "░" * (bar_width - filled)

        lines = [
            f"Plan: {snap.plan_id[:8]}...",
            f"Phase: {snap.phase}",
            f"Progress: [{bar}] {snap.completed}/{snap.total_tasks}",
            f"  ✅ Completed: {snap.completed}  ❌ Failed: {snap.failed}  ⏳ Running: {snap.running}  ⏸ Pending: {snap.pending}",
        ]
        if snap.current_task:
            lines.append(f"  Current: {snap.current_task}")
        if snap.estimated_completion:
            eta = snap.estimated_completion.strftime("%H:%M:%S")
            lines.append(f"  ETA: {eta}")

        return "\n".join(lines)


class ConsoleProgressDisplay:
    """Console-based progress display."""

    def __init__(self, tracker: ProgressTracker):
        self.tracker = tracker
        self._running = False
        self._task: asyncio.Task | None = None

    async def start(self) -> None:
        """Start display loop."""
        self._running = True
        self._task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        """Stop display loop."""
        self._running = False
        if self._task:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task

    async def _loop(self) -> None:
        """Display update loop."""
        while self._running:
            # Clear previous lines (approximate)
            print("\033[2J\033[H", end="")  # Clear screen, move to home
            print(self.tracker.get_display_string())
            await asyncio.sleep(1)
