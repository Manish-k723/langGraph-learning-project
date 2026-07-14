from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


class SQLiteStore:
    def __init__(self, db_path: Path | str):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    @contextmanager
    def connect(self) -> Iterable[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def init_db(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS threads (
                    thread_id TEXT PRIMARY KEY,
                    merchant_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    thread_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    metadata_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(thread_id) REFERENCES threads(thread_id)
                );

                CREATE TABLE IF NOT EXISTS tool_calls (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    thread_id TEXT NOT NULL,
                    tool_name TEXT NOT NULL,
                    args_json TEXT NOT NULL,
                    result_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    latency_ms INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS runs (
                    run_id TEXT PRIMARY KEY,
                    thread_id TEXT NOT NULL,
                    merchant_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    input_text TEXT NOT NULL,
                    output_text TEXT NOT NULL DEFAULT '',
                    error TEXT,
                    latency_ms INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS merchant_profiles (
                    merchant_id TEXT PRIMARY KEY,
                    profile_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )

    def ensure_thread(self, thread_id: str, merchant_id: str) -> None:
        now = utc_now()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO threads(thread_id, merchant_id, created_at, updated_at)
                VALUES(?, ?, ?, ?)
                ON CONFLICT(thread_id) DO UPDATE SET
                    merchant_id = excluded.merchant_id,
                    updated_at = excluded.updated_at
                """,
                (thread_id, merchant_id, now, now),
            )

    def add_message(
        self,
        thread_id: str,
        role: str,
        content: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO messages(thread_id, role, content, metadata_json, created_at)
                VALUES(?, ?, ?, ?, ?)
                """,
                (thread_id, role, content, json.dumps(metadata or {}), utc_now()),
            )
            conn.execute(
                "UPDATE threads SET updated_at = ? WHERE thread_id = ?",
                (utc_now(), thread_id),
            )

    def history(self, thread_id: str, limit: int = 50) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT role, content, metadata_json, created_at
                FROM messages
                WHERE thread_id = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (thread_id, limit),
            ).fetchall()

        rows = list(reversed(rows))
        return [
            {
                "role": row["role"],
                "content": row["content"],
                "metadata": json.loads(row["metadata_json"] or "{}"),
                "created_at": row["created_at"],
            }
            for row in rows
        ]

    def start_run(self, thread_id: str, merchant_id: str, input_text: str) -> str:
        run_id = str(uuid4())
        now = utc_now()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO runs(
                    run_id, thread_id, merchant_id, status, input_text, created_at, updated_at
                )
                VALUES(?, ?, ?, 'running', ?, ?, ?)
                """,
                (run_id, thread_id, merchant_id, input_text, now, now),
            )
        return run_id

    def finish_run(
        self,
        run_id: str,
        status: str,
        output_text: str = "",
        error: str | None = None,
        latency_ms: int = 0,
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE runs
                SET status = ?, output_text = ?, error = ?, latency_ms = ?, updated_at = ?
                WHERE run_id = ?
                """,
                (status, output_text, error, latency_ms, utc_now(), run_id),
            )

    def add_tool_call(
        self,
        run_id: str,
        thread_id: str,
        tool_name: str,
        args: dict[str, Any],
        result: dict[str, Any],
        status: str,
        latency_ms: int,
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO tool_calls(
                    run_id, thread_id, tool_name, args_json,
                    result_json, status, latency_ms, created_at
                )
                VALUES(?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    thread_id,
                    tool_name,
                    json.dumps(args, default=str),
                    json.dumps(result, default=str),
                    status,
                    latency_ms,
                    utc_now(),
                ),
            )

    def upsert_merchant_profile(self, merchant_id: str, profile: dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO merchant_profiles(merchant_id, profile_json, updated_at)
                VALUES(?, ?, ?)
                ON CONFLICT(merchant_id) DO UPDATE SET
                    profile_json = excluded.profile_json,
                    updated_at = excluded.updated_at
                """,
                (merchant_id, json.dumps(profile), utc_now()),
            )

    def get_merchant_profile(self, merchant_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT profile_json FROM merchant_profiles WHERE merchant_id = ?",
                (merchant_id,),
            ).fetchone()

        return json.loads(row["profile_json"]) if row else None

    def reset_thread(self, thread_id: str) -> None:
        with self.connect() as conn:
            conn.execute("DELETE FROM messages WHERE thread_id = ?", (thread_id,))
            conn.execute("DELETE FROM tool_calls WHERE thread_id = ?", (thread_id,))
            conn.execute("DELETE FROM runs WHERE thread_id = ?", (thread_id,))
            conn.execute("DELETE FROM threads WHERE thread_id = ?", (thread_id,))
