from __future__ import annotations

import hashlib
import json
from typing import Any

from redis import Redis
from redis.exceptions import RedisError


class ShortTermMemory:
    def __init__(self, redis_url: str, ttl_seconds: int = 3600):
        self.redis_url = redis_url
        self.ttl_seconds = ttl_seconds
        self._client: Redis | None = None

    @property
    def client(self) -> Redis:
        if self._client is None:
            self._client = Redis.from_url(self.redis_url)
        return self._client

    def available(self) -> bool:
        try:
            return bool(self.client.ping())
        except RedisError:
            return False

    def set_session(self, thread_id: str, payload: dict[str, Any]) -> None:
        try:
            self.client.setex(
                f"session:{thread_id}",
                self.ttl_seconds,
                json.dumps(payload, default=str),
            )
        except RedisError:
            return

    def get_session(self, thread_id: str) -> dict[str, Any]:
        try:
            raw = self.client.get(f"session:{thread_id}")
            return json.loads(raw) if raw else {}
        except (RedisError, json.JSONDecodeError):
            return {}

    def remember_turn(self, thread_id: str, role: str, content: str) -> None:
        try:
            key = f"recent_turns:{thread_id}"
            self.client.rpush(key, json.dumps({"role": role, "content": content}))
            self.client.ltrim(key, -10, -1)
            self.client.expire(key, self.ttl_seconds)
        except RedisError:
            return

    def recent_turns(self, thread_id: str) -> list[dict[str, str]]:
        try:
            raw_items = self.client.lrange(f"recent_turns:{thread_id}", 0, -1)
            return [json.loads(item) for item in raw_items]
        except (RedisError, json.JSONDecodeError):
            return []

    def allow_message(self, thread_id: str, message: str, window_seconds: int = 3) -> bool:
        try:
            digest = hashlib.sha256(message.encode("utf-8")).hexdigest()
            key = f"dedupe:{thread_id}:{digest}"
            return bool(self.client.set(key, "1", nx=True, ex=window_seconds))
        except RedisError:
            return True

    def clear_thread(self, thread_id: str) -> None:
        try:
            self.client.delete(f"session:{thread_id}", f"recent_turns:{thread_id}")
        except RedisError:
            return
