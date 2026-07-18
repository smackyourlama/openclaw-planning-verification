"""Tests for verification, scoring, correction, reflection, audit, progress."""

from __future__ import annotations

import pytest

from openclaw_pv.audit.logger import AuditLogger
from openclaw_pv.core.models import (
    AuditEventType,
    Task,
    TaskStatus,
    TaskType,
)
from openclaw_pv.corrector.engine import CorrectionEngine
from openclaw_pv.decomposer.engine import TaskDecomposer
from openclaw_pv.executor.manager import ExecutionManager
from openclaw_pv.planner.engine import PlannerEngine
from openclaw_pv.progress.tracker import ProgressTracker
from openclaw_pv.reflection.engine import ReflectionEngine
from openclaw_pv.scoring.engine import QualityScorer
from openclaw_pv.verifier.engine import VerificationEngine
from tests.conftest import EchoRunner


async def _run_pipeline(request: str):
    plan = await PlannerEngine().create_plan(request)
    graph = TaskDecomposer().decompose(plan)
    mgr = ExecutionManager(runners={"default": EchoRunner()})
    results = await mgr.execute_plan(graph, context={})
    ver = VerificationEngine()
    verifs = {tid: await ver.verify_task(t, results.get(tid, {}), plan)
              for tid, t in graph.tasks.items()}
    return plan, graph, results, verifs


@pytest.mark.asyncio
async def test_verifier_returns_summary_per_task():
    _, graph, _, verifs = await _run_pipeline("Build an API with tests")
    assert set(verifs.keys()) == set(graph.tasks.keys())
    for summary in verifs.values():
        assert summary.checks, "each task should get at least one check"
        assert 0.0 <= summary.overall_score <= 10.0


@pytest.mark.asyncio
async def test_scoring_produces_all_dimensions():
    plan, graph, _, verifs = await _run_pipeline("Build a data pipeline")
    score = await QualityScorer().score_execution(plan, graph.tasks, verifs)
    from openclaw_pv.core.models import QualityDimension

    for dim in QualityDimension:
        assert dim in score.dimensions
    assert 0.0 <= score.overall <= 10.0
    assert isinstance(score.passed_threshold, bool)


@pytest.mark.asyncio
async def test_correction_returns_none_when_nothing_critical():
    task = Task(plan_id="p", name="T", description="", goal="", type=TaskType.GENERAL)
    from openclaw_pv.core.models import VerificationSummary

    empty = VerificationSummary(task_id=task.id, checks=[])
    result = await CorrectionEngine().correct(task, empty)
    assert result is None


@pytest.mark.asyncio
async def test_correction_produces_correction_on_failure():
    from openclaw_pv.core.models import VerificationResult, VerificationSummary, VerificationType

    task = Task(plan_id="p", name="T", description="", goal="", type=TaskType.CODE)
    checks = [VerificationResult(
        check_type=VerificationType.SAFETY, passed=False, score=2.0,
        details="unsafe", suggestions=["sanitize input"],
    )]
    summary = VerificationSummary(task_id=task.id, checks=checks)
    summary.compute_overall()
    correction = await CorrectionEngine().correct(task, summary)
    assert correction is not None


@pytest.mark.asyncio
async def test_reflection_records_lessons():
    plan, graph, _, verifs = await _run_pipeline("Build docs")
    score = await QualityScorer().score_execution(plan, graph.tasks, verifs)
    reflection = await ReflectionEngine().reflect(plan.id, graph.tasks, [score], [])
    assert reflection.plan_id == plan.id
    assert (
        reflection.what_went_well
        or reflection.what_failed
        or reflection.improvements
        or reflection.lessons_learned
    )


@pytest.mark.asyncio
async def test_audit_logger_buffers_and_queries():
    audit = AuditLogger()
    audit.log(AuditEventType.PLAN_CREATED, plan_id="p1", message="created")
    audit.log(AuditEventType.TASK_COMPLETED, plan_id="p1", task_id="t1")
    audit.log(AuditEventType.PLAN_CREATED, plan_id="p2")
    entries = await audit.query(plan_id="p1")
    assert len(entries) == 2
    assert all(e.plan_id == "p1" for e in entries)


def test_progress_tracker_snapshot():
    a = Task(plan_id="p", name="A", description="", goal="", status=TaskStatus.COMPLETED)
    b = Task(plan_id="p", name="B", description="", goal="", status=TaskStatus.PENDING)
    from openclaw_pv.core.models import ExecutionPlan

    plan = ExecutionPlan(request="r", objective="o")
    tracker = ProgressTracker()
    tracker.start(plan, {a.id: a, b.id: b})
    snap = tracker.get_snapshot()
    assert snap.total_tasks == 2
    assert snap.completed == 1
