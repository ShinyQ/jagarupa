"""T027: token bucket limiter and the HTTP 429 refusal."""

from __future__ import annotations

from collections.abc import Callable

from starlette.testclient import TestClient

from app.config import Limits, load_limits, load_tool_policy
from app.limits import RateLimiter
from tests.mcp_helpers import call_tool

LIMITS = Limits(
    workflow_read_per_min=3, workflow_save_per_min=1, connection_per_min=2, replica_per_min=100
)


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_config_values() -> None:
    assert load_limits() == Limits(120, 30, 30, 600)
    policy = load_tool_policy()
    assert policy.timeout_seconds == 10
    assert "save_asset" in policy.allowed["workflow"]
    assert policy.allowed["connection"] == {
        "find_similar_assets",
        "list_campaigns",
        "validate_channel_spec",
    }


def test_buckets_are_per_tenant_class_and_bucket() -> None:
    clock = Clock()
    limiter = RateLimiter(LIMITS, clock=clock)
    assert [limiter.check("t-a", "workflow", "read") for _ in range(3)] == [0, 0, 0]
    assert limiter.check("t-a", "workflow", "read") > 0
    assert limiter.check("t-a", "workflow", "save") == 0
    assert limiter.check("t-a", "workflow", "save") > 0
    assert limiter.check("t-b", "workflow", "read") == 0
    # Connection callers share one bucket for every tool.
    assert limiter.check("t-a", "connection", "read") == 0
    assert limiter.check("t-a", "connection", "save") == 0
    assert limiter.check("t-a", "connection", "read") > 0


def test_retry_after_and_refill() -> None:
    clock = Clock()
    limiter = RateLimiter(LIMITS, clock=clock)
    limiter.check("t-a", "workflow", "save")
    retry = limiter.check("t-a", "workflow", "save")
    assert retry == 60
    clock.now += retry
    assert limiter.check("t-a", "workflow", "save") == 0


def test_replica_bucket_caps_all_tenants() -> None:
    clock = Clock()
    limiter = RateLimiter(Limits(100, 100, 100, 2), clock=clock)
    assert limiter.check("t-a", "workflow", "read") == 0
    assert limiter.check("t-b", "workflow", "read") == 0
    assert limiter.check("t-c", "workflow", "read") > 0


def test_http_429_with_retry_after(
    build_client: Callable[..., TestClient], tenant_headers: dict[str, str]
) -> None:
    client = build_client(limits=Limits(120, 30, 1, 600))
    assert call_tool(client, tenant_headers, "list_campaigns", {}).status_code == 200
    refused = call_tool(client, tenant_headers, "list_campaigns", {})
    assert refused.status_code == 429
    assert int(refused.headers["retry-after"]) >= 1
    assert refused.json()["error"]["code"] == "RATE_LIMITED"
