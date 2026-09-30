"""T061 (US5 scenario 6): the in-app playbook client denies every approval request for the
`jagarupa_campaigns` MCP server label."""

from app.campaign_library.playbook_gate import CAMPAIGN_SERVER_LABEL, approval_decision


def test_campaign_tool_approvals_are_denied():
    for tool in ("find_similar_assets", "list_campaigns", "validate_channel_spec"):
        response = approval_decision(
            {"id": "apr_1", "server_label": CAMPAIGN_SERVER_LABEL, "name": tool}
        )
        assert response == {
            "type": "mcp_approval_response",
            "approval_request_id": "apr_1",
            "approve": False,
        }


def test_other_servers_are_left_to_008():
    assert approval_decision({"id": "x", "server_label": "kb_playbook"}) is None
