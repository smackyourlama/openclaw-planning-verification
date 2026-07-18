"""Task Decomposer - Breaks plans into executable task graphs."""

from __future__ import annotations

from typing import Any

from openclaw_pv.core.logging import get_logger
from openclaw_pv.core.models import Plan, Task, TaskGraph, TaskType

log = get_logger(__name__)

DECOMPOSITION_PROMPTS = {
    TaskType.CODE: """Break this coding task into atomic subtasks.
Each task must:
1. Have a clear, specific goal
2. Be independently executable
3. Define completion criteria

Example breakdown for "Create REST API":
- Design API specification (OpenAPI)
- Set up project structure
- Create database models
- Implement authentication
- Implement CRUD endpoints
- Add validation
- Write unit tests
- Write integration tests
- Create documentation

Output JSON array of tasks with: name, description, goal, completion_criteria, dependencies (task names), type.""",
    TaskType.RESEARCH: """Break this research task into focused subtasks.
Each task must:
1. Have a specific research question
2. Be independently verifiable
3. Define what sources/evidence are needed

Example breakdown for "Research competitor pricing":
- Define comparison criteria
- Identify top 10 competitors
- Collect pricing data for each
- Analyze pricing models
- Create comparison matrix
- Document sources""",
    TaskType.DOCUMENTATION: """Break this documentation task into sections.
Each task must:
1. Cover one logical section
2. Be independently reviewable
3. Define what content is needed""",
    TaskType.ANALYSIS: """Break this analysis into analytical steps.
Each task must:
1. Address one aspect of the analysis
2. Produce a concrete finding
3. Define validation criteria""",
    TaskType.AUTOMATION: """Break this automation into implementation steps.
Each task must:
1. Implement one workflow component
2. Be independently testable
3. Define success criteria""",
    TaskType.SECURITY: """Break this security task into audit steps.
Each task must:
1. Test one vulnerability class
2. Produce evidence
3. Define pass/fail criteria""",
    TaskType.TESTING: """Break this testing task into test suites.
Each task must:
1. Cover one functional area
2. Be independently runnable
3. Define coverage targets""",
    TaskType.DEPLOYMENT: """Break this deployment into pipeline stages.
Each task must:
1. Represent one deployment phase
2. Be independently verifiable
3. Define rollback criteria""",
    TaskType.GENERAL: """Break this task into logical subtasks.
Each task must:
1. Have a clear goal
2. Be independently executable
3. Define completion criteria""",
}


