"""CLI entry point for OpenClaw Planning + Verification."""

from __future__ import annotations

import asyncio

import typer
from rich.console import Console
from rich.table import Table

app = typer.Typer(
    name="pvs",
    help="OpenClaw Planning + Verification System",
    rich_markup_mode="rich",
    no_args_is_help=True,
)
console = Console()


@app.command()
def version() -> None:
    """Show version."""
    from openclaw_pv import __version__

    console.print(f"[bold]pvs[/bold] version [green]{__version__}[/green]")


@app.command()
def status() -> None:
    """Show system status."""
    from openclaw_pv import __version__
    from openclaw_pv.core.config import get_settings

    s = get_settings()
    console.print("[bold]OpenClaw Planning + Verification[/bold]")
    console.print(f"Version: [green]{__version__}[/green]")
    console.print(f"Quality threshold: {s.quality_threshold}")
    console.print(f"Max retries: {s.max_retries}")


@app.command()
def plan(
    request: str = typer.Argument(..., help="Natural language request to plan"),
    show_tasks: bool = typer.Option(True, "--tasks/--no-tasks", help="Also decompose into tasks"),
) -> None:
    """Create an execution plan (and optionally decompose it into tasks)."""
    from openclaw_pv.decomposer.engine import TaskDecomposer
    from openclaw_pv.planner.engine import PlannerEngine

    async def _run() -> None:
        plan = await PlannerEngine().create_plan(request)
        console.print(f"\n[bold]Objective:[/bold] {plan.objective}")
        _bullets("Constraints", plan.constraints)
        _bullets("Risks", plan.risks)
        _bullets("Required tools", plan.required_tools)
        _bullets("Success criteria", plan.success_criteria)
        if show_tasks:
            graph = TaskDecomposer().decompose(plan)
            table = Table(title=f"Task Breakdown ({len(graph.tasks)} tasks)")
            table.add_column("#", justify="right")
            table.add_column("Task")
            table.add_column("Type")
            table.add_column("Depends on", justify="right")
            for i, t in enumerate(graph.tasks.values(), 1):
                table.add_row(str(i), t.name, t.type.value, str(len(t.dependencies)))
            console.print(table)

    asyncio.run(_run())


@app.command()
def run(
    request: str = typer.Argument(..., help="Natural language request to plan, execute and verify"),
) -> None:
    """Run the full plan → execute → verify → score loop with a dry-run executor."""
    from openclaw_pv.decomposer.engine import TaskDecomposer
    from openclaw_pv.executor.manager import ExecutionManager, TaskRunner
    from openclaw_pv.planner.engine import PlannerEngine
    from openclaw_pv.scoring.engine import QualityScorer
    from openclaw_pv.verifier.engine import VerificationEngine

    class DryRunner(TaskRunner):
        async def run(self, task, context):  # type: ignore[no-untyped-def]
            return {
                "status": "ok",
                "output": f"[dry-run] {task.name}: {task.goal}",
                "artifacts": [],
            }

    async def _run() -> None:
        plan = await PlannerEngine().create_plan(request)
        graph = TaskDecomposer().decompose(plan)
        console.print(f"[bold]Plan created:[/bold] {len(graph.tasks)} tasks")

        mgr = ExecutionManager(runners={"default": DryRunner()})
        results = await mgr.execute_plan(graph, context={})
        console.print(f"[bold]Executed:[/bold] {len(results)}/{len(graph.tasks)}")

        ver = VerificationEngine()
        verifs = {}
        for tid, task in graph.tasks.items():
            verifs[tid] = await ver.verify_task(task, results.get(tid, {}), plan)
        passed = sum(1 for v in verifs.values() if v.overall_passed)
        console.print(f"[bold]Verification:[/bold] {passed}/{len(verifs)} tasks passed")

        score = await QualityScorer().score_execution(plan, graph.tasks, verifs)
        table = Table(title="Quality Score")
        table.add_column("Dimension")
        table.add_column("Score", justify="right")
        for dim, val in score.dimensions.items():
            table.add_row(dim.value, f"{val:.1f}")
        table.add_row("[bold]Overall[/bold]", f"[bold]{score.overall:.1f}[/bold]")
        console.print(table)
        verdict = "[green]PASS[/green]" if score.passed_threshold else "[red]BELOW THRESHOLD[/red]"
        console.print(f"Status: {verdict} (threshold {score.threshold})")

    asyncio.run(_run())


@app.command()
def mcp() -> None:
    """Run the MCP server (stdio)."""
    from openclaw_pv.mcp.server import run as run_mcp

    run_mcp()


def _bullets(title: str, items: list[str]) -> None:
    if not items:
        return
    console.print(f"[bold]{title}:[/bold]")
    for it in items:
        console.print(f"  • {it}")


if __name__ == "__main__":
    app()
