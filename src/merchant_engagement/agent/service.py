from __future__ import annotations

import logging
import sqlite3
import time
from pathlib import Path
from typing import Any

from langgraph.checkpoint.sqlite import SqliteSaver

from merchant_engagement.agent.graph import MerchantEngagementGraph
from merchant_engagement.config import Settings, get_settings
from merchant_engagement.memory.redis_store import ShortTermMemory
from merchant_engagement.memory.sqlite_store import SQLiteStore
from merchant_engagement.observability.logging import configure_logging
from merchant_engagement.observability.tracing import configure_langsmith, traceable

logger = logging.getLogger(__name__)


class MerchantEngagementService:
    """Coordinate one full chatbot run across memory, graph execution, and persistence."""

    def __init__(
        self,
        settings: Settings | None = None,
        store: SQLiteStore | None = None,
        short_memory: ShortTermMemory | None = None,
        llm: Any | None = None,
    ):
        """Initialize app-level dependencies and allow overrides for testing."""
        self.settings = settings or get_settings()
        configure_logging(self.settings.log_level)
        configure_langsmith(self.settings)
        self.store = store or SQLiteStore(self.settings.sqlite_db_path)
        self.short_memory = short_memory or ShortTermMemory(self.settings.redis_url)
        self.llm = llm

    def _checkpointer(self) -> SqliteSaver:
        """Create the LangGraph SQLite checkpointer used for graph execution state."""
        Path(self.settings.checkpointer_db_path).parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.settings.checkpointer_db_path, check_same_thread=False)
        return SqliteSaver(conn)

    @traceable(name="MerchantEngagementService.ask", run_type="chain")
    def ask(self, thread_id: str, merchant_id: str, message: str) -> dict[str, Any]:
        """Process one incoming user message from start to finish."""
        started = time.time()
        self.store.ensure_thread(thread_id, merchant_id)

        if not self.short_memory.allow_message(thread_id, message):
            return {
                "thread_id": thread_id,
                "merchant_id": merchant_id,
                "message": "Duplicate message ignored for a few seconds.",
                "deduped": True,
            }

        run_id = self.store.start_run(thread_id, merchant_id, message)
        self.store.add_message(
            thread_id,
            "user",
            message,
            {"run_id": run_id, "merchant_id": merchant_id},
        )
        self.short_memory.remember_turn(thread_id, "user", message)

        graph_builder = MerchantEngagementGraph(
            self.settings,
            self.store,
            self.short_memory,
            checkpointer=self._checkpointer(),
            llm=self.llm,
        )
        graph = graph_builder.compile(
            run_context={
                "thread_id": thread_id,
                "merchant_id": merchant_id,
                "run_id": run_id,
            }
        )

        try:
            state = graph_builder.initial_state(thread_id, merchant_id, run_id, message)
            result = graph.invoke(
                state,
                config={"configurable": {"thread_id": thread_id}},
            )
            output = result.get("output_text", "")

            self.store.finish_run(
                run_id,
                "success",
                output_text=output,
                latency_ms=int((time.time() - started) * 1000),
            )
            return {
                "thread_id": thread_id,
                "merchant_id": merchant_id,
                "run_id": run_id,
                "message": output,
                "deduped": False,
            }
        except Exception as exc:
            self.store.finish_run(
                run_id,
                "error",
                error=str(exc),
                latency_ms=int((time.time() - started) * 1000),
            )
            logger.exception(
                "agent run failed",
                extra={
                    "thread_id": thread_id,
                    "merchant_id": merchant_id,
                    "run_id": run_id,
                },
            )
            raise

    def history(self, thread_id: str, limit: int = 50) -> list[dict[str, Any]]:
        """Return durable conversation history for a thread."""
        return self.store.history(thread_id, limit=limit)

    def reset(self, thread_id: str) -> None:
        """Clear durable and short-term memory for a thread."""
        self.store.reset_thread(thread_id)
        self.short_memory.clear_thread(thread_id)