class TaskDecomposer:
    """Decomposes plans into executable task graphs."""

    def __init__(self, llm_client: Any | None = None):
        self.llm_client = llm_client

    def decompose(self, plan: Plan) -> TaskGraph:
        """Decompose a plan into a task graph."""
        log.info("decomposer.decompose", plan_id=plan.id)

        task_types = plan.metadata.get("suggested_task_types", [TaskType.GENERAL.value])
        primary_type = TaskType(task_types[0]) if task_types else TaskType.GENERAL

        if self.llm_client:
            tasks_data = self._llm_decompose(plan, primary_type)
        else:
            tasks_data = self._heuristic_decompose(plan, primary_type)

        graph = TaskGraph(plan_id=plan.id)
        task_id_map = {}

        for _i, task_data in enumerate(tasks_data):
            task = Task(
                plan_id=plan.id,
                name=task_data["name"],
                description=task_data["description"],
                type=TaskType(task_data.get("type", primary_type.value)),
                goal=task_data["goal"],
                completion_criteria=task_data.get("completion_criteria", []),
                dependencies=[task_id_map[d] for d in task_data.get("dependencies", []) if d in task_id_map],
                metadata=task_data.get("metadata", {}),
            )
            graph.add_task(task)
            task_id_map[task_data["name"]] = task.id

        log.info("decomposer.done", plan_id=plan.id, tasks=len(graph.tasks))
        return graph

    def _heuristic_decompose(self, plan: Plan, primary_type: TaskType) -> list[dict[str, Any]]:
        """Heuristic-based decomposition when LLM unavailable."""
        base_tasks = []

        # Common phases for most tasks
        if primary_type in (TaskType.CODE, TaskType.AUTOMATION, TaskType.DEPLOYMENT):
            base_tasks.extend([
                {
                    "name": "Setup & Planning",
                    "description": "Set up environment, review requirements, create detailed spec",
                    "goal": "Ready to implement with clear specification",
                    "completion_criteria": ["Environment ready", "Spec documented", "Dependencies identified"],
                    "dependencies": [],
                    "type": primary_type.value,
                },
                {
                    "name": "Implementation",
                    "description": "Implement core functionality",
                    "goal": "Working implementation meeting requirements",
                    "completion_criteria": ["Code compiles", "Core features work", "Follows patterns"],
                    "dependencies": ["Setup & Planning"],
                    "type": primary_type.value,
                },
                {
                    "name": "Testing",
                    "description": "Write and run tests",
                    "goal": "All tests pass with adequate coverage",
                    "completion_criteria": ["Unit tests pass", "Integration tests pass", "Coverage > 80%"],
                    "dependencies": ["Implementation"],
                    "type": TaskType.TESTING.value,
                },
                {
                    "name": "Documentation",
                    "description": "Update documentation",
                    "goal": "Documentation reflects implementation",
                    "completion_criteria": ["README updated", "API docs current", "Examples work"],
                    "dependencies": ["Testing"],
                    "type": TaskType.DOCUMENTATION.value,
                },
            ])
        elif primary_type == TaskType.RESEARCH:
            base_tasks.extend([
                {
                    "name": "Define Scope",
                    "description": "Define research questions and criteria",
                    "goal": "Clear research scope and evaluation criteria",
                    "completion_criteria": ["Questions listed", "Criteria defined", "Sources identified"],
                    "dependencies": [],
                    "type": TaskType.RESEARCH.value,
                },
                {
                    "name": "Collect Data",
                    "description": "Gather information from sources",
                    "goal": "Comprehensive data collection with sources",
                    "completion_criteria": ["Sources documented", "Data organized", "Gaps identified"],
                    "dependencies": ["Define Scope"],
                    "type": TaskType.RESEARCH.value,
                },
                {
                    "name": "Analyze & Synthesize",
                    "description": "Analyze findings and draw conclusions",
                    "goal": "Evidence-based conclusions with citations",
                    "completion_criteria": ["Analysis complete", "Conclusions supported", "Limitations noted"],
                    "dependencies": ["Collect Data"],
                    "type": TaskType.ANALYSIS.value,
                },
                {
                    "name": "Report Findings",
                    "description": "Create final research report",
                    "goal": "Clear, actionable research deliverable",
                    "completion_criteria": ["Report structured", "Sources cited", "Recommendations clear"],
                    "dependencies": ["Analyze & Synthesize"],
                    "type": TaskType.DOCUMENTATION.value,
                },
            ])
        elif primary_type == TaskType.DOCUMENTATION:
            base_tasks.extend([
                {
                    "name": "Audit Existing Docs",
                    "description": "Review current documentation for gaps",
                    "goal": "Complete inventory of docs state",
                    "completion_criteria": ["Gaps identified", "Outdated content listed", "Structure reviewed"],
                    "dependencies": [],
                    "type": TaskType.ANALYSIS.value,
                },
                {
                    "name": "Write Content",
                    "description": "Create new documentation content",
                    "goal": "Complete, accurate documentation",
                    "completion_criteria": ["All sections written", "Examples tested", "Cross-references valid"],
                    "dependencies": ["Audit Existing Docs"],
                    "type": TaskType.DOCUMENTATION.value,
                },
                {
                    "name": "Review & Publish",
                    "description": "Review and publish documentation",
                    "goal": "Published docs meeting quality standards",
                    "completion_criteria": ["Peer reviewed", "Style checked", "Published"],
                    "dependencies": ["Write Content"],
                    "type": TaskType.DOCUMENTATION.value,
                },
            ])
        else:
            # Generic decomposition
            base_tasks.extend([
                {
                    "name": "Analyze Requirements",
                    "description": "Understand and document requirements",
                    "goal": "Clear requirements specification",
                    "completion_criteria": ["Requirements documented", "Acceptance criteria defined"],
                    "dependencies": [],
                    "type": TaskType.ANALYSIS.value,
                },
                {
                    "name": "Execute Work",
                    "description": "Perform the main work",
                    "goal": "Deliverable completed",
                    "completion_criteria": ["Work complete", "Requirements met"],
                    "dependencies": ["Analyze Requirements"],
                    "type": primary_type.value,
                },
                {
                    "name": "Validate & Review",
                    "description": "Verify work meets requirements",
                    "goal": "Validated deliverable",
                    "completion_criteria": ["All criteria met", "No critical issues"],
                    "dependencies": ["Execute Work"],
                    "type": TaskType.TESTING.value,
                },
            ])

        # Add any plan-specific tasks from success criteria
        for i, criterion in enumerate(plan.success_criteria):
            if i >= 3:  # Limit additional tasks
                break
            base_tasks.append({
                "name": f"Verify: {criterion[:50]}",
                "description": f"Verify success criterion: {criterion}",
                "goal": f"Confirm {criterion} is satisfied",
                "completion_criteria": [f"{criterion} verified"],
                "dependencies": ["Execute Work"] if "Execute Work" in [t["name"] for t in base_tasks] else [],
                "type": TaskType.TESTING.value,
            })

        return base_tasks

    def _llm_decompose(self, plan: Plan, primary_type: TaskType) -> list[dict[str, Any]]:
        """Use LLM for decomposition (placeholder)."""
        # TODO: Implement actual LLM call
        return self._heuristic_decompose(plan, primary_type)
