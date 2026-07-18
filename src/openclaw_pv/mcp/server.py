"""MCP Server for OpenClaw Planning + Verification System."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from mcp.server import NotificationOptions, Server
from mcp.server.models import InitializationOptions
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool

from openclaw_pv.audit.logger import AuditLogger
from openclaw_pv.core.config import get_settings
from openclaw_pv.core.logging import configure_logging, get_logger
from openclaw_pv.core.models import (
    Plan,
    Task,
    TaskGraph,
    TaskStatus,
    VerificationSummary,
)
from openclaw_pv.corrector.engine import CorrectionEngine
from openclaw_pv.decomposer.engine import TaskDecomposer
from openclaw_pv.executor.manager import ExecutionManager
from openclaw_pv.planner.engine import PlannerEngine
from openclaw_pv.progress.tracker import ProgressTracker
from openclaw_pv.scoring.engine import QualityScorer
from openclaw_pv.verifier.engine import VerificationEngine

log = get_logger(__name__)


class PlanningVerificationServer:
    """MCP server exposing planning + verification tools."""

    def __init__(self):
        self.settings = get_settings()
        configure_logging()

        # Core components
        self.planner = PlannerEngine()
        self.decomposer = TaskDecomposer()
        self.executor = ExecutionManager()
        self.verifier = VerificationEngine()
        self.corrector = CorrectionEngine()
        self.scorer = QualityScorer()
        self.audit = AuditLogger()
        self.progress = ProgressTracker()

        # Active plans
        self.plans: dict[str, Plan] = {}
        self.task_graphs: dict[str, TaskGraph] = {}
        self.task_statuses: dict[str, dict[str, Task]] = {}

    async def initialize(self) -> None:
        """Initialize components."""
        await self.audit.start()
        log.info("pv.mcp.initialized")

    async def shutdown(self) -> None:
        """Cleanup."""
        await self.audit.stop()

    def get_tools(self) -> list[Tool]:
        """Return list of MCP tools."""
        return [
            Tool(
                name="planning_create_plan",
                description="Create an execution plan from a natural language request",
                inputSchema={
                    "type": "object",
                    "required": ["request"],
                    "properties": {
                        "request": {"type": "string", "description": "User request"},
                        "context": {"type": "object", "description": "Additional context"},
                    },
                },
            ),
            Tool(
                name="planning_review_plan",
                description="Review a plan for completeness and quality",
                inputSchema={
                    "type": "object",
                    "required": ["plan_id"],
                    "properties": {
                        "plan_id": {"type": "string"},
                    },
                },
            ),
            Tool(
                name="execution_run_task",
                description="Execute a single task from a plan",
                inputSchema={
                    "type": "object",
                    "required": ["plan_id", "task_id"],
                    "properties": {
                        "plan_id": {"type": "string"},
                        "task_id": {"type": "string"},
                        "input_data": {"type": "object"},
                    },
                },
            ),
            Tool(
                name="verification_verify_output",
                description="Verify task output against requirements",
                inputSchema={
                    "type": "object",
                    "required": ["plan_id", "task_id"],
                    "properties": {
                        "plan_id": {"type": "string"},
                        "task_id": {"type": "string"},
                        "output": {"type": "object"},
                    },
                },
            ),
            Tool(
                name="verification_generate_score",
                description="Generate quality score for a plan",
                inputSchema={
                    "type": "object",
                    "required": ["plan_id"],
                    "properties": {
                        "plan_id": {"type": "string"},
                    },
                },
            ),
            Tool(
                name="correction_retry_task",
                description="Apply correction to failed task and re-verify",
                inputSchema={
                    "type": "object",
                    "required": ["plan_id", "task_id"],
                    "properties": {
                        "plan_id": {"type": "string"},
                        "task_id": {"type": "string"},
                    },
                },
            ),
            Tool(
                name="audit_store_log",
                description="Store an audit log entry",
                inputSchema={
                    "type": "object",
                    "required": ["event_type", "message"],
                    "properties": {
                        "event_type": {"type": "string"},
                        "plan_id": {"type": "string"},
                        "task_id": {"type": "string"},
                        "message": {"type": "string"},
                        "data": {"type": "object"},
                    },
                },
            ),
            Tool(
                name="progress_status",
                description="Get current progress status",
                inputSchema={
                    "type": "object",
                    "required": ["plan_id"],
                    "properties": {
                        "plan_id": {"type": "string"},
                    },
                },
            ),
        ]

    async def handle_tool(self, name: str, arguments: dict[str, Any]) -> list[TextContent]:
        """Handle tool invocation."""
        try:
            if name == "planning_create_plan":
                return await self._create_plan(arguments)
            if name == "planning_review_plan":
                return await self._review_plan(arguments)
            if name == "execution_run_task":
                return await self._run_task(arguments)
            if name == "verification_verify_output":
                return await self._verify_output(arguments)
            if name == "verification_generate_score":
                return await self._generate_score(arguments)
            if name == "correction_retry_task":
                return await self._retry_task(arguments)
            if name == "audit_store_log":
                return await self._store_log(arguments)
            if name == "progress_status":
                return await self._get_status(arguments)
            return [TextContent(type="text", text=f"Unknown tool: {name}")]
        except Exception as e:
            log.exception("mcp.tool.error", tool=name)
            return [TextContent(type="text", text=f"Error: {e}")]

    async def _create_plan(self, args: dict[str, Any]) -> list[TextContent]:
        request = args["request"]
        context = args.get("context", {})

        plan = await self.planner.create_plan(request, context)
        graph = self.decomposer.decompose(plan)
        plan.task_graph = graph

        self.plans[plan.id] = plan
        self.task_graphs[plan.id] = graph
        self.task_statuses[plan.id] = dict(graph.tasks.items())

        await self.audit.log(
            event_type="plan_created",
            plan_id=plan.id,
            message=f"Created plan for: {request}",
            data={"task_count": len(graph.tasks)},
        )

        return [TextContent(
            type="text",
            text=json.dumps({
                "plan_id": plan.id,
                "objective": plan.objective,
                "task_count": len(graph.tasks),
                "tasks": [
                    {
                        "id": t.id,
                        "name": t.name,
                        "type": t.type.value if hasattr(t.type, 'value') else str(t.type),
                        "dependencies": t.dependencies,
                    }
                    for t in graph.tasks.values()
                ],
            }, indent=2)
        )]

    async def _review_plan(self, args: dict[str, Any]) -> list[TextContent]:
        plan_id = args["plan_id"]
        plan = self.plans.get(plan_id)
        if not plan:
            return [TextContent(type="text", text=f"Plan not found: {plan_id}")]

        review = await self.planner.review_plan(plan)
        return [TextContent(type="text", text=json.dumps(review, indent=2))]

    async def _run_task(self, args: dict[str, Any]) -> list[TextContent]:
        plan_id = args["plan_id"]
        task_id = args["task_id"]
        input_data = args.get("input_data", {})

        graph = self.task_graphs.get(plan_id)
        if not graph:
            return [TextContent(type="text", text=f"Plan not found: {plan_id}")]

        task = graph.tasks.get(task_id)
        if not task:
            return [TextContent(type="text", text=f"Task not found: {task_id}")]

        # Check dependencies
        statuses = self.task_statuses[plan_id]
        completed = {tid for tid, t in statuses.items() if t.status == TaskStatus.COMPLETED}
        if not task.can_run(completed):
            return [TextContent(type="text", text=f"Task dependencies not met: {task.dependencies}")]

        # Run task (placeholder - would use actual runner)
        task.status = TaskStatus.RUNNING
        # In real implementation, use executor.run_task
        task.status = TaskStatus.COMPLETED
        task.output_data = {"result": "Task executed", "input": input_data}

        await self.audit.log(
            event_type="task_completed",
            plan_id=plan_id,
            task_id=task_id,
            message=f"Completed task: {task.name}",
        )

        return [TextContent(type="text", text=json.dumps({
            "task_id": task_id,
            "status": task.status.value,
            "output": task.output_data,
        }, indent=2))]

    async def _verify_output(self, args: dict[str, Any]) -> list[TextContent]:
        plan_id = args["plan_id"]
        task_id = args["task_id"]
        output = args["output"]

        graph = self.task_graphs.get(plan_id)
        if not graph:
            return [TextContent(type="text", text=f"Plan not found: {plan_id}")]

        task = graph.tasks.get(task_id)
        if not task:
            return [TextContent(type="text", text=f"Task not found: {task_id}")]

        task.output_data = output
        verification = await self.verifier.verify_task(task, output)

        await self.audit.log(
            event_type="verification_completed",
            plan_id=plan_id,
            task_id=task_id,
            message=f"Verification {'passed' if verification.overall_passed else 'failed'}",
            data={"score": verification.overall_score, "passed": verification.overall_passed},
        )

        return [TextContent(type="text", text=json.dumps({
            "task_id": task_id,
            "passed": verification.overall_passed,
            "score": verification.overall_score,
            "checks": [
                {
                    "type": c.check_type.value,
                    "passed": c.passed,
                    "score": c.score,
                    "details": c.details,
                }
                for c in verification.checks
            ],
        }, indent=2))]

    async def _generate_score(self, args: dict[str, Any]) -> list[TextContent]:
        plan_id = args["plan_id"]
        plan = self.plans.get(plan_id)
        if not plan:
            return [TextContent(type="text", text=f"Plan not found: {plan_id}")]

        graph = self.task_graphs.get(plan_id)
        if not graph:
            return [TextContent(type="text", text=f"Task graph not found: {plan_id}")]

        # Build verification results
        verifications = {}
        for tid, task in graph.tasks.items():
            if task.verification_results:
                verifications[tid] = VerificationSummary(
                    task_id=tid,
                    checks=task.verification_results,
                )
                verifications[tid].compute_overall()

        score = await self.scorer.score_execution(plan, graph.tasks, verifications)

        return [TextContent(type="text", text=json.dumps({
            "plan_id": plan_id,
            "overall": score.overall,
            "passed_threshold": score.passed_threshold,
            "threshold": score.threshold,
            "dimensions": {k.value: v for k, v in score.dimensions.items()},
            "details": score.details,
        }, indent=2))]

    async def _retry_task(self, args: dict[str, Any]) -> list[TextContent]:
        plan_id = args["plan_id"]
        task_id = args["task_id"]

        graph = self.task_graphs.get(plan_id)
        if not graph:
            return [TextContent(type="text", text=f"Plan not found: {plan_id}")]

        task = graph.tasks.get(task_id)
        if not task:
            return [TextContent(type="text", text=f"Task not found: {task_id}")]

        # Build verification from existing results
        verification = VerificationSummary(
            task_id=task_id,
            checks=task.verification_results,
        )
        verification.compute_overall()

        if verification.overall_passed:
            return [TextContent(type="text", text="Task already passes verification")]

        success, new_output, attempts = await self.corrector.correct(
            task, verification, {"plan_id": plan_id}
        )

        await self.audit.log(
            event_type="correction_applied",
            plan_id=plan_id,
            task_id=task_id,
            message=f"Correction {'succeeded' if success else 'failed'}",
            data={"attempts": len(attempts)},
        )

        return [TextContent(type="text", text=json.dumps({
            "task_id": task_id,
            "correction_success": success,
            "attempts": len(attempts),
            "new_output": new_output,
        }, indent=2))]

    async def _store_log(self, args: dict[str, Any]) -> list[TextContent]:
        entry = self.audit.log(
            event_type=args["event_type"],
            plan_id=args.get("plan_id"),
            task_id=args.get("task_id"),
            message=args["message"],
            data=args.get("data", {}),
        )
        return [TextContent(type="text", text=f"Logged: {entry.id}")]

    async def _get_status(self, args: dict[str, Any]) -> list[TextContent]:
        plan_id = args["plan_id"]
        graph = self.task_graphs.get(plan_id)
        if not graph:
            return [TextContent(type="text", text=f"Plan not found: {plan_id}")]

        snap = self.progress.get_snapshot()
        return [TextContent(type="text", text=snap.get_display_string())]


_server: PlanningVerificationServer | None = None


async def serve() -> None:
    """Async entrypoint — run the MCP stdio server."""
    global _server
    _server = PlanningVerificationServer()
    await _server.initialize()

    server = Server("openclaw-planning-verification")

    @server.list_tools()
    async def list_tools() -> list[Tool]:
        return _server.get_tools()

    @server.call_tool()
    async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
        return await _server.handle_tool(name, arguments)

    async with stdio_server() as (read, write):
        await server.run(
            read,
            write,
            InitializationOptions(
                server_name="openclaw-planning-verification",
                server_version="0.1.0",
                capabilities=server.get_capabilities(
                    notification_options=NotificationOptions(),
                    experimental_capabilities={},
                ),
            ),
        )


def run() -> None:
    """Sync entrypoint used by the ``pvs-mcp`` console script."""
    asyncio.run(serve())


if __name__ == "__main__":
    run()
