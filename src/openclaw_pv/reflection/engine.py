"""Self-Reflection System - Post-execution learning and knowledge capture."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from openclaw_pv.core.logging import get_logger
from openclaw_pv.core.models import Reflection, Task

log = get_logger(__name__)


class ReflectionEngine:
    """Generates post-execution reflections for continuous improvement."""

    def __init__(self, llm_client: Any | None = None):
        self.llm_client = llm_client

    async def reflect(
        self,
        plan_id: str,
        tasks: dict[str, Task],
        quality_scores: list,
        audit_entries: list,
    ) -> Reflection:
        """Generate reflection on completed execution."""
        log.info("reflection.generating", plan_id=plan_id)

        completed = [t for t in tasks.values() if t.status.value == "completed"]
        failed = [t for t in tasks.values() if t.status.value == "failed"]
        corrected = [t for t in tasks.values() if t.corrections]

        # What went well
        went_well = []
        if completed:
            went_well.append(f"Completed {len(completed)} tasks successfully")
        if corrected:
            went_well.append(f"Self-corrected {len(corrected)} tasks")
        if quality_scores:
            avg_quality = sum(s.overall for s in quality_scores) / len(quality_scores)
            if avg_quality >= 8.5:
                went_well.append(f"High quality output (avg: {avg_quality:.1f}/10)")

        # What failed
        what_failed = []
        if failed:
            what_failed.append(f"{len(failed)} tasks failed")
            for t in failed:
                if t.error:
                    what_failed.append(f"  - {t.name}: {t.error[:100]}")
        if corrected:
            for t in corrected:
                what_failed.append(f"  - {t.name} required {len(t.corrections)} correction(s)")

        # Improvements
        improvements = []
        if failed:
            improvements.append("Add more robust error handling for failed task types")
        if corrected:
            improvements.append("Improve initial task planning to reduce correction needs")
        if quality_scores:
            low_dims = []
            for s in quality_scores:
                for dim, score in s.dimensions.items():
                    if score < 7.0:
                        low_dims.append(dim.value)
            if low_dims:
                improvements.append(f"Focus on improving: {', '.join(set(low_dims))}")

        # Lessons learned
        lessons = []
        for t in completed:
            if t.output_data:
                lessons.append(f"{t.type.value}: {t.name} - produced {type(t.output_data).__name__}")
        for t in failed:
            lessons.append(f"AVOID: {t.type.value} - {t.name} failed: {t.error[:80] if t.error else 'unknown'}")

        # Knowledge records (reusable insights)
        knowledge = []
        for t in completed:
            if t.output_data and "code" in str(t.output_data).lower():
                knowledge.append({
                    "type": "pattern",
                    "task_type": t.type.value,
                    "description": f"Successful {t.type.value} pattern for {t.name}",
                    "context": str(t.input_data)[:200],
                })

        reflection = Reflection(
            plan_id=plan_id,
            what_went_well=went_well,
            what_failed=what_failed,
            improvements=improvements,
            lessons_learned=lessons,
            knowledge_records=knowledge,
        )

        log.info("reflection.done", plan_id=plan_id, lessons=len(lessons), knowledge=len(knowledge))
        return reflection