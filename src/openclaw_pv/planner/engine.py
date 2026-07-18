"""Planner Engine - Analyzes requests and creates structured execution plans."""

from __future__ import annotations

from typing import Any

from openclaw_pv.core.config import get_settings
from openclaw_pv.core.logging import get_logger
from openclaw_pv.core.models import Plan, TaskType

log = get_logger(__name__)

PLANNER_SYSTEM_PROMPT = """You are an expert task planner for OpenClaw. Analyze the user's request and create a detailed execution plan.

Your output MUST be valid JSON matching the PlanSchema exactly. No additional text.

Consider:
1. Objective - What is the user actually trying to achieve?
2. Constraints - Limitations, requirements, boundaries
3. Dependencies - What must happen before what
4. Risks - What could go wrong
5. Required tools - What capabilities are needed
6. Required files - What files/repos are involved
7. Success criteria - How to know when done

Task types: code, research, documentation, analysis, automation, security, testing, deployment, general

Think step by step. Be specific and actionable."""


PLANNER_USER_PROMPT = """Analyze this request and create an execution plan:

Request: {request}

Context: {context}

Output JSON with these fields:
- objective: Clear statement of goal
- constraints: List of constraints/limitations
- dependencies: List of dependencies (what must happen first)
- risks: List of potential risks
- required_tools: List of tool names needed
- required_files: List of file paths or repos
- success_criteria: List of measurable completion criteria
- suggested_task_types: List of task types in rough order"""


class PlannerEngine:
    """Generates structured execution plans from natural language requests."""

    def __init__(self, llm_client: Any | None = None):
        self.settings = get_settings()
        self.llm_client = llm_client

    async def create_plan(
        self,
        request: str,
        context: dict[str, Any] | None = None,
    ) -> Plan:
        """Create an execution plan for the given request."""
        log.info("planner.create_plan", request=request[:100])

        if self.llm_client:
            plan_data = await self._llm_plan(request, context or {})
        else:
            plan_data = self._fallback_plan(request, context or {})

        plan = Plan(
            request=request,
            objective=plan_data.get("objective", request),
            constraints=plan_data.get("constraints", []),
            dependencies=plan_data.get("dependencies", []),
            risks=plan_data.get("risks", []),
            required_tools=plan_data.get("required_tools", []),
            required_files=plan_data.get("required_files", []),
            success_criteria=plan_data.get("success_criteria", []),
            metadata={
                "suggested_task_types": plan_data.get("suggested_task_types", []),
                "context": context,
            },
        )

        log.info("planner.plan_created", plan_id=plan.id, tasks=len(plan_data.get("suggested_task_types", [])))
        return plan

    async def _llm_plan(self, request: str, context: dict[str, Any]) -> dict[str, Any]:
        """Use LLM to generate plan."""
        # TODO: Implement actual LLM call
        # For now, use structured fallback
        return self._fallback_plan(request, context)

    def _fallback_plan(self, request: str, context: dict[str, Any]) -> dict[str, Any]:
        """Heuristic-based planning when LLM unavailable."""
        req_lower = request.lower()

        # Detect task type from keywords
        task_types = []
        if any(k in req_lower for k in ["build", "create", "write", "implement", "code", "develop", "api", "function", "class"]):
            task_types.append(TaskType.CODE)
        if any(k in req_lower for k in ["research", "find", "search", "investigate", "analyze", "study"]):
            task_types.append(TaskType.RESEARCH)
        if any(k in req_lower for k in ["document", "readme", "docs", "guide", "tutorial", "explain"]):
            task_types.append(TaskType.DOCUMENTATION)
        if any(k in req_lower for k in ["test", "verify", "check", "validate", "lint", "security"]):
            task_types.append(TaskType.TESTING)
        if any(k in req_lower for k in ["deploy", "release", "publish", "ci", "cd", "pipeline"]):
            task_types.append(TaskType.DEPLOYMENT)
        if any(k in req_lower for k in ["secure", "audit", "vulnerability", "penetration", "threat"]):
            task_types.append(TaskType.SECURITY)
        if any(k in req_lower for k in ["automate", "script", "cron", "schedule", "workflow"]):
            task_types.append(TaskType.AUTOMATION)
        if any(k in req_lower for k in ["analyze", "review", "assess", "evaluate", "compare"]):
            task_types.append(TaskType.ANALYSIS)

        if not task_types:
            task_types = [TaskType.GENERAL]

        # Basic heuristics for tools/files
        tools = ["file_ops", "shell"]
        if TaskType.CODE in task_types:
            tools.extend(["editor", "linter", "test_runner"])
        if TaskType.RESEARCH in task_types:
            tools.extend(["web_search", "web_fetch"])
        if TaskType.DOCUMENTATION in task_types:
            tools.extend(["editor", "markdown_lint"])

        files = context.get("files", [])
        if context.get("repo"):
            files.append(context["repo"])

        return {
            "objective": request,
            "constraints": [
                "Follow existing code patterns",
                "Maintain security best practices",
                "Write tests for new code",
            ],
            "dependencies": [
                "Understand existing codebase structure",
                "Identify integration points",
            ],
            "risks": [
                "Breaking existing functionality",
                "Scope creep",
                "Performance regression",
            ],
            "required_tools": tools,
            "required_files": files,
            "success_criteria": [
                "All tasks completed without errors",
                "Tests pass",
                "Code follows style guide",
                "Documentation updated",
            ],
            "suggested_task_types": [t.value for t in task_types],
        }

    async def review_plan(self, plan: Plan) -> dict[str, Any]:
        """Review a plan for completeness and quality."""
        issues = []
        warnings = []

        if not plan.success_criteria:
            warnings.append("No success criteria defined")

        if not plan.required_tools:
            warnings.append("No tools specified")

        meta = plan.metadata or {}
        if not plan.required_files and not (meta.get("context") or {}).get("repo"):
            warnings.append("No files or repository specified")

        if len(meta.get("suggested_task_types", [])) == 1:
            warnings.append("Only one task type detected - plan may be too simple")

        return {
            "valid": len(issues) == 0,
            "issues": issues,
            "warnings": warnings,
            "score": max(0, 100 - len(issues) * 20 - len(warnings) * 5),
        }
