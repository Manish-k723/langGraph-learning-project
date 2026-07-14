from __future__ import annotations

import pytest


class FakeRedis:
    """In-memory Redis replacement so tests do not need Docker."""

    def __init__(self):
        """Store fake Redis string keys and list keys in Python dictionaries."""
        self.values: dict[str, str] = {}
        self.lists: dict[str, list[str]] = {}

    def ping(self) -> bool:
        """Pretend Redis is reachable."""
        return True

    def setex(self, key: str, ttl: int, value: str) -> None:
        """Store a string value and ignore real TTL expiration."""
        self.values[key] = value

    def get(self, key: str) -> str | None:
        """Return a stored string value."""
        return self.values.get(key)

    def rpush(self, key: str, value: str) -> None:
        """Append a value to a list."""
        self.lists.setdefault(key, []).append(value)

    def ltrim(self, key: str, start: int, end: int) -> None:
        """Keep only the requested portion of a fake Redis list."""
        values = self.lists.get(key, [])
        self.lists[key] = values[start:] if end == -1 else values[start : end + 1]

    def expire(self, key: str, ttl: int) -> bool:
        """Accept a TTL operation without implementing real-time expiration."""
        return True

    def lrange(self, key: str, start: int, end: int) -> list[str]:
        """Return the requested portion of a fake Redis list."""
        values = self.lists.get(key, [])
        return values[start:] if end == -1 else values[start : end + 1]

    def set(
        self,
        key: str,
        value: str,
        nx: bool = False,
        ex: int | None = None,
    ) -> bool:
        """Support the SET NX operation used by message deduplication."""
        if nx and key in self.values:
            return False
        self.values[key] = value
        return True

    def delete(self, *keys: str) -> None:
        """Delete fake string and list keys."""
        for key in keys:
            self.values.pop(key, None)
            self.lists.pop(key, None)


@pytest.fixture
def fake_redis() -> FakeRedis:
    """Give each test a fresh fake Redis instance."""
    return FakeRedis()
