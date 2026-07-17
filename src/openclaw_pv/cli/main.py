"""CLI entry point for OpenClaw Planning + Verification."""

from __future__ import annotations

import typer
from rich.console import Console

app = typer.Typer(
    name="opv",
    help="OpenClaw Planning + Verification System",
    rich_markup_mode="rich",
)
console = Console()


@app.command()
def version() -> None:
    """Show version."""
    from openclaw_pv import __version__
    console.print(f"[bold]opv[/bold] version [green]{__version__}[/green]")


@app.command()
def status() -> None:
    """Show system status."""
    console.print("[bold]OpenClaw Planning + Verification[/bold]")
    console.print("Status: [green]Ready[/green]")


@app.command()
def plan(
    request: str = typer.Argument(..., help="Natural language request to plan"),
    context: str = typer.Option("", "--context", "-c", help="Additional context"),
) -> None:
    """Create an execution plan."""
    console.print(f"[bold]Planning:[/bold] {request}")
    if context:
        console.print(f"[dim]Context: {context}[/dim]")
    console.print("[yellow]Not yet implemented - use via OpenClaw tools[/yellow]")


@app.command()
def execute(
    plan_id: str = typer.Argument(..., help="Plan ID to execute"),
) -> None:
    """Execute a plan."""
    console.print(f"[bold]Executing plan:[/bold] {plan_id}")
    console.print("[yellow]Not yet implemented - use via OpenClaw tools[/yellow]")


@app.command()
def verify(
    task_id: str = typer.Argument(..., help="Task ID to verify"),
) -> None:
    """Verify task output."""
    console.print(f"[bold]Verifying task:[/bold] {task_id}")
    console.print("[yellow]Not yet implemented - use via OpenClaw tools[/yellow]")


@app.command()
def score(
    plan_id: str = typer.Argument(..., help="Plan ID to score"),
) -> None:
    """Show quality scores."""
    console.print(f"[bold]Quality scores for plan:[/bold] {plan_id}")
    console.print("[yellow]Not yet implemented - use via OpenClaw tools[/yellow]")


@app.command()
def audit(
    plan_id: str = typer.Argument(..., help="Plan ID to audit"),
) -> None:
    """Show audit log."""
    console.print(f"[bold]Audit log for plan:[/bold] {plan_id}")
    console.print("[yellow]Not yet implemented - use via OpenClaw tools[/yellow]")


@app.command()
def mcp() -> None:
    """Run MCP server."""
    import asyncio
    from openclaw_pv.mcp.server import run
    asyncio.run(run())


if __name__ == "__main__":
    app()