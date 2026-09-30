"""Playbook agent approval gate (feature 011, FR-048, US5 scenario 6).

`jr-playbook-agent` (008) carries the MCP tool `jagarupa_campaigns` bound to the
`t-umkm-busari` tenant key with approval `always`. The in-app "Tanya aturan" client of 008 must
deny every approval request for that server label, so campaign tools only run when a presenter
approves them in the Foundry portal and no other tenant's seller can trigger them. 008 calls
`approval_decision` for each `mcp_approval_request` item it receives.
"""

from __future__ import annotations

from typing import Any

CAMPAIGN_SERVER_LABEL = "jagarupa_campaigns"


def approval_decision(request: dict[str, Any]) -> dict[str, Any] | None:
    """`mcp_approval_response` input item denying a campaign tool call, or None for other
    server labels (008 applies its own policy to those)."""
    if request.get("server_label") != CAMPAIGN_SERVER_LABEL:
        return None
    return {
        "type": "mcp_approval_response",
        "approval_request_id": request.get("id", ""),
        "approve": False,
    }
