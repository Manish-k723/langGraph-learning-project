.PHONY: sync test lint run-api redis-up redis-down chat

sync:
	uv sync --extra dev

test:
	uv run pytest

lint:
	uv run ruff check src tests

run-api:
	uv run uvicorn agent_lab.api.main:app --reload

redis-up:
	docker compose up -d redis

redis-down:
	docker compose down

chat:
	uv run agent-chat chat --merchant-id M123 --thread-id demo

FILE ?= src/agent_lab/agent/graph.py
ruff-check:
	uv run ruff check $(FILE)