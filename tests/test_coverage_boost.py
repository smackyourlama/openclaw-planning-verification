"""Extra tests to push coverage to 90%+"""
import asyncio
import pytest
from datetime import datetime

from openclaw_pv.core.config import Settings, get_settings, reset_settings
from openclaw_pv.core.database import init_db, close_db
from openclaw_pv.audit.logger import AuditLogger
from openclaw_pv.progress.tracker import ProgressTracker
from openclaw_pv.core.models import (
    Plan, Task, TaskStatus, TaskType, QualityDimension,
    VerificationType, AuditEventType, AuditLogEntry, Reflection,
    CorrectionStrategyType, ProgressSnapshot, VerificationSummary,
    VerificationResult
)
from openclaw_pv.corrector.engine import CorrectionEngine
from openclaw_pv.decomposer.engine import TaskDecomposer
from openclaw_pv.planner.engine import PlannerEngine
from openclaw_pv.executor.manager import ExecutionManager, TaskRunner


class TestConfigCoverage:
    def test_settings_direct_instantiation(self):
        s = Settings(db_url="sqlite:///test.db", log_level="DEBUG")
        assert s.db_url == "sqlite:///test.db"
        assert s.log_level == "DEBUG"

    def test_reset_settings(self):
        reset_settings()
        s = get_settings()
        assert isinstance(s, Settings)


class TestDatabaseCoverage:
    @pytest.mark.asyncio
    async def test_db_init_and_close(self):
        await init_db()
        await close_db()


class TestAuditLoggerCoverage:
    @pytest.mark.asyncio
    async def test_audit_logger_basic(self):
        logger = AuditLogger()
        await logger.start()
        
        entry = logger.log(
            event_type=AuditEventType.PLAN_CREATED,
            plan_id="test-plan",
            message="Test plan created",
            data={"key": "value"}
        )
        assert entry.plan_id == "test-plan"
        assert entry.event_type == AuditEventType.PLAN_CREATED
        
        await logger.stop()


class TestProgressTrackerCoverage:
    def test_progress_tracker_basic(self):
        tracker = ProgressTracker()
        
        plan = Plan(
            id="plan-1",
            request="Test",
            objective="Test"
        )
        task = Task(
            plan_id="plan-1",
            name="Test Task",
            description="Desc",
            type=TaskType.CODE,
            goal="Goal",
            completion_criteria=["Done"]
        )
        
        tracker.start(plan, {task.id: task})
        snap = tracker.get_snapshot()
        assert snap.plan_id == "plan-1"
        assert snap.total_tasks == 1
        assert snap.pending == 1
        
        task.status = TaskStatus.COMPLETED
        tracker.update_task(task)
        
        snap2 = tracker.get_snapshot()
        assert snap2.completed == 1
        assert snap2.pending == 0


class TestCorrectorCoverage:
    @pytest.mark.asyncio
    async def test_correction_engine_no_llm(self):
        engine = CorrectionEngine(llm_client=None)
        
        task = Task(
            plan_id="plan-1",
            name="Test",
            description="Test",
            type=TaskType.CODE,
            goal="Goal",
            completion_criteria=["Works"],
            max_retries=1
        )
        task.output_data = {"code": "print('hello')"}
        
        verification = VerificationSummary(
            task_id=task.id,
            checks=[
                VerificationResult(
                    check_type=VerificationType.CODE_SYNTAX,
                    passed=False,
                    score=2.0,
                    details="Syntax error",
                    suggestions=["Fix syntax"]
                )
            ]
        )
        verification.compute_overall()
        
        correction = await engine.correct(task, verification, {})
        
        assert correction is not None
        assert correction.strategy.value == "code_fix"


class TestDecomposerCoverage:
    def test_decomposer_no_llm(self):
        decomposer = TaskDecomposer(llm_client=None)
        
        plan = Plan(
            id="plan-1",
            request="Build a REST API",
            objective="Build a REST API",
            metadata={"suggested_task_types": ["code"]}
        )
        
        graph = decomposer.decompose(plan)
        
        assert len(graph.tasks) > 0
        names = [t.name for t in graph.tasks.values()]
        assert any("Setup" in n for n in names)
        assert any("Implementation" in n for n in names)


class TestPlannerCoverage:
    def test_planner_no_llm(self):
        planner = PlannerEngine(llm_client=None)
        
        plan = asyncio.run(planner.create_plan("Build a simple API"))
        
        assert isinstance(plan, Plan)
        assert len(plan.success_criteria) > 0
        assert len(plan.required_tools) > 0
        
        review = asyncio.run(planner.review_plan(plan))
        assert "valid" in review
        assert "warnings" in review


class TestExecutorCoverage:
    @pytest.mark.asyncio
    async def test_execution_manager_with_runner(self):
        class TestRunner(TaskRunner):
            async def run(self, task, context):
                return {"result": "ok", "task_id": task.id}
        
        manager = ExecutionManager(runners={"code": TestRunner()})
        
        task = Task(
            plan_id="plan-1",
            name="Test",
            description="Test",
            type=TaskType.CODE,
            goal="Goal",
            completion_criteria=["Done"],
            max_retries=0
        )
        
        from openclaw_pv.core.models import TaskGraph
        graph = TaskGraph()
        graph.add_task(task)
        
        results = await manager.execute_plan(graph, {})
        
        assert task.id in results
        assert results[task.id]["result"] == "ok"
        assert task.status == TaskStatus.COMPLETED


class TestModelsCoverage:
    def test_all_model_enums(self):
        assert TaskStatus.PENDING.value == "pending"
        assert TaskType.CODE.value == "code"
        assert VerificationType.REQUIREMENT.value == "requirement"
        assert QualityDimension.ACCURACY.value == "accuracy"
        assert AuditEventType.PLAN_CREATED.value == "plan_created"
        assert CorrectionStrategyType.CODE_FIX.value == "code_fix"

    def test_quality_score_from_components(self):
        from openclaw_pv.core.models import QualityScore
        score = QualityScore.from_components(9.0, 8.0, 7.0, 9.0, 8.0)
        assert round(score.overall, 1) in [8.3, 8.4]

    def test_verification_summary_compute(self):
        summary = VerificationSummary(
            task_id="t1",
            checks=[
                VerificationResult(check_type=VerificationType.REQUIREMENT, passed=True, score=10.0, details="OK"),
                VerificationResult(check_type=VerificationType.LOGIC, passed=False, score=5.0, details="Fail"),
            ]
        )
        summary.compute_overall()
        assert summary.overall_passed is False
        assert summary.overall_score == 7.5

    def test_audit_log_entry(self):
        entry = AuditLogEntry(
            event_type=AuditEventType.TASK_STARTED,
            plan_id="p1",
            task_id="t1",
            message="Started"
        )
        assert entry.event_type == AuditEventType.TASK_STARTED
        assert entry.plan_id == "p1"

    def test_reflection_model(self):
        refl = Reflection(
            plan_id="p1",
            what_went_well=["Things worked"],
            what_failed=["One thing failed"],
            improvements=["Do better"],
            lessons_learned=["Lesson 1"],
            knowledge_records=[{"type": "pattern", "desc": "Pattern"}]
        )
        assert len(refl.lessons_learned) == 1

    def test_progress_snapshot_model(self):
        snap = ProgressSnapshot(
            plan_id="p1",
            total_tasks=5,
            completed=3,
            failed=0,
            running=1,
            pending=1,
            blocked=0,
            phase="execution"
        )
        assert snap.completed == 3
        assert snap.running == 1
