"""Tests for the Planner and Task Decomposer engines."""

from __future__ import annotations

import pytest

from openclaw_pv.decomposer.engine import TaskDecomposer
from openclaw_pv.planner.engine import PlannerEngine


@pytest.mark.asyncio
async def test_planner_produces_structured_plan():
    plan = await PlannerEngine().create_plan(
        "Build a SaaS dashboard with authentication and tests"
    )
    assert plan.objective
    assert plan.success_criteria, "plan must define success criteria"
    assert plan.required_tools, "plan should infer required tools"
    # planner must not execute — it only plans (no task graph attached yet)
    assert plan.task_graph is None


@pytest.mark.asyncio
async def test_planner_review_returns_assessment():
    planner = PlannerEngine()
    plan = await planner.create_plan("Write documentation for the API")
    review = await planner.review_plan(plan)
    assert isinstance(review, dict)


@pytest.mark.asyncio
async def test_decomposer_creates_independent_tasks():
    plan = await PlannerEngine().create_plan("Create a REST API with routes, models and tests")
    graph = TaskDecomposer().decompose(plan)
    assert len(graph.tasks) >= 3
    assert graph.plan_id == plan.id
    # every task has a goal and completion criteria concept
    for t in graph.tasks.values():
        assert t.name
        assert t.goal
        assert t.plan_id == plan.id


@pytest.mark.asyncio
async def test_decomposer_dependencies_are_valid_ids():
    plan = await PlannerEngine().create_plan("Build and deploy a web app")
    graph = TaskDecomposer().decompose(plan)
    valid_ids = set(graph.tasks.keys())
    for t in graph.tasks.values():
        for dep in t.dependencies:
            assert dep in valid_ids, "dependency must reference a real task id"
    # graph must be acyclic
    order = graph.topological_order()
    assert len(order) == len(graph.tasks)
