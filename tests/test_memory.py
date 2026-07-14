from __future__ import annotations

from merchant_engagement.memory.redis_store import ShortTermMemory
from merchant_engagement.memory.sqlite_store import SQLiteStore


def test_sqlite_store_saves_and_loads_history(tmp_path):
    """SQLite should retain messages in chronological order."""
    store = SQLiteStore(tmp_path / "test.sqlite3")
    store.ensure_thread("thread-1", "M123")
    store.add_message("thread-1", "user", "hello")
    store.add_message("thread-1", "assistant", "Hi, how can I help?")

    history = store.history("thread-1")

    assert [message["role"] for message in history] == ["user", "assistant"]
    assert history[0]["content"] == "hello"


def test_short_term_memory_stores_session_and_turns(fake_redis):
    """Redis memory should store session metadata and recent turns."""
    memory = ShortTermMemory("redis://fake", ttl_seconds=60)
    memory._client = fake_redis

    memory.set_session("thread-1", {"merchant_id": "M123"})
    memory.remember_turn("thread-1", "user", "hello")

    assert memory.get_session("thread-1") == {"merchant_id": "M123"}
    assert memory.recent_turns("thread-1") == [{"role": "user", "content": "hello"}]


def test_short_term_memory_rejects_duplicate_message(fake_redis):
    """The same message should be rejected inside the dedupe window."""
    memory = ShortTermMemory("redis://fake")
    memory._client = fake_redis

    assert memory.allow_message("thread-1", "hello") is True
    assert memory.allow_message("thread-1", "hello") is False
