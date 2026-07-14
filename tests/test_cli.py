from __future__ import annotations

from typer.testing import CliRunner

from merchant_engagement.cli import main


class FakeService:
    """Small service double used to test CLI command wiring."""

    def __init__(self):
        """Store reset calls so tests can assert command behavior."""
        self.reset_threads: list[str] = []

    def ask(self, thread_id: str, merchant_id: str, message: str) -> dict:
        """Pretend to process one terminal message."""
        return {
            "thread_id": thread_id,
            "merchant_id": merchant_id,
            "message": f"CLI response to: {message}",
            "deduped": False,
        }

    def history(self, thread_id: str, limit: int = 50) -> list[dict]:
        """Return fake history rows for table rendering."""
        return [
            {
                "created_at": "2026-01-01T00:00:00Z",
                "role": "user",
                "content": f"history for {thread_id} limit {limit}",
            }
        ]

    def reset(self, thread_id: str) -> None:
        """Record reset requests made by the CLI."""
        self.reset_threads.append(thread_id)


def test_cli_ask_prints_agent_response(monkeypatch):
    """merchant-chat ask should call the service and print the response panel."""
    monkeypatch.setattr(main, "MerchantEngagementService", FakeService)
    runner = CliRunner()

    result = runner.invoke(
        main.app,
        ["ask", "hello", "--merchant-id", "M123", "--thread-id", "thread-1"],
    )

    assert result.exit_code == 0
    assert "CLI response to: hello" in result.stdout


def test_cli_history_prints_thread_history(monkeypatch):
    """merchant-chat history should render stored rows in the terminal table."""
    monkeypatch.setattr(main, "MerchantEngagementService", FakeService)
    runner = CliRunner()

    result = runner.invoke(main.app, ["history", "--thread-id", "thread-1", "--limit", "5"])

    assert result.exit_code == 0
    assert "Thread History" in result.stdout
    assert "history for thread-1 limit 5" in result.stdout


def test_cli_reset_prints_confirmation(monkeypatch):
    """merchant-chat reset should call reset and print a confirmation."""
    monkeypatch.setattr(main, "MerchantEngagementService", FakeService)
    runner = CliRunner()

    result = runner.invoke(main.app, ["reset", "--thread-id", "thread-1"])

    assert result.exit_code == 0
    assert "Reset thread-1" in result.stdout
