from __future__ import annotations

import os
from collections.abc import Callable
from typing import Any

from merchant_engagement.config import Settings


def configure_langsmith(settings: Settings) -> None:
    os.environ["LANGSMITH_TRACING"] = "true" if settings.langsmith_tracing else "false"

    if settings.langsmith_api_key:
        os.environ["LANGSMITH_API_KEY"] = settings.langsmith_api_key

    if settings.langsmith_project:
        os.environ["LANGSMITH_PROJECT"] = settings.langsmith_project

try:
    from langsmith import traceable as _traceable
except Exception:  # pragma: no cover - optional import safety
    _traceable = None


def traceable(*args: Any, **kwargs: Any) -> Callable:
    """Provide fallback identity decorator when tracing is unavailable."""
    if _traceable is not None:
        return _traceable(*args, **kwargs)

    if args and callable(args[0]) and not kwargs:
        return args[0]

    def decorator(func: Callable) -> Callable:
        return func

    return decorator
