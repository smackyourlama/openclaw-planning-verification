"""Tests for low-coverage modules"""
import asyncio
import pytest
from datetime import datetime
from sqlalchemy import text

from openclaw_pv.audit.logger import AuditLogger
from openclaw_pv.core.database import init_db, get_session, close_db
from openclaw_pv.progress.tracker import ProgressTracker, ConsoleProgressDisplay
from openclaw_pv.corrector.engine import CorrectionEngine
from openclaw_pv.planner.engine import PlannerEngine
from openclaw_pv.verifier.engine import VerificationEngine
from openclaw_pv.core.models import (
    Plan, Task, TaskStatus, TaskType, VerificationType, 
    AuditEventType, VerificationSummary, VerificationResult
)


class TestAuditLoggerExtra:
    @pytest.mark.asyncio
    async def test_audit_logger_query_with_since(self):
        logger = AuditLogger()
        await logger.start()
        
        entry = logger.log(
            event_type=AuditEventType.TASK_STARTED,
            plan_id="plan-1",
            task_id="task-1",
            message="Test"
        )
        
        results = await logger.query(
            plan_id="plan-1",
            since=datetime.now()
        )
        assert isinstance(results, list)
        
        await logger.stop()

    @pytest.mark.asyncio
    async def test_audit_logger_get_plan_summary_empty(self):
        logger = AuditLogger()
        await logger.start()
        
        summary = logger.get_plan_summary("nonexistent")
        assert summary["plan_id"] == "nonexistent"
        assert summary["total_events"] == 0
        
        await logger.stop()

    @pytest.mark.asyncio
    async def test_audit_logger_flush(self):
        logger = AuditLogger()
        await logger.start()
        
        logger.log(
            event_type=AuditEventType.PLAN_CREATED,
            plan_id="plan-1",
            message="Test"
        )
        
        await logger._flush()
        
        await logger.stop()


class TestDatabaseExtra:
    @pytest.mark.asyncio
    async def test_database_session_context_manager(self):
        await init_db()
        
        async with get_session() as session:
            assert session is not None
            result = await session.execute(text("SELECT 1"))
            assert result is not None
        
        await close_db()


class TestProgressTrackerExtra:
    def test_progress_tracker_phase_changes(self):
        tracker = ProgressTracker()
        
        plan = Plan(id="p1", request="Test", objective="Test")
        task = Task(
            plan_id="p1", name="Test", description="Desc",
            type=TaskType.CODE, goal="Goal", completion_criteria=["Done"]
        )
        
        tracker.start(plan, {task.id: task})
        
        tracker.set_phase("planning")
        assert tracker._phase == "planning"
        
        tracker.set_phase("execution")
        assert tracker._phase == "execution"
        
        tracker.set_phase("verification")
        assert tracker._phase == "verification"
        
        tracker.set_phase("correction")
        assert tracker._phase == "correction"
        
        tracker.set_phase("completed")
        assert tracker._phase == "completed"

    def test_progress_tracker_empty_plan(self):
        tracker = ProgressTracker()
        snap = tracker.get_snapshot()
        
        assert snap.total_tasks == 0
        assert snap.phase == "planning"

    def test_progress_display_string_no_tasks(self):
        tracker = ProgressTracker()
        display = tracker.get_display_string()
        assert "No tasks" in display

    def test_console_display_start_stop(self):
        tracker = ProgressTracker()
        display = ConsoleProgressDisplay(tracker)
        
        asyncio.run(display.start())
        asyncio.run(display.stop())


class TestCorrectorExtra:
    @pytest.mark.asyncio
    async def test_correction_engine_no_failures(self):
        engine = CorrectionEngine(llm_client=None)
        
        task = Task(
            plan_id="p1", name="Test", description="Desc",
            type=TaskType.CODE, goal="Goal", completion_criteria=["Done"]
        )
        task.output_data = {"code": "print('ok')"}
        
        verification = VerificationSummary(
            task_id=task.id,
            checks=[VerificationResult(
                check_type=VerificationType.REQUIREMENT,
                passed=True, score=10.0, details="OK"
            )]
        )
        verification.compute_overall()
        
        correction = await engine.correct(task, verification, {})
        assert correction is None

    @pytest.mark.asyncio
    async def test_correction_engine_minor_failures(self):
        engine = CorrectionEngine(llm_client=None)
        
        task = Task(
            plan_id="p1", name="Test", description="Desc",
            type=TaskType.CODE, goal="Goal", completion_criteria=["Done"],
            max_retries=2
        )
        task.output_data = {"code": "print('ok')"}
        
        verification = VerificationSummary(
            task_id=task.id,
            checks=[VerificationResult(
                check_type=VerificationType.LOGIC,
                passed=False, score=8.0, details="Minor issue"
            )]
        )
        verification.compute_overall()
        
        correction = await engine.correct(task, verification, {})
        assert correction is not None
        assert correction.strategy.value in ["logic_repair", "content_rewrite"]


class TestVerifierExtra:
    @pytest.mark.asyncio
    async def test_verifier_code_syntax_with_imports(self):
        engine = VerificationEngine()
        
        task = Task(
            plan_id="p1", name="Test", description="Desc",
            type=TaskType.CODE, goal="Goal", completion_criteria=["Done"]
        )
        
        output = {"code": "import os\nprint('hello'\n"}
        
        verification = await engine.verify_task(task, output)
        assert verification.overall_passed is False
        syntax_checks = [c for c in verification.checks if c.check_type == VerificationType.CODE_SYNTAX]
        assert len(syntax_checks) > 0
        assert syntax_checks[0].passed is False


class TestPlannerExtra:
    def test_planner_review_plan_warnings(self):
        planner = PlannerEngine(llm_client=None)
        
        plan = Plan(
            id="p1", request="Test", objective="Test",
            success_criteria=[], required_tools=[], required_files=[]
        )
        
        review = asyncio.run(planner.review_plan(plan))
        assert "warnings" in review
        assert len(review["warnings"]) > 0
        
        plan2 = Plan(
            id="p2", request="Test", objective="Test",
            success_criteria=["Done"], required_tools=[], required_files=[]
        )
        
        review2 = asyncio.run(planner.review_plan(plan2))
        assert "warnings" in review2
        assert len(review2["warnings"]) > 0
