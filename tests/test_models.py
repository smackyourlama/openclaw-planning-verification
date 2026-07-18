"""Tests for core data models."""

from __future__ import annotations

from openclaw_pv.core.models import (
    ExecutionPlan,
    Plan,
    QualityDimension,
    QualityScore,
    Task,
    TaskGraph,
    VerificationResult,
    VerificationSummary,
    VerificationType,
)


def test_plan_alias_is_execution_plan():
    assert Plan is ExecutionPlan


def test_task_dependency_gating():
    a = Task(plan_id="p", name="A", description="", goal="")
    b = Task(plan_id="p", name="B", description="", goal="", dependencies=[a.id])
    assert a.can_run(set())
    assert not b.can_run(set())
    assert b.can_run({a.id})
    # can_execute is the canonical name; can_run must match
    assert b.can_execute({a.id}) == b.can_run({a.id})


def test_taskgraph_topological_order():
    a = Task(plan_id="p", name="A", description="", goal="")
    b = Task(plan_id="p", name="B", description="", goal="", dependencies=[a.id])
    graph = TaskGraph(plan_id="p", tasks={a.id: a, b.id: b})
    order = [t.id for t in graph.topological_order()]
    assert order.index(a.id) < order.index(b.id)


def test_verification_summary_aggregates():
    checks = [
        VerificationResult(check_type=VerificationType.REQUIREMENT, passed=True, score=9.0, details="ok"),
        VerificationResult(check_type=VerificationType.LOGIC, passed=False, score=3.0, details="bad"),
    ]
    summary = VerificationSummary(task_id="t", checks=checks)
    summary.compute_overall()
    assert summary.overall_passed is False
    assert summary.overall_score == 6.0
    assert summary.critical_failures  # the score<5 failure is captured


def test_quality_score_from_components_weighted():
    score = QualityScore.from_components(
        accuracy=9.0, completeness=8.0, maintainability=9.0,
        security=8.0, performance=10.0, plan_id="p", threshold=8.5,
    )
    # weighted: .3*9 + .25*8 + .15*9 + .2*8 + .1*10 = 2.7+2.0+1.35+1.6+1.0 = 8.65
    assert score.overall == 8.7 or 8.6 <= score.overall <= 8.7
    assert score.passed_threshold is True
    assert score.dimensions[QualityDimension.ACCURACY] == 9.0


def test_quality_score_below_threshold():
    score = QualityScore.from_components(
        accuracy=5.0, completeness=5.0, maintainability=5.0,
        security=5.0, performance=5.0, threshold=8.5,
    )
    assert score.overall == 5.0
    assert score.passed_threshold is False


def test_empty_quality_score():
    score = QualityScore(plan_id="p")
    score.compute_overall()
    assert score.overall == 0.0
    assert score.passed_threshold is False
