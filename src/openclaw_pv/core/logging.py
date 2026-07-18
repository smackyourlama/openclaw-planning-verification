"""Structured logging for OpenClaw Planning + Verification System.

The whole codebase logs with structured keyword arguments
(``log.info("event", task_id=..., score=...)``); structlog is what makes that
work. ``get_logger`` returns a bound structlog logger.
"""

from __future__ import annotations

import logging
import sys

import structlog

from openclaw_pv.core.config import get_settings

_configured = False


def configure_logging() -> None:
    """Configure application-wide structured logging (idempotent)."""
    global _configured
    if _configured:
        return
    settings = get_settings()

    level = getattr(logging, str(settings.log_level).upper(), logging.INFO)
    logging.basicConfig(format="%(message)s", stream=sys.stderr, level=level)

    processors: list[structlog.types.Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]
    if str(getattr(settings, "log_format", "text")).lower() == "json":
        processors.append(structlog.processors.JSONRenderer())
    else:
        processors.append(structlog.dev.ConsoleRenderer(colors=False))

    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(level),
        logger_factory=structlog.PrintLoggerFactory(file=sys.stderr),
        cache_logger_on_first_use=True,
    )
    _configured = True


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """Return a bound structlog logger. Safe to call before configuration."""
    configure_logging()
    return structlog.get_logger(name)
