"""Shared fixtures for the PVS test suite."""

from __future__ import annotations

import pytest

from openclaw_pv.core.models import Task, TaskGraph, TaskType
from openclaw_pv.executor.manager import TaskRunner


class EchoRunner(TaskRunner):
    """Deterministic runner that always succeeds."""

    async def run(self, task, context):  # type: ignore[no-untyped-def]
        return {"status": "ok", "output": f"did:{task.name}", "artifacts": ["out.txt"]}


class FlakyRunner(TaskRunner):
    """Fails a configured number of times before succeeding — exercises retries."""

    def __init__(self, fail_times: int = 2):
        self.fail_times = fail_times
        self.calls = 0

    async def run(self, task, context):  # type: ignore[no-untyped-def]
        self.calls += 1
        if self.calls <= self.fail_times:
            raise RuntimeError(f"boom {self.calls}")
        return {"status": "ok", "output": "recovered"}


class AlwaysFailRunner(TaskRunner):
    async def run(self, task, context):  # type: ignore[no-untyped-def]
        raise RuntimeError("permanent failure")


@pytest.fixture
def echo_runner() -> EchoRunner:
    return EchoRunner()


@pytest.fixture
def simple_task() -> Task:
    return Task(
        plan_id="p1",
        name="Do the thing",
        description="A simple task",
        type=TaskType.GENERAL,
        goal="Complete the thing",
        completion_criteria=["thing is done"],
    )


@pytest.fixture
def linear_graph() -> TaskGraph:
    """Three tasks: b depends on a, c depends on b."""
    a = Task(plan_id="p1", name="A", description="a", goal="a", type=TaskType.GENERAL)
    b = Task(plan_id="p1", name="B", description="b", goal="b", type=TaskType.GENERAL,
             dependencies=[a.id])
    c = Task(plan_id="p1", name="C", description="c", goal="c", type=TaskType.GENERAL,
             dependencies=[b.id])
    graph = TaskGraph(plan_id="p1", tasks={a.id: a, b.id: b, c.id: c})
    graph.metadata = {"order": [a.id, b.id, c.id]}
    return graph
