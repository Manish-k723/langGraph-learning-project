from __future__ import annotations

from fastapi.testclient import TestClient

from merchant_engagement.api.main import app, get_service


class FakeService:
    """Small service double used to test FastAPI routing without running the agent."""

    def __init__(self):
        """Keep enough in-memory state to test chat, history, reset, and health."""
        self.short_memory = FakeShortMemory()
        self.messages: dict[str, list[dict]] = {}

    def ask(self, thread_id: str, merchant_id: str, message: str) -> dict:
        """Pretend to process one chat message and store a minimal history."""
        self.messages.setdefault(thread_id, []).extend(
            [
                {"role": "user", "content": message},
                {"role": "assistant", "content": "API test response"},
            ]
        )
        return {
            "thread_id": thread_id,
            "merchant_id": merchant_id,
            "run_id": "run-api-test",
            "message": "API test response",
            "deduped": False,
        }

    def history(self, thread_id: str, limit: int = 50) -> list[dict]:
        """Return stored fake history, honoring the API limit argument."""
        return self.messages.get(thread_id, [])[-limit:]

    def reset(self, thread_id: str) -> None:
        """Delete stored fake history for one thread."""
        self.messages.pop(thread_id, None)


class FakeShortMemory:
    """Tiny Redis-like health dependency for the fake API service."""

    def available(self) -> bool:
        """Report Redis as available for health-check assertions."""
        return True


def test_health_returns_runtime_summary():
    """GET /health should return basic runtime information."""
    fake_service = FakeService()
    app.dependency_overrides[get_service] = lambda: fake_service

    try:
        client = TestClient(app)
        response = client.get("/health")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["redis_available"] is True


def test_chat_returns_response_and_history_endpoint_reads_it():
    """POST /chat should call the service, and history should expose stored messages."""
    fake_service = FakeService()
    app.dependency_overrides[get_service] = lambda: fake_service

    try:
        client = TestClient(app)
        chat_response = client.post(
            "/chat",
            json={
                "thread_id": "thread-1",
                "merchant_id": "M123",
                "message": "How is my campaign?",
            },
        )
        history_response = client.get("/threads/thread-1/history")
    finally:
        app.dependency_overrides.clear()

    assert chat_response.status_code == 200
    assert chat_response.json()["message"] == "API test response"
    assert chat_response.json()["run_id"] == "run-api-test"

    history = history_response.json()["messages"]
    assert [message["role"] for message in history] == ["user", "assistant"]
    assert history[0]["content"] == "How is my campaign?"


def test_reset_endpoint_deletes_thread_history():
    """DELETE /threads/{thread_id} should call service.reset for that thread."""
    fake_service = FakeService()
    fake_service.ask("thread-1", "M123", "hello")
    app.dependency_overrides[get_service] = lambda: fake_service

    try:
        client = TestClient(app)
        reset_response = client.delete("/threads/thread-1")
        history_response = client.get("/threads/thread-1/history")
    finally:
        app.dependency_overrides.clear()

    assert reset_response.status_code == 200
    assert reset_response.json() == {"thread_id": "thread-1", "status": "reset"}
    assert history_response.json()["messages"] == []
