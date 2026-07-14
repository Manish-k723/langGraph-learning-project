from __future__ import annotations

from langchain_core.messages import AIMessage, ToolMessage

from merchant_engagement.agent.service import MerchantEngagementService
from merchant_engagement.config import Settings
from merchant_engagement.memory.redis_store import ShortTermMemory
from merchant_engagement.memory.sqlite_store import SQLiteStore


class FakeLLM:
    """Fake LangChain chat model so tests do not call Ollama or OpenAI."""

    def bind_tools(self, tools: list):
        """
        LangGraph creates tools and the service binds those tools to the LLM.

        Real models like ChatOpenAI/ChatOllama expose bind_tools().
        Our fake model also exposes it so the service can run normally in tests.
        """
        self.tools = tools
        return self

    def invoke(self, messages: list):
        """
        Return a fixed assistant message.

        This makes the test deterministic:
        no network call, no token cost, no random model behavior.
        """
        return AIMessage(content="Hello merchant, this is a test response.")


class FakeTextToolCallLLM:
    """Fake model that mimics local Ollama returning tool JSON as plain text."""

    def bind_tools(self, tools: list):
        """Save tools and return self like a LangChain chat model."""
        self.tools = tools
        return self

    def invoke(self, messages: list):
        """First ask for a tool in text form, then answer after the tool result exists."""
        if any(isinstance(message, ToolMessage) for message in messages):
            return AIMessage(
                content=(
                    "You are Biryani Blues Sector 14, a QSR merchant in "
                    "Sector 14, Gurugram."
                )
            )

        return AIMessage(
            content=(
                'Let me check that.\n\n'
                '{"name": "get_merchant_profile", "arguments": {"merchant_id": "M123"}}'
            )
        )


def make_service(tmp_path, fake_redis):
    """
    Create a real MerchantEngagementService for tests.

    Real parts:
    - SQLiteStore
    - MerchantEngagementService
    - LangGraph flow

    Fake parts:
    - Redis client
    - LLM

    This gives us a fast test that still checks the important production flow.
    """
    db_path = tmp_path / "merchant_engagement.sqlite3"
    settings = Settings(SQLITE_DB_PATH=db_path, LANGSMITH_TRACING=False)

    short_memory = ShortTermMemory("redis://fake")
    short_memory._client = fake_redis

    return MerchantEngagementService(
        settings=settings,
        store=SQLiteStore(db_path),
        short_memory=short_memory,
        llm=FakeLLM(),
    )


def make_service_with_llm(tmp_path, fake_redis, llm):
    """Create a service with a caller-provided fake LLM for routing-specific tests."""
    db_path = tmp_path / "merchant_engagement.sqlite3"
    settings = Settings(SQLITE_DB_PATH=db_path, LANGSMITH_TRACING=False)

    short_memory = ShortTermMemory("redis://fake")
    short_memory._client = fake_redis

    return MerchantEngagementService(
        settings=settings,
        store=SQLiteStore(db_path),
        short_memory=short_memory,
        llm=llm,
    )


def test_service_ask_returns_response_and_persists_history(tmp_path, fake_redis):
    """
    Checks the happy path of one chatbot message.

    It verifies:
    - service returns a response
    - message is not marked duplicate
    - user message is saved in SQLite
    - assistant response is saved in SQLite
    """
    service = make_service(tmp_path, fake_redis)

    result = service.ask("thread-1", "M123", "How is my campaign doing?")

    assert result["thread_id"] == "thread-1"
    assert result["merchant_id"] == "M123"
    assert result["deduped"] is False
    assert result["message"] == "Hello merchant, this is a test response."

    history = service.history("thread-1")

    assert [message["role"] for message in history] == ["user", "assistant"]
    assert history[0]["content"] == "How is my campaign doing?"
    assert history[1]["content"] == "Hello merchant, this is a test response."


def test_service_rejects_duplicate_message_inside_window(tmp_path, fake_redis):
    """
    Checks duplicate-message protection.

    If the same user sends the exact same message again immediately,
    Redis short-term memory should reject it.

    This protects us from:
    - webhook retries
    - user double-send
    - accidental duplicate processing
    """
    service = make_service(tmp_path, fake_redis)

    first = service.ask("thread-1", "M123", "hello")
    second = service.ask("thread-1", "M123", "hello")

    assert first["deduped"] is False
    assert second["deduped"] is True
    assert second["message"] == "Duplicate message ignored for a few seconds."


def test_service_reset_clears_history(tmp_path, fake_redis):
    """
    Checks reset behavior.

    Reset should clear:
    - durable SQLite conversation history
    - short-term Redis state

    This is useful for local testing, debugging, and starting a fresh thread.
    """
    service = make_service(tmp_path, fake_redis)

    service.ask("thread-1", "M123", "hello")
    assert len(service.history("thread-1")) == 2

    service.reset("thread-1")

    assert service.history("thread-1") == []


def test_service_executes_textual_tool_call_from_local_model(tmp_path, fake_redis):
    """Local models that print tool JSON should still execute the intended tool."""
    service = make_service_with_llm(tmp_path, fake_redis, FakeTextToolCallLLM())

    result = service.ask("thread-1", "M123", "who am i?")

    assert "Biryani Blues Sector 14" in result["message"]
    assert "Gurugram" in result["message"]
