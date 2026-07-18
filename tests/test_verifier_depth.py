"""Deeper verification-engine coverage: syntax, type-specific checks, safety."""

from __future__ import annotations

import pytest

from openclaw_pv.core.models import Task, TaskType, VerificationType
from openclaw_pv.verifier.engine import VerificationEngine


def test_python_syntax_valid():
    ver = VerificationEngine()
    res = ver._check_python_syntax("def f():\n    return 1\n", "ok.py")
    assert res.passed is True
    assert res.score == 10.0
    assert res.check_type == VerificationType.CODE_SYNTAX


def test_python_syntax_invalid():
    ver = VerificationEngine()
    res = ver._check_python_syntax("def f(:\n  pass", "bad.py")
    assert res.passed is False
    assert res.score == 0.0
    assert res.suggestions


@pytest.mark.asyncio
async def test_verify_code_missing_code_flagged():
    ver = VerificationEngine()
    task = Task(plan_id="p", name="impl", description="", goal="", type=TaskType.CODE)
    results = await ver._verify_code(task, {"output": "no code here"})
    assert any(not r.passed for r in results)


@pytest.mark.asyncio
async def test_requirements_check_counts_criteria():
    ver = VerificationEngine()
    task = Task(
        plan_id="p", name="t", description="", goal="",
        completion_criteria=["login works", "logout works"],
    )
    good = await ver._verify_requirements(task, {"output": "login works and logout works"}, None)
    assert good.passed is True
    assert good.score == 10.0

    partial = await ver._verify_requirements(task, {"output": "login works"}, None)
    assert partial.passed is False
    assert partial.score < 10.0


@pytest.mark.asyncio
async def test_safety_check_present_in_summary():
    ver = VerificationEngine()
    task = Task(plan_id="p", name="t", description="", goal="", type=TaskType.GENERAL)
    summary = await ver.verify_task(task, {"output": "ok"}, {})
    types = {c.check_type for c in summary.checks}
    assert VerificationType.SAFETY in types
    assert VerificationType.LOGIC in types
    assert VerificationType.CONSISTENCY in types
    assert VerificationType.COMPLETENESS in types


@pytest.mark.asyncio
async def test_documentation_task_gets_doc_checks():
    ver = VerificationEngine()
    task = Task(plan_id="p", name="docs", description="", goal="", type=TaskType.DOCUMENTATION)
    summary = await ver.verify_task(
        task, {"content": "# Title\n## Install\nSteps\n## Usage\nExamples"}, {}
    )
    assert summary.checks
    assert 0.0 <= summary.overall_score <= 10.0
