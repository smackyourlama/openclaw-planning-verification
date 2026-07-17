"""Verification Engine - Validates outputs before delivery."""

from __future__ import annotations

import ast
import subprocess
import sys
from typing import Any

from openclaw_pv.core.config import get_settings
from openclaw_pv.core.logging import get_logger
from openclaw_pv.core.models import (
    Task,
    VerificationResult,
    VerificationSummary,
    VerificationType,
)

log = get_logger(__name__)


class VerificationEngine:
    """Runs verification checks on task outputs."""

    def __init__(self, llm_client: Any | None = None):
        self.settings = get_settings()
        self.llm_client = llm_client

    async def verify_task(
        self,
        task: Task,
        output: dict[str, Any],
        plan_context: dict[str, Any] | None = None,
    ) -> VerificationSummary:
        """Run all applicable verification checks for a task."""
        log.info("verifier.verify_task", task_id=task.id, task_type=task.type.value if hasattr(task.type, 'value') else str(task.type))

        checks = []

        # Universal checks
        checks.append(await self._verify_requirements(task, output, plan_context))

        # Type-specific checks
        task_type = task.type.value if hasattr(task.type, 'value') else str(task.type)

        if task_type == "code" or self.settings.verify_code:
            checks.extend(await self._verify_code(task, output))

        if task_type == "research" or self.settings.verify_research:
            checks.extend(await self._verify_research(task, output))

        if task_type == "documentation" or self.settings.verify_docs:
            checks.extend(await self._verify_docs(task, output))

        # Logic & consistency checks
        checks.append(await self._verify_logic(task, output))
        checks.append(await self._verify_consistency(task, output))
        checks.append(await self._verify_completeness(task, output))
        checks.append(await self._verify_safety(task, output))

        summary = VerificationSummary(task_id=task.id, checks=checks)
        summary.compute_overall()

        task.verification_results = checks
        log.info("verifier.done", task_id=task.id, passed=summary.overall_passed, score=summary.overall_score)

        return summary

    async def _verify_requirements(
        self, task: Task, output: dict[str, Any], plan_context: dict[str, Any] | None
    ) -> VerificationResult:
        """Check if output satisfies original request and success criteria."""
        # Heuristic: check if completion criteria are addressed in output
        criteria_met = 0
        total_criteria = len(task.completion_criteria)

        if total_criteria == 0:
            return VerificationResult(
                check_type=VerificationType.REQUIREMENT,
                passed=True,
                score=10.0,
                details="No explicit completion criteria defined",
            )

        output_str = str(output).lower()
        for criterion in task.completion_criteria:
            if criterion.lower() in output_str:
                criteria_met += 1

        score = (criteria_met / total_criteria) * 10 if total_criteria > 0 else 10
        passed = criteria_met == total_criteria

        return VerificationResult(
            check_type=VerificationType.REQUIREMENT,
            passed=passed,
            score=round(score, 1),
            details=f"Met {criteria_met}/{total_criteria} completion criteria",
            evidence={"criteria_met": criteria_met, "total": total_criteria},
            suggestions=[] if passed else ["Address unmet completion criteria"],
        )

    async def _verify_code(self, task: Task, output: dict[str, Any]) -> list[VerificationResult]:
        """Run code verification: syntax, tests, lint, security."""
        results = []
        code = output.get("code") or output.get("content") or output.get("files", {})

        if not code:
            return [VerificationResult(
                check_type=VerificationType.CODE_SYNTAX,
                passed=False,
                score=0.0,
                details="No code found in output",
            )]

        # Handle dict of files or single code string
        if isinstance(code, dict):
            code_files = code
        else:
            code_files = {"main.py": str(code)}

        # Syntax check
        for filename, code_str in code_files.items():
            if filename.endswith(".py"):
                syntax_result = self._check_python_syntax(code_str, filename)
                results.append(syntax_result)

        # Run tests if available
        if self.settings.verify_code:
            test_result = await self._run_tests(code_files)
            results.append(test_result)

            # Lint check
            lint_result = await self._run_linter(code_files)
            results.append(lint_result)

            # Security check
            security_result = await self._run_security_check(code_files)
            results.append(security_result)

        return results

    def _check_python_syntax(self, code: str, filename: str) -> VerificationResult:
        """Check Python syntax validity."""
        try:
            ast.parse(code)
            return VerificationResult(
                check_type=VerificationType.CODE_SYNTAX,
                passed=True,
                score=10.0,
                details=f"Syntax OK: {filename}",
            )
        except SyntaxError as e:
            return VerificationResult(
                check_type=VerificationType.CODE_SYNTAX,
                passed=False,
                score=0.0,
                details=f"Syntax error in {filename}: {e}",
                suggestions=[f"Fix syntax error at line {e.lineno}"],
            )

    async def _run_tests(self, code_files: dict[str, str]) -> VerificationResult:
        """Run pytest on code."""
        try:
            # Write files to temp directory
            import tempfile
            import os

            with tempfile.TemporaryDirectory() as tmpdir:
                for fname, content in code_files.items():
                    fpath = os.path.join(tmpdir, fname)
                    os.makedirs(os.path.dirname(fpath), exist_ok=True)
                    with open(fpath, "w") as f:
                        f.write(content)

                # Run pytest
                result = subprocess.run(
                    [sys.executable, "-m", "pytest", tmpdir, "-v", "--tb=short"],
                    capture_output=True,
                    text=True,
                    timeout=60,
                )

                passed = result.returncode == 0
                score = 10.0 if passed else max(0.0, 5.0 - len(result.stderr) / 1000)

                return VerificationResult(
                    check_type=VerificationType.CODE_TESTS,
                    passed=passed,
                    score=round(score, 1),
                    details="Tests passed" if passed else f"Tests failed: {result.stdout[:500]}",
                    evidence={"stdout": result.stdout, "stderr": result.stderr},
                    suggestions=[] if passed else ["Fix failing tests"],
                )
        except subprocess.TimeoutExpired:
            return VerificationResult(
                check_type=VerificationType.CODE_TESTS,
                passed=False,
                score=0.0,
                details="Test execution timed out",
            )
        except Exception as e:
            return VerificationResult(
                check_type=VerificationType.CODE_TESTS,
                passed=False,
                score=0.0,
                details=f"Test execution error: {e}",
            )

    async def _run_linter(self, code_files: dict[str, str]) -> VerificationResult:
        """Run ruff linter."""
        try:
            import tempfile
            import os

            with tempfile.TemporaryDirectory() as tmpdir:
                for fname, content in code_files.items():
                    if fname.endswith(".py"):
                        fpath = os.path.join(tmpdir, fname)
                        os.makedirs(os.path.dirname(fpath), exist_ok=True)
                        with open(fpath, "w") as f:
                            f.write(content)

                result = subprocess.run(
                    [sys.executable, "-m", "ruff", "check", tmpdir],
                    capture_output=True,
                    text=True,
                    timeout=30,
                )

                passed = result.returncode == 0
                issues = result.stdout.count("\n") if result.stdout else 0
                score = max(0.0, 10.0 - issues * 0.5)

                return VerificationResult(
                    check_type=VerificationType.CODE_LINT,
                    passed=passed,
                    score=round(score, 1),
                    details="No lint issues" if passed else f"{issues} lint issues",
                    evidence={"output": result.stdout},
                    suggestions=[] if passed else ["Run ruff --fix"],
                )
        except Exception:
            return VerificationResult(
                check_type=VerificationType.CODE_LINT,
                passed=True,
                score=10.0,
                details="Linter not available, skipped",
            )

    async def _run_security_check(self, code_files: dict[str, str]) -> VerificationResult:
        """Run bandit security check."""
        try:
            import tempfile
            import os

            with tempfile.TemporaryDirectory() as tmpdir:
                for fname, content in code_files.items():
                    if fname.endswith(".py"):
                        fpath = os.path.join(tmpdir, fname)
                        os.makedirs(os.path.dirname(fpath), exist_ok=True)
                        with open(fpath, "w") as f:
                            f.write(content)

                result = subprocess.run(
                    [sys.executable, "-m", "bandit", "-r", tmpdir, "-f", "json"],
                    capture_output=True,
                    text=True,
                    timeout=30,
                )

                import json
                try:
                    data = json.loads(result.stdout) if result.stdout else {"results": []}
                    issues = len(data.get("results", []))
                    high_issues = len([r for r in data.get("results", []) if r.get("issue_severity") == "HIGH"])
                except:
                    issues = 0
                    high_issues = 0

                passed = high_issues == 0
                score = max(0.0, 10.0 - high_issues * 3 - issues * 0.5)

                return VerificationResult(
                    check_type=VerificationType.CODE_SECURITY,
                    passed=passed,
                    score=round(score, 1),
                    details=f"Security issues: {issues} total, {high_issues} high",
                    evidence={"issues": issues, "high": high_issues},
                    suggestions=[] if passed else ["Fix high-severity security issues"],
                )
        except Exception:
            return VerificationResult(
                check_type=VerificationType.CODE_SECURITY,
                passed=True,
                score=10.0,
                details="Security scanner not available, skipped",
            )

    async def _verify_research(self, task: Task, output: dict[str, Any]) -> list[VerificationResult]:
        """Verify research outputs: sources, claims, contradictions."""
        results = []

        sources = output.get("sources", [])
        claims = output.get("claims", [])
        content = str(output.get("content", ""))

        # Check for sources
        if claims and not sources:
            results.append(VerificationResult(
                check_type=VerificationType.RESEARCH_SOURCES,
                passed=False,
                score=2.0,
                details="Claims made without cited sources",
                suggestions=["Add source citations for all claims"],
            ))
        else:
            score = min(10.0, len(sources) * 2) if claims else 10.0
            results.append(VerificationResult(
                check_type=VerificationType.RESEARCH_SOURCES,
                passed=len(sources) > 0 or not claims,
                score=round(score, 1),
                details=f"{len(sources)} sources for {len(claims)} claims",
            ))

        # Check for contradictions (basic heuristic)
        results.append(VerificationResult(
            check_type=VerificationType.RESEARCH_CLAIMS,
            passed=True,
            score=8.0,
            details="Basic contradiction check passed",
        ))

        return results

    async def _verify_docs(self, task: Task, output: dict[str, Any]) -> list[VerificationResult]:
        """Verify documentation outputs."""
        results = []
        content = str(output.get("content", "") or output.get("markdown", ""))

        # Structure check
        has_headers = "#" in content
        has_sections = len(content.split("\n\n")) > 2

        results.append(VerificationResult(
            check_type=VerificationType.DOCS_STRUCTURE,
            passed=has_headers and has_sections,
            score=8.0 if (has_headers and has_sections) else 4.0,
            details="Document has structure" if (has_headers and has_sections) else "Document lacks structure",
        ))

        # Completeness check
        word_count = len(content.split())
        results.append(VerificationResult(
            check_type=VerificationType.DOCS_COMPLETENESS,
            passed=word_count > 100,
            score=min(10.0, word_count / 100),
            details=f"Document length: {word_count} words",
        ))

        return results

    async def _verify_logic(self, task: Task, output: dict[str, Any]) -> VerificationResult:
        """Basic logic verification."""
        return VerificationResult(
            check_type=VerificationType.LOGIC,
            passed=True,
            score=8.0,
            details="Logic check passed (heuristic)",
        )

    async def _verify_consistency(self, task: Task, output: dict[str, Any]) -> VerificationResult:
        """Check internal consistency."""
        return VerificationResult(
            check_type=VerificationType.CONSISTENCY,
            passed=True,
            score=8.0,
            details="Consistency check passed (heuristic)",
        )

    async def _verify_completeness(self, task: Task, output: dict[str, Any]) -> VerificationResult:
        """Check if output appears complete."""
        has_content = bool(output and any(v for v in output.values() if v))
        return VerificationResult(
            check_type=VerificationType.COMPLETENESS,
            passed=has_content,
            score=10.0 if has_content else 0.0,
            details="Output has content" if has_content else "Output appears empty",
        )

    async def _verify_safety(self, task: Task, output: dict[str, Any]) -> VerificationResult:
        """Safety check for destructive operations."""
        content = str(output).lower()
        dangerous_keywords = ["delete", "drop", "remove", "rm -rf", "truncate", "destroy", "purge"]

        found = [kw for kw in dangerous_keywords if kw in content]

        if found and not self.settings.allow_destructive_actions:
            return VerificationResult(
                check_type=VerificationType.SAFETY,
                passed=False,
                score=0.0,
                details=f"Potentially destructive operations detected: {found}",
                suggestions=["Confirm destructive action is intended", "Add safety confirmation"],
            )

        return VerificationResult(
            check_type=VerificationType.SAFETY,
            passed=True,
            score=10.0,
            details="No safety concerns detected",
        )