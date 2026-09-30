"""Tool approval refusal for the shared playbook agent (T075, FR-087, SC-018).

`jr-playbook-agent` is shared by every tenant and also carries the 011 MCP tool
`jagarupa_campaigns` (`jr-mcp`, tenant key bound to `t-umkm-busari`, `require_approval: always`).
The "Tanya aturan" client answers every `mcp_approval_request` itself, before any tool runs:

- deny by default: only `knowledge_base_retrieve` on the playbook MCP server label may be
  approved (it is configured with approval `never`, so a request for it is unexpected),
- every other tool (`jagarupa_campaigns` or anything else), for every tenant and session
  including demo, gets `approve: false` (for the `jagarupa_campaigns` server label the decision
  comes from 011 `app.campaign_library.playbook_gate.approval_decision`),
- a request that cannot be parsed or mapped to a tool name is refused too,
- requests and their arguments are never forwarded to the browser; the stream only shows
  `ask.tool` `refused` plus notice `tool_refused`; telemetry keeps tool name and outcome only.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.campaign_library.playbook_gate import CAMPAIGN_SERVER_LABEL, approval_decision

ALLOWED_TOOLS = frozenset({"knowledge_base_retrieve"})
PLAYBOOK_SERVER_LABEL = "kb_umkm_playbook"
EVENT_TOOLS = frozenset({"knowledge_base_retrieve", "jagarupa_campaigns"})
_NAME = re.compile(r"^[A-Za-z0-9_.:-]{1,64}$")


@dataclass(frozen=True)
class ApprovalDecision:
    request_id: str | None
    tool: str | None
    approve: bool
    reason: str

    @property
    def event_tool(self) -> str | None:
        """Tool name as allowed by playbook-ask-event.v1 (unknown tools become null)."""
        return self.tool if self.tool in EVENT_TOOLS else None

    def response_item(self) -> dict[str, Any] | None:
        """`mcp_approval_response` input item, or None when the request had no usable id (the
        tool then never runs because approval is required and never granted)."""
        if not self.request_id:
            return None
        return {
            "type": "mcp_approval_response",
            "approval_request_id": self.request_id,
            "approve": self.approve,
        }


def _get(item: Any, key: str) -> Any:
    if isinstance(item, Mapping):
        return item.get(key)
    return getattr(item, key, None)


def decide(item: Any, *, server_label: str = PLAYBOOK_SERVER_LABEL) -> ApprovalDecision:
    """Decision for one `mcp_approval_request` output item. Never raises."""
    try:
        request_id = _get(item, "id")
        name = _get(item, "name")
        label = _get(item, "server_label")
    except Exception:  # noqa: BLE001 - unparseable requests are refused
        return ApprovalDecision(None, None, False, "unparseable")
    request_id = request_id if isinstance(request_id, str) and request_id else None
    if label == CAMPAIGN_SERVER_LABEL:
        # 011 owns the campaign tool policy (always deny in the in-app flow); 008 applies it.
        denial = approval_decision({"server_label": label, "id": request_id or ""})
        tool = name if isinstance(name, str) and _NAME.match(name) else None
        approve = bool(denial and denial.get("approve"))
        return ApprovalDecision(request_id, tool, approve, "not_allowed")
    if not isinstance(name, str) or not _NAME.match(name):
        return ApprovalDecision(request_id, None, False, "unparseable")
    if request_id is None:
        return ApprovalDecision(None, name, False, "unparseable")
    if name in ALLOWED_TOOLS and label == server_label:
        return ApprovalDecision(request_id, name, True, "allowed")
    return ApprovalDecision(request_id, name, False, "not_allowed")
