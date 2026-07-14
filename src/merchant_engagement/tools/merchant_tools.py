from __future__ import annotations

import time
from typing import Any

from langchain_core.tools import tool

from merchant_engagement.observability.tracing import traceable
from merchant_engagement.tools.mock_data import CAMPAIGNS, LEADS, MERCHANTS


def _merchant_or_default(merchant_id: str) -> dict[str, Any]:
    return MERCHANTS.get(
        merchant_id,
        {
            "merchant_id": merchant_id,
            "name": "Manish Makers",
            "category": "Fine Dine",
            "city": "Zurich",
            "locality": "Lane 03",
            "package": "Growth",
            "monthly_budget": 1000,
            "profile_score": 30,
            "active_offer": "No active offer in mock data",
        },
    )


def build_tools(run_context: dict[str, Any] | None = None) -> list:
    context = run_context if run_context is not None else {}

    def persist_tool_call(
        tool_name: str,
        args: dict[str, Any],
        result: dict[str, Any],
        status: str = "success",
        started_at: float | None = None,
    ) -> None:
        # Later this will write to SQLite. For now it proves where persistence belongs.
        latency_ms = int((time.time() - started_at) * 1000) if started_at else 0
        context["last_tool_call"] = {
            "tool_name": tool_name,
            "args": args,
            "result": result,
            "status": status,
            "latency_ms": latency_ms,
        }

    @tool
    @traceable(name="tool.get_merchant_profile", run_type="tool")
    def get_merchant_profile(merchant_id: str) -> dict[str, Any]:
        """Return merchant profile, package, location, and active offer for a merchant_id."""
        started = time.time()
        result = _merchant_or_default(merchant_id)
        persist_tool_call(
            "get_merchant_profile",
            {"merchant_id": merchant_id},
            result,
            started_at=started,
        )
        return result

    @tool
    @traceable(name="tool.get_campaign_performance", run_type="tool")
    def get_campaign_performance(merchant_id: str, window_days: int = 7) -> dict[str, Any]:
        """Return mock ad visibility, clicks, leads, conversion, and weak spot metrics."""
        started = time.time()
        data = CAMPAIGNS.get(
            merchant_id,
            {
                "views_7d": 0,
                "clicks_7d": 0,
                "leads_7d": 0,
                "conversion_rate": 0,
                "top_page": "unknown",
                "weak_spot": "No campaign data available in mock store.",
            },
        )
        result = {"merchant_id": merchant_id, "window_days": window_days, **data}
        persist_tool_call(
            "get_campaign_performance",
            {"merchant_id": merchant_id, "window_days": window_days},
            result,
            started_at=started,
        )
        return result

    @tool
    @traceable(name="tool.get_recent_leads", run_type="tool")
    def get_recent_leads(merchant_id: str, limit: int = 3) -> dict[str, Any]:
        """Return recent masked leads and lead summary for a merchant."""
        started = time.time()
        leads = LEADS.get(merchant_id, [])[:limit]
        result = {
            "merchant_id": merchant_id,
            "returned_count": len(leads),
            "summary": {
                "total_mock_leads": len(LEADS.get(merchant_id, [])),
                "new": sum(1 for lead in LEADS.get(merchant_id, []) if lead["status"] == "new"),
            },
            "leads": leads,
        }
        persist_tool_call(
            "get_recent_leads",
            {"merchant_id": merchant_id, "limit": limit},
            result,
            started_at=started,
        )
        return result

    @tool
    @traceable(name="tool.get_offer_recommendations", run_type="tool")
    def get_offer_recommendations(merchant_id: str) -> dict[str, Any]:
        """Recommend practical merchant offers based on mock merchant category."""
        started = time.time()
        merchant = _merchant_or_default(merchant_id)
        category = merchant.get("category", "Restaurant")
        recommendations = {
            "QSR": [
                "Magic9 lunch combo",
                "Flat Rs. 120 off above Rs. 399",
                "Weekday office lunch push",
            ],
            "Cafe": ["BOGO beverage", "Dessert add-on combo", "Evening coffee happy hour"],
        }.get(
            category,
            ["First order discount", "Weekend visibility boost", "Loyalty reward offer"],
        )
        result = {
            "merchant_id": merchant_id,
            "category": category,
            "recommendations": recommendations,
        }
        persist_tool_call(
            "get_offer_recommendations",
            {"merchant_id": merchant_id},
            result,
            started_at=started,
        )
        return result

    @tool
    @traceable(name="tool.create_followup_note", run_type="tool")
    def create_followup_note(
        merchant_id: str,
        note: str,
        priority: str = "normal",
    ) -> dict[str, Any]:
        """Persist a mock follow-up note for sales/customer-success action."""
        started = time.time()
        result = {
            "merchant_id": merchant_id,
            "note": note,
            "priority": priority,
            "status": "created",
        }
        persist_tool_call(
            "create_followup_note",
            {"merchant_id": merchant_id, "note": note, "priority": priority},
            result,
            started_at=started,
        )
        return result

    return [
        get_merchant_profile,
        get_campaign_performance,
        get_recent_leads,
        get_offer_recommendations,
        create_followup_note,
    ]
