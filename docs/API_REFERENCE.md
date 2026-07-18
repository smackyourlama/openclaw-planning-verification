# API Reference

PVS exposes its capabilities three ways: **MCP tools** (for OpenClaw agents), a **CLI**, and a **Python API**.

## MCP tools

Registered via `openclaw mcp add planning-verification --command pvs-mcp`. Eight tools map to the six subsystems from the spec.

| Tool | Maps to | Input | Returns |
|---|---|---|---|
| `planning_create_plan` | `planning.create_plan()` | `{request, context?}` | Plan: objective, constraints, dependencies, risks, required_tools/files, success_criteria, `plan_id` |
| `planning_review_plan` | `planning.review_plan()` | `{plan_id}` | `{valid, issues[], warnings[], score}` |
| `execution_run_task` | `execution.run_task()` | `{plan_id, task_id?}` | Task result(s) + status transitions |
| `verification_verify_output` | `verification.verify_output()` | `{plan_id, task_id}` | `{passed, score, checks[]}` |
| `verification_generate_score` | `verification.generate_score()` | `{plan_id}` | `{overall, passed_threshold, threshold, dimensions{}}` |
| `correction_retry_task` | `correction.retry_task()` | `{plan_id, task_id}` | Correction applied + re-verification |
| `audit_store_log` | `audit.store_log()` | `{plan_id, event_type, message?, data?}` | Audit entry id |
| `progress_status` | `progress.status()` | `{plan_id}` | Progress snapshot (counts, phase, ETA) |

### Recommended agent flow

```
planning_create_plan(request)         → plan_id, task breakdown
planning_review_plan(plan_id)         → surface gaps before running
execution_run_task(plan_id)           → run tasks in dependency order
verification_verify_output(plan_id, task_id)  → per-task checks
verification_generate_score(plan_id)  → 5-dimension quality score
correction_retry_task(plan_id, task_id)       → if score < threshold
progress_status(plan_id)              → report to user
```

## CLI

```bash
pvs version                 # version
pvs status                  # threshold + retry config
pvs plan "<request>"        # create a plan and show the task breakdown
pvs run "<request>"         # full plan → execute → verify → score (dry-run executor)
pvs mcp                     # run the MCP stdio server
```

`pvs run` uses a built-in dry-run executor so you can inspect the whole loop without wiring real task runners.

## Python API

```python
from openclaw_pv.planner.engine import PlannerEngine
from openclaw_pv.decomposer.engine import TaskDecomposer
from openclaw_pv.executor.manager import ExecutionManager, TaskRunner
from openclaw_pv.verifier.engine import VerificationEngine
from openclaw_pv.scoring.engine import QualityScorer
from openclaw_pv.corrector.engine import CorrectionEngine
from openclaw_pv.reflection.engine import ReflectionEngine

plan  = await PlannerEngine().create_plan("Build a REST API with tests")
graph = TaskDecomposer().decompose(plan)

class MyRunner(TaskRunner):
    async def run(self, task, context):
        ...  # execute the task, return {"status": "ok", "output": ..., "artifacts": [...]}

results = await ExecutionManager(runners={"default": MyRunner()}).execute_plan(graph)

ver = VerificationEngine()
verifs = {tid: await ver.verify_task(t, results.get(tid, {}), plan)
          for tid, t in graph.tasks.items()}

score = await QualityScorer().score_execution(plan, graph.tasks, verifs)
if not score.passed_threshold:
    for tid, summary in verifs.items():
        if not summary.overall_passed:
            await CorrectionEngine().correct(graph.tasks[tid], summary)
```

### Key types (`openclaw_pv.core.models`)

- `ExecutionPlan` (alias `Plan`) — objective, constraints, dependencies, risks, required_tools/files, success_criteria.
- `Task` — name, description, type, goal, completion_criteria, dependencies, status, retry_count. `can_run(completed_ids)` gates on dependencies.
- `TaskGraph` — `{plan_id, tasks{}}`; `topological_order()` (raises on cycles).
- `VerificationResult` / `VerificationSummary` — per-check and aggregated (`compute_overall()`).
- `QualityScore` — `from_components(accuracy, completeness, maintainability, security, performance)`; weighted `compute_overall()`; `passed_threshold`.
- `ProgressSnapshot`, `Reflection`, `AuditLogEntry`.

### Quality scoring weights

`overall = 0.30·accuracy + 0.25·completeness + 0.15·maintainability + 0.20·security + 0.10·performance`. Default threshold **8.5**; below it, trigger the correction loop (default 3 retries).
