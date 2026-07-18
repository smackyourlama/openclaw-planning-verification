"""Tests for the Execution Manager — ordering, retries, failure handling."""

from __future__ import annotations

import pytest

from openclaw_pv.core.models import TaskStatus
from openclaw_pv.executor.manager import ExecutionManager
from tests.conftest import AlwaysFailRunner, EchoRunner, FlakyRunner


@pytest.mark.asyncio
async def test_executes_all_tasks_in_dependency_order(linear_graph):
    order_seen: list[str] = []

    class RecordingRunner(EchoRunner):
        async def run(self, task, context):
            order_seen.append(task.name)
            return await super().run(task, context)

    mgr = ExecutionManager(runners={"default": RecordingRunner()})
    results = await mgr.execute_plan(linear_graph, context={})
    assert len(results) == 3
    # A before B before C
    assert order_seen.index("A") < order_seen.index("B") < order_seen.index("C")
    for t in linear_graph.tasks.values():
        assert t.status == TaskStatus.COMPLETED
        assert t.started_at is not None
        assert t.completed_at is not None


@pytest.mark.asyncio
async def test_retries_then_succeeds(simple_task):
    from openclaw_pv.core.models import TaskGraph

    simple_task.max_retries = 3
    graph = TaskGraph(plan_id="p1", tasks={simple_task.id: simple_task})
    flaky = FlakyRunner(fail_times=2)
    mgr = ExecutionManager(runners={"default": flaky})
    results = await mgr.execute_plan(graph, context={})
    assert results[simple_task.id]["output"] == "recovered"
    assert flaky.calls == 3  # 2 failures + 1 success
    assert simple_task.status == TaskStatus.COMPLETED
    assert simple_task.retry_count == 2


@pytest.mark.asyncio
async def test_permanent_failure_marks_task_failed(simple_task):
    from openclaw_pv.core.models import TaskGraph

    simple_task.max_retries = 1
    graph = TaskGraph(plan_id="p1", tasks={simple_task.id: simple_task})
    mgr = ExecutionManager(runners={"default": AlwaysFailRunner()})
    results = await mgr.execute_plan(graph, context={})
    assert "error" in results[simple_task.id]
    assert simple_task.status == TaskStatus.FAILED


@pytest.mark.asyncio
async def test_parallel_wave_runs_independent_tasks(simple_task):
    from openclaw_pv.core.models import Task, TaskGraph, TaskType

    a = Task(plan_id="p", name="A", description="", goal="", type=TaskType.GENERAL)
    b = Task(plan_id="p", name="B", description="", goal="", type=TaskType.GENERAL)
    graph = TaskGraph(plan_id="p", tasks={a.id: a, b.id: b})
    mgr = ExecutionManager(runners={"default": EchoRunner()})
    results = await mgr.execute_plan(graph, context={})
    assert len(results) == 2
