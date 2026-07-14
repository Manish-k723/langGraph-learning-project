from __future__ import annotations

import json
import logging
import time
from collections.abc import Iterable
from typing import Any
from uuid import uuid4

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI
from langgraph.constants import END
from langgraph.graph import StateGraph
from langgraph.prebuilt import ToolNode, tools_condition
from langsmith import traceable

from merchant_engagement.agent.prompts import SYSTEM_PROMPT
from merchant_engagement.agent.state import AgentState
from merchant_engagement.config import Settings
from merchant_engagement.memory.redis_store import ShortTermMemory
from merchant_engagement.memory.sqlite_store import SQLiteStore
from merchant_engagement.tools.merchant_tools import build_tools

logger = logging.getLogger(__name__)


def _extra(state: AgentState, node: str, started_at:float) -> dict[str, Any]:
    """Build structured log fields shared across graph nodes."""
    extra: dict[str, Any] = {
        "thread_id": state.get("thread_id"),
        "merchant_id": state.get("merchant_id"),
        "run_id": state.get("run_id"),
        "node": node,
    }

    if started_at is not None:
        extra["latency_ms"] = int((time.time() - started_at) * 1000)
    return extra


def _coerce_textual_tool_call(response: AIMessage, tool_names: Iterable[str]) -> AIMessage:
    """Convert local-model JSON-looking tool text into a real LangChain tool call.

    Some local Ollama models do not emit provider-native tool call metadata. They may
    instead reply with text like {"name": "get_merchant_profile", "arguments": {...}}.
    LangGraph's ToolNode only runs when AIMessage.tool_calls is populated, so this
    compatibility shim turns that text shape into the structured form LangGraph expects.
    """
    if response.tool_calls:
        return response

    if not isinstance(response.content, str):
        return response

    tool_names = set(tool_names)
    decoder = json.JSONDecoder()

    for index, char in enumerate(response.content):
        if char != "{":
            continue

        try:
            payload, _ = decoder.raw_decode(response.content[index:])
        except json.JSONDecodeError:
            continue

        if not isinstance(payload, dict):
            continue

        tool_name = payload.get("name")
        arguments = payload.get("arguments", {})

        if tool_name not in tool_names or not isinstance(arguments, dict):
            continue

        return AIMessage(
            content="",
            tool_calls=[
                {
                    "name": tool_name,
                    "args": arguments,
                    "id": f"call_{uuid4().hex}",
                }
            ],
        )

    return response


class MerchantEngagementGraph:
    def __init__(self,  settings: Settings, store: SQLiteStore, short_term_memory: ShortTermMemory,
                 checkpointer: Any | None = None, llm: Any | None = None):
        """Initialize the graph and it stores the shared dependencies,
        so graph flow can focus on business flow"""
        self.short_memory = short_term_memory
        self.settings = settings
        self.store = store
        self.checkpointer = checkpointer
        self._llm_override = llm

    def _llm(self, tools: list):
        """Create the configured chat model and bind the tools available for this run."""
        if self._llm_override is not None:
            if hasattr(self._llm_override, "bind_tools"):
                return self._llm_override.bind_tools(tools)
            return self._llm_override

        if self.settings.llm_provider == "ollama":
            model = ChatOllama(model=self.settings.ollama_model,
                               base_url=self.settings.ollama_base_url)
            return model.bind_tools(tools)

        if not self.settings.openai_api_key:
            raise RuntimeError("OpenAI API key not set")

        model = ChatOpenAI(
            model=self.settings.openai_model,
            openai_api_key=self.settings.openai_api_key,
        )

        return model.bind_tools(tools)

    def compile(self, run_context: dict[str, Any] | None = None):
        """Build and compile the graph nodes and routing rules."""
        tools = build_tools(run_context=run_context)
        tool_node = ToolNode(tools)
        llm = self._llm(tools)

        @traceable(name="graph.load_context", run_type="chain")
        def load_context(state: AgentState) -> AgentState:
            """Load durable and short-term memory before the model is called."""
            started = time.time()
            thread_id = state["thread_id"]
            merchant_id = state["merchant_id"]
            history = self.store.history(thread_id, limit=20)
            profile = self.store.get_merchant_profile(merchant_id)
            redis_session = self.short_memory.get_session(thread_id)

            context = {
                "merchant_profile": profile,
                "durable_history_count": len(history),
                "recent_turns": self.short_memory.recent_turns(thread_id),
                "redis_session": redis_session,
            }

            logger.info("loaded context", extra=_extra(state, "load_context", started))
            return {"context": context}

        @traceable(name="graph.agent", run_type="llm")
        def agent(state: AgentState):
            """Call the model with prompt, context and current conversation history."""
            started = time.time()
            context = state["context"]
            system = SystemMessage(
                content=(
                    f"{SYSTEM_PROMPT}\n\n"
                    f"Current merchant_id: {state['merchant_id']}\n"
                    f"Known context JSON: {context}"
                )
            )
            messages = [system, *state.get("messages", [])]
            response = llm.invoke(messages)
            response = _coerce_textual_tool_call(response, tool_names=[tool.name for tool in tools])
            logger.info("agent response", extra=_extra(state, "agent", started))
            return {"messages": [response]}

        @traceable(name="graph.persist", run_type="chain")
        def persist(state: AgentState) -> AgentState:
            """Persist the final assistant response into SQLite and Redis."""
            started = time.time()
            output_text = ""

            # Walk backward so we capture the latest AI reply after any tool loop.
            for message in reversed(state.get("messages", [])):
                if isinstance(message, AIMessage):
                    output_text = str(message.content or "")
                    break

            self.store.add_message(
                state["thread_id"],
                "assistant",
                output_text,
                {"run_id": state["run_id"], "merchant_id": state["merchant_id"]},
            )
            self.short_memory.remember_turn(state["thread_id"], "assistant", output_text)
            self.short_memory.set_session(
                state["thread_id"],
                {
                    "merchant_id": state["merchant_id"],
                    "last_run_id": state["run_id"],
                    "last_output": output_text,
                },
            )

            logger.info("persisted response", extra=_extra(state, "persist", started))
            return {"output_text": output_text}

        workflow = StateGraph(AgentState)
        workflow.add_node("load_context", load_context)
        workflow.add_node("agent", agent)
        workflow.add_node("tool", tool_node)
        workflow.add_node("persist", persist)
        workflow.set_entry_point("load_context")
        workflow.add_edge("load_context", "agent")
        # If the LLM asks for a tool, route to ToolNode; otherwise finish through persist.
        workflow.add_conditional_edges(
            "agent",
            tools_condition,
            {"tools": "tool", END: "persist"}
        )
        workflow.add_edge("tool", "agent")
        workflow.add_edge("persist", END)
        return workflow.compile(checkpointer=self.checkpointer)

    def initial_state(
            self,
            thread_id: str,
            merchant_id: str,
            run_id: str,
            message: str,
    ) -> AgentState:
        """Create the starting graph state for one incoming user message."""
        return {
            "thread_id": thread_id,
            "merchant_id": merchant_id,
            "run_id": run_id,
            "input_text": message,
            "messages": [HumanMessage(content=message)],
        }





