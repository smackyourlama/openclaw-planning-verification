"""Core data models for OpenClaw Planning + Verification System."""

from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class TaskStatus(enum.StrEnum):
    """Task execution status."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    RETRYING = "retrying"
    BLOCKED = "blocked"
    SKIPPED = "skipped"


class TaskType(enum.StrEnum):
    """Type of task for specialized execution."""

    CODE = "code"
    RESEARCH = "research"
    DOCUMENTATION = "documentation"
    ANALYSIS = "analysis"
    AUTOMATION = "automation"
    SECURITY = "security"
    TESTING = "testing"
    DEPLOYMENT = "deployment"
    GENERAL = "general"


class VerificationType(enum.StrEnum):
    """Type of verification check."""

    REQUIREMENT = "requirement"
    LOGIC = "logic"
    CONSISTENCY = "consistency"
    COMPLETENESS = "completeness"
    SAFETY = "safety"
    CODE_SYNTAX = "code_syntax"
    CODE_TESTS = "code_tests"
    CODE_LINT = "code_lint"
    CODE_SECURITY = "code_security"
    RESEARCH_SOURCES = "research_sources"
    RESEARCH_CLAIMS = "research_claims"
    DOCS_STRUCTURE = "docs_structure"
    DOCS_COMPLETENESS = "docs_completeness"


class CorrectionStrategyType(enum.StrEnum):
    """Type of correction strategy."""

    CODE_FIX = "code_fix"
    CONTENT_REWRITE = "content_rewrite"
    LOGIC_REPAIR = "logic_repair"
    ADD_MISSING = "add_missing"
    REMOVE_INVALID = "remove_invalid"
    RESTRUCTURE = "restructure"


class QualityDimension(enum.StrEnum):
    """Quality scoring dimensions."""

    ACCURACY = "accuracy"
    COMPLETENESS = "completeness"
    MAINTAINABILITY = "maintainability"
    SECURITY = "security"
    PERFORMANCE = "performance"


class AuditEventType(enum.StrEnum):
    """Types of audit log events."""

    PLAN_CREATED = "plan_created"
    PLAN_REVIEWED = "plan_reviewed"
    TASK_STARTED = "task_started"
    TASK_COMPLETED = "task_completed"
    TASK_FAILED = "task_failed"
    TASK_RETRYING = "task_retrying"
    VERIFICATION_STARTED = "verification_started"
    VERIFICATION_PASSED = "verification_passed"
    VERIFICATION_FAILED = "verification_failed"
    CORRECTION_STARTED = "correction_started"
    CORRECTION_APPLIED = "correction_applied"
    CORRECTION_FAILED = "correction_failed"
    QUALITY_SCORED = "quality_scored"
    EXECUTION_COMPLETED = "execution_completed"
    EXECUTION_FAILED = "execution_failed"
    REFLECTION_RECORDED = "reflection_recorded"


class ExecutionPlan(BaseModel):
    """Top-level execution plan."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    request: str
    objective: str
    constraints: list[str] = Field(default_factory=list)
    dependencies: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    required_tools: list[str] = Field(default_factory=list)
    required_files: list[str] = Field(default_factory=list)
    success_criteria: list[str] = Field(default_factory=list)
    task_graph: TaskGraph | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


# Backwards/ergonomic alias — modules refer to the plan type as ``Plan``.
Plan = ExecutionPlan


