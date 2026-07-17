"""Correction Engine - Fixes failed tasks and re-verifies."""

from __future__ import annotations

import json
from typing import Any

from openclaw_pv.core.config import get_settings
from openclaw_pv.core.logging import get_logger
from openclaw_pv.core.models import (
    Correction,
    CorrectionStrategyType,
    Task,
    VerificationResult,
    VerificationSummary,
    VerificationType,
)

log = get_logger(__name__)


class CorrectionEngine:
    """Applies corrections to failed tasks based on verification failures."""

    def __init__(self, llm_client: Any | None = None):
        self.settings = get_settings()
        self.llm_client = llm_client
        self.max_retries = self.settings.max_retries

    async def correct(
        self,
        task: Task,
        verification: VerificationSummary,
        context: dict[str, Any] | None = None,
    ) -> Correction | None:
        """Analyze failure and apply correction."""
        if not verification.checks:
            return None

        # Find critical failures
        critical_failures = [
            c for c in verification.checks
            if not c.passed and c.score < 5.0
        ]

        if not critical_failures:
            # Only minor issues, try generic fix
            critical_failures = [c for c in verification.checks if not c.passed]

        if not critical_failures:
            return None

        log.info("corrector.analyzing", task_id=task.id, failures=len(critical_failures))

        # Determine correction strategy
        strategy = self._determine_strategy(critical_failures, task)

        # Apply correction
        correction = await self._apply_strategy(
            task, critical_failures, strategy, context or {}
        )

        if correction:
            task.corrections.append(correction)

        return correction

    def _determine_strategy(
        self,
        failures: list[VerificationResult],
        task: Task,
    ) -> CorrectionStrategyType:
        """Determine best correction strategy based on failure types."""
        check_types = {c.check_type for c in failures}

        # Code-related failures
        if any(ct in check_types for ct in [
            VerificationType.CODE_SYNTAX,
            VerificationType.CODE_TESTS,
            VerificationType.CODE_LINT,
            VerificationType.CODE_SECURITY,
        ]):
            if VerificationType.CODE_SYNTAX in check_types:
                return CorrectionStrategyType.CODE_FIX
            return CorrectionStrategyType.LOGIC_REPAIR

        # Missing content
        if VerificationType.COMPLETENESS in check_types:
            return CorrectionStrategyType.ADD_MISSING

        # Logic/consistency issues
        if VerificationType.LOGIC in check_types or VerificationType.CONSISTENCY in check_types:
            return CorrectionStrategyType.LOGIC_REPAIR

        # Invalid content
        if VerificationType.SAFETY in check_types:
            return CorrectionStrategyType.REMOVE_INVALID

        # Structure issues
        if VerificationType.REQUIREMENT in check_types:
            return CorrectionStrategyType.RESTRUCTURE

        return CorrectionStrategyType.CONTENT_REWRITE

    async def _apply_strategy(
        self,
        task: Task,
        failures: list[VerificationResult],
        strategy: CorrectionStrategyType,
        context: dict[str, Any],
    ) -> Correction:
        """Apply a specific correction strategy."""
        correction = Correction(
            task_id=task.id,
            strategy=strategy,
            description=f"Auto-correction for {len(failures)} verification failures",
        )

        if self.llm_client:
            correction = await self._llm_correct(task, failures, strategy, correction, context)
        else:
            correction = self._heuristic_correct(task, failures, strategy, correction)

        return correction

    def _heuristic_correct(
        self,
        task: Task,
        failures: list[VerificationResult],
        strategy: CorrectionStrategyType,
        correction: Correction,
    ) -> Correction:
        """Heuristic-based correction when LLM unavailable."""
        changes = {}

        for failure in failures:
            if failure.check_type == VerificationType.CODE_SYNTAX:
                # Fix common syntax issues
                changes["fix_syntax"] = failure.suggestions
            elif failure.check_type == VerificationType.CODE_TESTS:
                changes["fix_tests"] = failure.suggestions
            elif failure.check_type == VerificationType.CODE_LINT:
                changes["run_linter_fix"] = True
            elif failure.check_type == VerificationType.COMPLETENESS:
                changes["add_missing"] = failure.suggestions
            elif failure.check_type == VerificationType.REQUIREMENT:
                changes["address_criteria"] = failure.suggestions

        correction.changes = changes
        correction.applied = True
        return correction

    async def _llm_correct(
        self,
        task: Task,
        failures: list[VerificationResult],
        strategy: CorrectionStrategyType,
        correction: Correction,
        context: dict[str, Any],
    ) -> Correction:
        """Use LLM to generate corrections (placeholder)."""
        # TODO: Implement actual LLM-based correction
        return self._heuristic_correct(task, failures, strategy, correction)

    async def reverify(
        self,
        task: Task,
        verification_engine: Any,
        context: dict[str, Any] | None = None,
    ) -> VerificationSummary:
        """Re-verify task after correction."""
        if not task.output_data:
            return VerificationSummary(
                task_id=task.id,
                overall_passed=False,
                overall_score=0.0,
                critical_failures=["No output to verify"],
            )

        return await verification_engine.verify_task(task, task.output_data, context)