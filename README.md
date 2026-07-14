# Merchant Engagement LangGraph Lab

Terminal-first learning project for a production-shaped merchant engagement assistant.

This lab teaches the full agentic loop:

```text
user message
-> application service
-> durable + short-term memory lookup
-> LangGraph state
-> LLM call
-> optional tool call
-> tool result
-> final assistant response
-> persisted history, run metadata, and traces
```

This project does not integrate with message-server, Kafka, WhatsApp, or real merchant APIs in v1.
Those systems are intentionally replaced with a terminal CLI and mock merchant tools so the agent
architecture is easy to learn.

## Goal

Build a production-style chatbot from scratch using LangGraph, LangChain, LangSmith, OpenAI,
SQLite, Redis, FastAPI, and Typer CLI.

The assistant should help a merchant understand profile details, campaign performance, recent
leads, offer recommendations, and follow-up notes.

## Core Flow

1. User sends a message from the terminal or API.
2. App receives `merchant_id`, `thread_id`, and `message`.
3. App creates a `run_id`.
4. App stores the user message in SQLite.
5. App checks Redis for short-term session state, recent turns, and duplicate messages.
6. LangGraph loads context into graph state.
7. LLM decides whether it can answer directly or needs a merchant tool.
8. If a tool is needed, LangGraph executes the tool and sends the result back to the LLM.
9. LLM produces the final merchant-facing response.
10. App stores assistant response, tool calls, run status, latency, and metadata.
11. App returns the response to the terminal or API caller.

## Entities

- `Thread`: one conversation, identified by `thread_id`.
- `Message`: one user or assistant message inside a thread.
- `Run`: one processing attempt for one user message.
- `ToolCall`: one tool execution requested by the LLM.
- `MerchantProfile`: merchant facts cached or loaded by tools.
- `ShortTermSession`: Redis state for recent turns, dedupe, and active session metadata.

## Memory Design

SQLite is durable application memory:

- `threads`
- `messages`
- `runs`
- `tool_calls`
- `merchant_profiles`

Redis is short-term operational memory:

- `session:{thread_id}`
- `recent_turns:{thread_id}`
- `dedupe:{thread_id}:{message_hash}`

LangGraph checkpointer stores graph execution checkpoints by `thread_id`.

## Tools

Mock tools for v1:

- `get_merchant_profile`
- `get_campaign_performance`
- `get_recent_leads`
- `get_offer_recommendations`
- `create_followup_note`

These tools will be local deterministic functions first. Later, the same tool interface can call real
merchant APIs or MCP servers.

## CLI Interface

```bash
merchant-chat chat --merchant-id M123 --thread-id demo
merchant-chat ask "How is my campaign doing?" --merchant-id M123 --thread-id demo
merchant-chat history --thread-id demo
merchant-chat reset --thread-id demo
```

## API Interface

- `GET /health`
- `POST /chat`
- `GET /threads/{thread_id}/history`
- `DELETE /threads/{thread_id}`

Example `/chat` body:

```json
{
  "thread_id": "demo",
  "merchant_id": "M123",
  "message": "Show my recent leads and suggest next action"
}
```

## Observability

LangSmith will be used for LLM and agent tracing:

- graph run traces
- LLM call traces
- tool call traces
- errors and latency metadata

Structured console logs will include `thread_id`, `merchant_id`, `run_id`, node name, latency, and
error fields.

## Test Plan

- Unit tests for mock tool outputs.
- Unit tests for SQLite memory save/load.
- Unit tests for Redis short-term memory behavior.
- Graph tests for direct answer path and tool-call path.
- CLI test with a mocked LLM.
- API test for `/chat` and history persistence.
- LangSmith disabled test to prove local mode works without tracing credentials.

