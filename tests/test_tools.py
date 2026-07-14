from merchant_engagement.tools.merchant_tools import build_tools


def find_tool(tools: list, name: str):
    """Find one tool by its registered LangChain name."""
    return next(tool for tool in tools if tool.name == name)


def test_get_merchant_profile_returns_known_merchant():
    """Known merchant should be returned."""
    tools = build_tools({})
    profile_tool = find_tool(tools, "get_merchant_profile")
    merchant = profile_tool.invoke({"merchant_id": "M123"})

    assert merchant["merchant_id"] == "M123"
    assert merchant["name"] == "Biryani Blues Sector 14"
    assert merchant["category"] == "QSR"


def test_get_merchant_leads_respect_limit():
    """The leads tool should return no more than the requested limit."""
    tools = build_tools({})
    leads_tool = find_tool(tools, "get_recent_leads")

    result = leads_tool.invoke({"merchant_id": "M123", "limit": "2"})

    assert len(result["leads"]) == 2
    assert result["returned_count"] == 2
    assert result["summary"]["total_mock_leads"] == 3


def test_tool_call_updates_run_context():
    """Tool execution should capture metadata in the provided run context."""
    context = {}
    tools = build_tools(context)
    profile_tool = find_tool(tools, "get_merchant_profile")
    profile_tool.invoke({"merchant_id": "12345"})
    print(context)
    assert context["last_tool_call"]["tool_name"] == "get_merchant_profile"
    assert context["last_tool_call"]["status"] == "success"
