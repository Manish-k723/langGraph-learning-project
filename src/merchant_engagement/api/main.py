from __future__ import annotations

from functools import lru_cache

from fastapi import Depends, FastAPI
from pydantic import BaseModel, Field

from merchant_engagement.agent import MerchantEngagementService
from merchant_engagement.config import get_settings


class ChatRequest(BaseModel):
    """Validate the request body for one chat message."""

    thread_id: str = Field(..., min_length=1)
    merchant_id: str = Field(..., min_length=1)
    message: str = Field(..., min_length=1)


class ChatResponse(BaseModel):
    """Describe the response returned after one agent run."""

    thread_id: str
    merchant_id: str
    run_id: str | None = None
    message: str
    deduped: bool = False


@lru_cache
def get_service() -> MerchantEngagementService:
    """Create and cache one service instance for this API process."""
    return MerchantEngagementService()


app = FastAPI(title="Merchant Engagement LangGraph Lab", version="0.1.0")


@app.get("/health")
def health(service: MerchantEngagementService = Depends(get_service)) -> dict:
    """Return basic app health and runtime configuration summary."""
    settings = get_settings()
    model = settings.ollama_model if settings.llm_provider == "ollama" else settings.openai_model
    return {
        "status": "ok",
        "llm_provider": settings.llm_provider,
        "model": model,
        "redis_available": service.short_memory.available(),
        "langsmith_tracing": settings.langsmith_tracing,
    }


@app.post("/chat", response_model=ChatResponse)
def chat(
    request: ChatRequest,
    service: MerchantEngagementService = Depends(get_service),
) -> dict:
    """Process one user message through the agent service."""
    return service.ask(
        thread_id=request.thread_id,
        merchant_id=request.merchant_id,
        message=request.message,
    )


@app.get("/threads/{thread_id}/history")
def history(
    thread_id: str,
    limit: int = 50,
    service: MerchantEngagementService = Depends(get_service),
) -> dict:
    """Return durable chat history for one thread."""
    return {"thread_id": thread_id, "messages": service.history(thread_id, limit=limit)}


@app.delete("/threads/{thread_id}")
def reset(
    thread_id: str,
    service: MerchantEngagementService = Depends(get_service),
) -> dict:
    """Delete durable and short-term state for one thread."""
    service.reset(thread_id)
    return {"thread_id": thread_id, "status": "reset"}
