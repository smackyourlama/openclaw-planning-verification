"""Quality Scoring Engine - Evaluates execution quality across multiple dimensions."""

from __future__ import annotations

from typing import Any

from openclaw_pv.core.config import get_settings
from openclaw_pv.core.logging import get_logger
from openclaw_pv.core.models import (
    Plan,
    QualityDimension,
    QualityScore,
    Task,
    VerificationSummary,
)

log = get_logger(__name__)


class QualityScorer:
    """Scores execution quality across multiple dimensions."""

    def __init__(self, llm_client: Any | None = None):
        self.settings = get_settings()
        self.llm_client = llm_client
        self.dimension_weights = {
            QualityDimension.ACCURACY: 0.30,
            QualityDimension.COMPLETENESS: 0.25,
            QualityDimension.MAINTAINABILITY: 0.15,
            QualityDimension.SECURITY: 0.20,
            QualityDimension.PERFORMANCE: 0.10,
        }

    async def score_execution(
        self,
        plan: Plan,
        tasks: dict[str, Task],
        verification_results: dict[str, VerificationSummary],
    ) -> QualityScore:
        """Score overall execution quality."""
        log.info("scorer.score_execution", plan_id=plan.id, tasks=len(tasks))

        scores = {}

        # Accuracy: based on verification pass rates
        scores[QualityDimension.ACCURACY] = self._score_accuracy(
            tasks, verification_results
        )

        # Completeness: did we finish all tasks?
        scores[QualityDimension.COMPLETENESS] = self._score_completeness(tasks)

        # Maintainability: code quality, docs, structure
        scores[QualityDimension.MAINTAINABILITY] = await self._score_maintainability(
            plan, tasks
        )

        # Security: safety checks, vulnerability scans
        scores[QualityDimension.SECURITY] = self._score_security(
            tasks, verification_results
        )

        # Performance: execution time, resource usage
        scores[QualityDimension.PERFORMANCE] = self._score_performance(tasks)

        # Build overall score
        quality_score = QualityScore.from_components(
            accuracy=scores[QualityDimension.ACCURACY],
            completeness=scores[QualityDimension.COMPLETENESS],
            maintainability=scores[QualityDimension.MAINTAINABILITY],
            security=scores[QualityDimension.SECURITY],
            performance=scores[QualityDimension.PERFORMANCE],
        )
        quality_score.plan_id = plan.id
        quality_score.threshold = self.settings.quality_threshold
        quality_score.details = {
            "dimension_scores": {k.value: v for k, v in scores.items()},
            "weights": {k.value: v for k, v in self.dimension_weights.items()},
            "task_count": len(tasks),
            "completed_count": sum(1 for t in tasks.values() if t.status.value == "completed"),
        }

        log.info(
            "scorer.done",
            plan_id=plan.id,
            overall=quality_score.overall,
            passed=quality_score.passed_threshold,
        )
        return quality_score

    def _score_accuracy(
        self,
        tasks: dict[str, Task],
        verification_results: dict[str, VerificationSummary],
    ) -> float:
        """Score based on verification pass rates."""
        if not verification_results:
            return 5.0  # Neutral if no verification data

        total_checks = 0
        passed_checks = 0

        for _task_id, summary in verification_results.items():
            for check in summary.checks:
                total_checks += 1
                if check.passed:
                    passed_checks += 1

        if total_checks == 0:
            return 5.0

        pass_rate = passed_checks / total_checks
        return round(pass_rate * 10, 1)

    def _score_completeness(self, tasks: dict[str, Task]) -> float:
        """Score based on task completion rate."""
        if not tasks:
            return 0.0

        completed = sum(1 for t in tasks.values() if t.status.value == "completed")
        failed = sum(1 for t in tasks.values() if t.status.value == "failed")
        total = len(tasks)

        # Penalize failures more than pending
        base_rate = completed / total
        failure_penalty = failed / total * 0.5

        score = max(0, (base_rate - failure_penalty) * 10)
        return round(score, 1)

    async def _score_maintainability(
        self,
        plan: Plan,
        tasks: dict[str, Task],
    ) -> float:
        """Score code/docs maintainability."""
        # Check for documentation tasks
        has_docs = any(t.type.value == "documentation" for t in tasks.values())
        has_tests = any(t.type.value == "testing" for t in tasks.values())

        score = 5.0  # Base
        if has_tests:
            score += 2.0
        if has_docs:
            score += 1.5

        # Check for structure in outputs
        structured_outputs = sum(
            1 for t in tasks.values()
            if t.output_data and isinstance(t.output_data, dict) and len(t.output_data) > 2
        )
        if structured_outputs > 0:
            score += min(1.5, structured_outputs * 0.5)

        return round(min(10.0, score), 1)

    def _score_security(
        self,
        tasks: dict[str, Task],
        verification_results: dict[str, VerificationSummary],
    ) -> float:
        """Score security based on safety checks."""
        # Check for safety verification failures
        safety_failures = 0
        safety_checks = 0

        for summary in verification_results.values():
            for check in summary.checks:
                if check.check_type.value == "safety":
                    safety_checks += 1
                    if not check.passed:
                        safety_failures += 1

        if safety_checks == 0:
            return 7.0  # Default decent score if no explicit safety checks

        pass_rate = (safety_checks - safety_failures) / safety_checks
        return round(pass_rate * 10, 1)

    def _score_performance(self, tasks: dict[str, Task]) -> float:
        """Score based on execution efficiency."""
        # Check for excessive retries
        total_retries = sum(t.retry_count for t in tasks.values())
        total_tasks = len(tasks)

        if total_tasks == 0:
            return 5.0

        avg_retries = total_retries / total_tasks
        # Penalize retries
        score = max(0, 10 - avg_retries * 2)
        return round(score, 1)

    def needs_correction(self, score: QualityScore) -> bool:
        """Check if score triggers correction cycle."""
        return score.overall < self.settings.quality_threshold
