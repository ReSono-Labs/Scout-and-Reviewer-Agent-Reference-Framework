from scout_review_agents.tools import ToolBudget, domain_allowed


def test_domain_allowed_accepts_allowed_host_and_subdomain() -> None:
    assert domain_allowed("https://example.gov/alerts", ("example.gov",))[0]
    assert domain_allowed("https://alerts.example.gov/feed", ("example.gov",))[0]


def test_domain_allowed_normalizes_domain_values() -> None:
    allowed, reason = domain_allowed("https://alerts.example.gov/feed", (" HTTPS://Example.Gov/path ",))

    assert allowed
    assert reason == "Host is in allowed_domains"


def test_domain_allowed_rejects_external_link_from_allowed_parent() -> None:
    allowed, reason = domain_allowed(
        "https://vendor.example/alerts",
        ("example.gov",),
        parent_url="https://example.gov/emergency",
    )

    assert not allowed
    assert reason == "Host is outside allowed_domains"


def test_tool_budget_enforces_total_before_incrementing() -> None:
    budget = ToolBudget({"total_tool_calls": 1, "fetch_url": 10})

    assert budget.check("fetch_url") is None
    assert budget.check("fetch_url") == {"scope": "total_tool_calls", "used": 1, "limit": 1}
