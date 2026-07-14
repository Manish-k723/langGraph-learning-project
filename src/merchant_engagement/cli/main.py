from __future__ import annotations

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from merchant_engagement.agent import MerchantEngagementService

app = typer.Typer(help="Merchant engagement chatbot lab")
console = Console()


@app.command()
def ask(
    message: str = typer.Argument(..., help="Message to send to the agent"),
    merchant_id: str = typer.Option(..., "--merchant-id", "-m"),
    thread_id: str = typer.Option(..., "--thread-id", "-t"),
) -> None:
    """Send one message and print the response."""
    service = MerchantEngagementService()
    response = service.ask(thread_id=thread_id, merchant_id=merchant_id, message=message)
    console.print(Panel(response["message"] or "(empty response)", title=f"Agent / {thread_id}"))


@app.command()
def chat(
    merchant_id: str = typer.Option(..., "--merchant-id", "-m"),
    thread_id: str = typer.Option(..., "--thread-id", "-t"),
) -> None:
    """Start an interactive terminal chat."""
    service = MerchantEngagementService()
    console.print(
        Panel(
            "Type a merchant message. Use /history, /reset, or /exit.",
            title=f"Merchant Engagement / {merchant_id} / {thread_id}",
        )
    )

    while True:
        user_input = console.input("[bold cyan]merchant> [/bold cyan]").strip()

        if not user_input:
            continue
        if user_input in {"/exit", "exit", "quit"}:
            break
        if user_input == "/history":
            _print_history(service.history(thread_id))
            continue
        if user_input == "/reset":
            service.reset(thread_id)
            console.print("[yellow]Thread reset.[/yellow]")
            continue

        response = service.ask(thread_id=thread_id, merchant_id=merchant_id, message=user_input)
        console.print(Panel(response["message"] or "(empty response)", title="agent"))


@app.command("history")
def history_command(
    thread_id: str = typer.Option(..., "--thread-id", "-t"),
    limit: int = typer.Option(50, "--limit", "-l"),
) -> None:
    """Show stored durable chat history for a thread."""
    service = MerchantEngagementService()
    _print_history(service.history(thread_id, limit=limit))


@app.command()
def reset(thread_id: str = typer.Option(..., "--thread-id", "-t")) -> None:
    """Delete durable and short-term state for a thread."""
    service = MerchantEngagementService()
    service.reset(thread_id)
    console.print(f"[yellow]Reset {thread_id}[/yellow]")


def _print_history(rows: list[dict]) -> None:
    """Render stored thread history as a terminal table."""
    table = Table(title="Thread History")
    table.add_column("Time")
    table.add_column("Role")
    table.add_column("Content")

    for row in rows:
        table.add_row(row.get("created_at", ""), row.get("role", ""), row.get("content", ""))

    console.print(table)


if __name__ == "__main__":
    app()