class Task(BaseModel):
    """Individual executable task."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    plan_id: str
    name: str
    description: str
    type: TaskType = TaskType.GENERAL
    goal: str
    completion_criteria: list[str] = Field(default_factory=list)
    dependencies: list[str] = Field(default_factory=list)  # Task IDs
    status: TaskStatus = TaskStatus.PENDING
    assigned_tool: str | None = None
    input_data: dict[str, Any] = Field(default_factory=dict)
    output_data: dict[str, Any] | None = None
    error: str | None = None
    retry_count: int = 0
    max_retries: int = 3
    started_at: datetime | None = None
    completed_at: datetime | None = None
    verification_results: list[VerificationResult] = Field(default_factory=list)
    corrections: list[Correction] = Field(default_factory=list)
    quality_scores: dict[QualityDimension, float] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)

    def can_execute(self, completed_task_ids: set[str]) -> bool:
        """Check if all dependencies are satisfied."""
        return all(dep in completed_task_ids for dep in self.dependencies)

    def can_run(self, completed_task_ids: set[str]) -> bool:
        """Alias for :meth:`can_execute` used by the executor and MCP server."""
        return self.can_execute(completed_task_ids)


class TaskGraph(BaseModel):
    """DAG of tasks with dependencies."""

    plan_id: str = ""
    tasks: dict[str, Task] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)

    def add_task(self, task: Task) -> None:
        self.tasks[task.id] = task

    def get_executable_tasks(self, completed: set[str]) -> list[Task]:
        """Get tasks ready to execute."""
        return [
            t for t in self.tasks.values()
            if t.status == TaskStatus.PENDING and t.can_execute(completed)
        ]

    def topological_order(self) -> list[Task]:
        """Return tasks in topological order."""
        # Kahn's algorithm — a task's in-degree is the count of its own
        # dependencies that exist in this graph.
        in_degree = {
            tid: sum(1 for dep in task.dependencies if dep in self.tasks)
            for tid, task in self.tasks.items()
        }

        queue = [tid for tid, deg in in_degree.items() if deg == 0]
        result = []

        while queue:
            tid = queue.pop(0)
            task = self.tasks[tid]
            result.append(task)
            for other in self.tasks.values():
                if tid in other.dependencies:
                    in_degree[other.id] -= 1
                    if in_degree[other.id] == 0:
                        queue.append(other.id)

        if len(result) != len(self.tasks):
            raise ValueError("Cycle detected in task graph")

        return result


class VerificationResult(BaseModel):
    """Result of a single verification check."""

    check_type: VerificationType
    passed: bool
    score: float = Field(ge=0.0, le=10.0)
    details: str
    evidence: dict[str, Any] = Field(default_factory=dict)
    suggestions: list[str] = Field(default_factory=list)


class VerificationSummary(BaseModel):
    """Aggregated verification results for a task."""

    task_id: str
    checks: list[VerificationResult] = Field(default_factory=list)
    overall_passed: bool = True
    overall_score: float = 10.0
    critical_failures: list[str] = Field(default_factory=list)

    def compute_overall(self) -> None:
        """Compute aggregate pass/fail and score."""
        if not self.checks:
            self.overall_passed = True
            self.overall_score = 10.0
            return

        self.overall_passed = all(c.passed for c in self.checks)
        self.overall_score = sum(c.score for c in self.checks) / len(self.checks)
        self.critical_failures = [
            c.details for c in self.checks if not c.passed and c.score < 5.0
        ]


class Correction(BaseModel):
    """Record of a correction attempt."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    task_id: str
    strategy: CorrectionStrategyType
    description: str
    changes: dict[str, Any] = Field(default_factory=dict)
    applied: bool = False
    verification_after: VerificationSummary | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)


class QualityScore(BaseModel):
    """Quality scores for an execution."""

    plan_id: str
    dimensions: dict[QualityDimension, float] = Field(default_factory=dict)
    overall: float = 0.0
    passed_threshold: bool = False
    threshold: float = 8.5
    details: dict[str, Any] = Field(default_factory=dict)

    def compute_overall(self, threshold: float = 8.5) -> None:
        """Compute weighted overall score."""
        if not self.dimensions:
            self.overall = 0.0
            self.passed_threshold = False
            return

        weights = {
            QualityDimension.ACCURACY: 0.3,
            QualityDimension.COMPLETENESS: 0.25,
            QualityDimension.MAINTAINABILITY: 0.15,
            QualityDimension.SECURITY: 0.2,
            QualityDimension.PERFORMANCE: 0.1,
        }

        total = sum(
            self.dimensions.get(dim, 0) * weights.get(dim, 0.2)
            for dim in QualityDimension
        )
        self.overall = round(total, 1)
        self.passed_threshold = self.overall >= threshold
        self.threshold = threshold

    @classmethod
    def from_components(
        cls,
        accuracy: float,
        completeness: float,
        maintainability: float,
        security: float,
        performance: float,
        plan_id: str = "",
        threshold: float = 8.5,
    ) -> QualityScore:
        """Build a QualityScore from the five named quality dimensions."""
        score = cls(
            plan_id=plan_id,
            dimensions={
                QualityDimension.ACCURACY: accuracy,
                QualityDimension.COMPLETENESS: completeness,
                QualityDimension.MAINTAINABILITY: maintainability,
                QualityDimension.SECURITY: security,
                QualityDimension.PERFORMANCE: performance,
            },
            threshold=threshold,
        )
        score.compute_overall(threshold)
        return score


class AuditLogEntry(BaseModel):
    """Immutable audit log entry."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    event_type: AuditEventType
    plan_id: str | None = None
    task_id: str | None = None
    user_id: str | None = None
    session_id: str | None = None
    message: str
    data: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)


class Reflection(BaseModel):
    """Post-execution reflection for learning."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    plan_id: str
    task_id: str | None = None
    what_went_well: list[str] = Field(default_factory=list)
    what_failed: list[str] = Field(default_factory=list)
    improvements: list[str] = Field(default_factory=list)
    lessons_learned: list[str] = Field(default_factory=list)
    knowledge_records: list[dict[str, Any]] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class ProgressSnapshot(BaseModel):
    """Current progress state for display."""

    plan_id: str
    total_tasks: int
    completed: int
    failed: int
    running: int
    pending: int
    blocked: int
    current_task: str | None = None
    phase: Literal["planning", "execution", "verification", "correction", "completed"]
    estimated_completion: datetime | None = None
    quality_score: float | None = None
