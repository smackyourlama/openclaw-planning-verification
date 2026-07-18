"""Audit Logger - Immutable audit trail for all execution events."""

from __future__ import annotations

import asyncio
import contextlib
from datetime import datetime
from typing import Any

from openclaw_pv.core.config import get_settings
from openclaw_pv.core.logging import get_logger
from openclaw_pv.core.models import AuditEventType, AuditLogEntry

log = get_logger(__name__)


class AuditLogger:
    """Immutable audit logging for all PVS events."""

    def __init__(self):
        self.settings = get_settings()
        self._buffer: list[AuditLogEntry] = []
        self._flush_task: asyncio.Task | None = None
        self._lock = asyncio.Lock()

    async def start(self) -> None:
        """Start background flusher."""
        self._flush_task = asyncio.create_task(self._periodic_flush())
        log.info("audit.started")

    async def stop(self) -> None:
        """Stop and flush remaining."""
        if self._flush_task:
            self._flush_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._flush_task
        await self._flush()
        log.info("audit.stopped")

    def log(
        self,
        event_type: AuditEventType,
        plan_id: str | None = None,
        task_id: str | None = None,
        message: str = "",
        data: dict[str, Any] | None = None,
        user_id: str | None = None,
        session_id: str | None = None,
    ) -> AuditLogEntry:
        """Log an audit event (non-blocking, buffered)."""
        entry = AuditLogEntry(
            event_type=event_type,
            plan_id=plan_id,
            task_id=task_id,
            user_id=user_id,
            session_id=session_id,
            message=message,
            data=data or {},
        )
        self._buffer.append(entry)
        return entry

    async def _periodic_flush(self) -> None:
        """Periodically flush buffer to disk."""
        while True:
            await asyncio.sleep(5)  # Flush every 5 seconds
            await self._flush()

    async def _flush(self) -> None:
        """Flush buffer to disk."""
        if not self._buffer:
            return

        async with self._lock:
            entries = self._buffer
            self._buffer = []

        if not entries:
            return

        log_path = self.settings.logs_dir / "audit.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)

        lines = [entry.model_dump_json() for entry in entries]
        with log_path.open("a") as f:
            f.write("\n".join(lines) + "\n")

    async def query(
        self,
        plan_id: str | None = None,
        task_id: str | None = None,
        event_type: AuditEventType | None = None,
        since: datetime | None = None,
        limit: int = 1000,
    ) -> list[AuditLogEntry]:
        """Query the audit log (in-memory buffer + flushed disk entries)."""

        def _matches(entry: AuditLogEntry) -> bool:
            if plan_id and entry.plan_id != plan_id:
                return False
            if task_id and entry.task_id != task_id:
                return False
            if event_type and entry.event_type != event_type:
                return False
            return not (since and entry.timestamp < since)

        results: list[AuditLogEntry] = []
        seen: set[str] = set()

        # In-memory buffer first — entries logged but not yet flushed.
        for entry in self._buffer:
            if _matches(entry) and entry.id not in seen:
                results.append(entry)
                seen.add(entry.id)

        log_path = self.settings.logs_dir / "audit.log"
        if log_path.exists():
            with log_path.open() as f:
                for line in f:
                    try:
                        entry = AuditLogEntry.model_validate_json(line.strip())
                    except Exception:
                        continue
                    if entry.id in seen or not _matches(entry):
                        continue
                    results.append(entry)
                    seen.add(entry.id)

        results.sort(key=lambda e: e.timestamp, reverse=True)
        return results[:limit]

    def get_plan_summary(self, plan_id: str) -> dict[str, Any]:
        """Get execution summary for a plan."""
        # Query from disk (simplified - would use DB in production)
        entries = self.query(plan_id=plan_id, limit=10000)
        return {
            "plan_id": plan_id,
            "total_events": len(entries),
            "event_types": list({e.event_type.value for e in entries}),
            "start_time": min(e.timestamp for e in entries) if entries else None,
            "end_time": max(e.timestamp for e in entries) if entries else None,
            "tasks": list({e.task_id for e in entries if e.task_id}),
        }
