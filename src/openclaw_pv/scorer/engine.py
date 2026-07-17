"""Quality Scoring Engine - Multi-dimensional quality assessment."""

from __future__ import annotations

from typing import Any

from openclaw_pv.core.config import get_settings
from openclaw_pv.core.logging import get_logger
from openclaw_pv.core.models import QualityDimension, QualityScore, Task, VerificationSummary

log = get_logger(__name__)


class QualityScorer:
    """Computes quality scores across multiple dimensions."""

    def __init__(self):
        self.settings = get_settings()

    def score(
        self,
        task: Task,
        verification: VerificationSummary,
        output: dict[str, Any] | None = None,
    ) -> QualityScore:
        """Compute quality scores for a completed task."""
        log.info("scorer.scoring", task_id=task.id)

        # Base scores from verification
        base_accuracy = verification.overall_score
        base_completeness = self._score_completeness(task, verification, output)
        base_maintainability = self._score_maintainability(task, output)
        base_security = self._score_security(verification, output)
        base_performance = self._score_performance(output)

        scores = QualityScore(
            plan_id=task.plan_id,
            dimensions={
                QualityDimension.ACCURACY: base_accuracy,
                QualityDimension.COMPLETENESS: base_completeness,
                QualityDimension.MAINTAINABILITY: base_maintainability,
                QualityDimension.SECURITY: base_security,
                QualityDimension.PERFORMANCE: base_performance,
            },
            threshold=self.settings.quality_threshold,
        )

        scores.compute_overall()
        log.info("scorer.done", task_id=task.id, overall=scores.overall, passed=scores.passed_threshold)
        return scores

    def _score_completeness(
        self,
        task: Task,
        verification: VerificationSummary,
        output: dict[str, Any] | None,
    ) -> float:
        """Score based on completion criteria and output coverage."""
        score = verification.overall_score

        # Boost for meeting completion criteria
        if task.completion_criteria:
            met = sum(
                1 for c in task.completion_criteria
                if output and c.lower() in str(output).lower()
            )
            ratio = met / len(task.completion_criteria)
            score = max(score, ratio * 10)

        return round(min(10.0, score), 1)

    def _score_maintainability(
        self,
        task: Task,
        output: dict[str, Any] | None,
    ) -> float:
        """Score code/documentation maintainability."""
        if not output:
            return 5.0

        score = 7.0  # Base

        # Check for documentation
        if output.get("documentation") or output.get("docstrings"):
            score += 1.0

        # Check for modular structure
        if isinstance(output.get("code"), dict) and len(output["code"]) > 1:
            score += 1.0

        # Check for tests
        if output.get("tests") or output.get("test_files"):
            score += 1.0

        return round(min(10.0, score), 1)

    def _score_security(
        self,
        verification: VerificationSummary,
        output: dict[str, Any] | None,
    ) -> float:
        """Score security posture."""
        # Find security verification check
        for check in verification.checks:
            if check.check_type.value == "code_security":
                return check.score

        # Default based on other checks
        if verification.overall_passed:
            return 8.0
        return 6.0

    def _score_performance(self, output: dict[str, Any] | None) -> float:
        """Score performance considerations."""
        if not output:
            return 5.0

        score = 7.0

        # Check for performance-related content
        output_str = str(output).lower()
        if any(k in output_str for k in ["async", "cache", "index", "optimize", "pool"]):
            score += 1.0

        if "performance" in output_str or "benchmark" in output_str:
            score += 1.0

        return round(min(10.0, score), 1)

    def aggregate_plan_score(self, task_scores: list[QualityScore]) -> QualityScore:
        """Aggregate scores across all tasks in a plan."""
        if not task_scores:
            return QualityScore(
                plan_id="",
                overall=0.0,
                passed_threshold=False,
                threshold=self.settings.quality_threshold,
            )

        dims = {dim: [] for dim in QualityDimension}
        for s in task_scores:
            for dim, val in s.dimensions.items():
                dims[dim].append(val)

        agg = QualityScore(
            plan_id=task_scores[0].plan_id,
            dimensions={
                dim: round(sum(vals) / len(vals), 1) if vals else 5.0
                for dim, vals in dims.items()
            },
            threshold=self.settings.quality_threshold,
        )
        agg.compute_overall()
        return agg