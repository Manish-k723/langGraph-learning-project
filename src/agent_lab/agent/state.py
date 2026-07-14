from __future__ import annotations

from typing import Annotated, Any, TypedDict

from langgraph.graph.message import add_messages


class AgentState(TypedDict, total=False):
    thread_id: str
    merchant_id: str
    run_id: str
    input_text: str
    output_text: str
    context: dict[str, Any]
    messages: Annotated[list, add_messages]
