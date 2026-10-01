"""Generated from contracts/telemetry/telemetry-attributes.v1.yaml by
services/api/scripts/gen_telemetry_attributes.py. Do not edit by hand.
"""

from __future__ import annotations

from typing import Final

REGISTRY_VERSION: Final = "1.0.0"

JAGARUPA_TENANT: Final = "jagarupa.tenant"
JAGARUPA_RUN: Final = "jagarupa.run"
JAGARUPA_RUN_KIND: Final = "jagarupa.run_kind"
JAGARUPA_OUTCOME: Final = "jagarupa.outcome"
JAGARUPA_STEP: Final = "jagarupa.step"
JAGARUPA_STAGE: Final = "jagarupa.stage"
JAGARUPA_ENGINE: Final = "jagarupa.engine"
JAGARUPA_LOOP: Final = "jagarupa.loop"
JAGARUPA_VERDICT: Final = "jagarupa.verdict"
JAGARUPA_RULE_IDS: Final = "jagarupa.rule_ids"
JAGARUPA_COST_USD: Final = "jagarupa.cost_usd"
JAGARUPA_COST_SOURCE: Final = "jagarupa.cost_source"
JAGARUPA_COST_USD_TOTAL: Final = "jagarupa.cost_usd_total"
JAGARUPA_LATENCY_MS: Final = "jagarupa.latency_ms"
JAGARUPA_SAFETY_BLOCKED: Final = "jagarupa.safety.blocked"
JAGARUPA_SAFETY_STAGE: Final = "jagarupa.safety.stage"
JAGARUPA_SAFETY_CATEGORY: Final = "jagarupa.safety.category"
JAGARUPA_LLM_DEPLOYMENT: Final = "jagarupa.llm.deployment"
JAGARUPA_USAGE_REASONING_TOKENS: Final = "jagarupa.usage.reasoning_tokens"
JAGARUPA_EVAL_RUN: Final = "jagarupa.eval_run"
JAGARUPA_GOLDEN_BRIEF: Final = "jagarupa.golden_brief"
JAGARUPA_QUOTA_WAIT_S: Final = "jagarupa.quota.wait_s"
JAGARUPA_SSE_CLOSE_REASON: Final = "jagarupa.sse.close_reason"
JAGARUPA_SCORE: Final = "jagarupa.score"
JAGARUPA_SLOP_SCORE: Final = "jagarupa.slop_score"
JAGARUPA_JUDGE: Final = "jagarupa.judge"
JAGARUPA_BORDERLINE: Final = "jagarupa.borderline"
JAGARUPA_ESCALATED: Final = "jagarupa.escalated"
JAGARUPA_HARD_GATES: Final = "jagarupa.hard_gates"
JAGARUPA_CALIBRATION: Final = "jagarupa.calibration"
JAGARUPA_MCP_TOOL: Final = "jagarupa.mcp.tool"
JAGARUPA_MCP_CALLER_CLASS: Final = "jagarupa.mcp.caller_class"
JAGARUPA_MCP_FALLBACK: Final = "jagarupa.mcp.fallback"
JAGARUPA_MCP_ERROR_CODE: Final = "jagarupa.mcp.error_code"
JAGARUPA_MCP_RESULT_COUNT: Final = "jagarupa.mcp.result_count"
JAGARUPA_RULES_FINGERPRINT: Final = "jagarupa.rules.fingerprint"
JAGARUPA_RULES_PACK_COUNT: Final = "jagarupa.rules.pack_count"
JAGARUPA_RULES_FINDINGS_BLOCKER: Final = "jagarupa.rules.findings.blocker"
JAGARUPA_RULES_LLM_STATUS: Final = "jagarupa.rules.llm.status"
JAGARUPA_PLAYBOOK_STATUS: Final = "jagarupa.playbook.status"
JAGARUPA_APPROVAL_ID: Final = "jagarupa.approval.id"
JAGARUPA_APPROVAL_STATE: Final = "jagarupa.approval.state"
JAGARUPA_AUDIT_SEQ: Final = "jagarupa.audit.seq"
JAGARUPA_AUDIT_CHAIN_OK: Final = "jagarupa.audit.chain_ok"
JAGARUPA_LIBRARY_ASSETS: Final = "jagarupa.library.assets"
JAGARUPA_BRANDKIT_VERSION: Final = "jagarupa.brandkit.version"
JAGARUPA_PLAN: Final = "jagarupa.plan"
JAGARUPA_PLAN_ITEM: Final = "jagarupa.plan_item"
JAGARUPA_APPROVAL: Final = "jagarupa.approval"
JAGARUPA_STATE: Final = "jagarupa.state"
JAGARUPA_ACTION: Final = "jagarupa.action"
JAGARUPA_ROUND: Final = "jagarupa.round"
JAGARUPA_OPEN_ITEMS: Final = "jagarupa.open_items"
JAGARUPA_WAIT_SECONDS: Final = "jagarupa.wait_seconds"
JAGARUPA_RECORDS: Final = "jagarupa.records"
JAGARUPA_MODE: Final = "jagarupa.mode"
JAGARUPA_STATUS: Final = "jagarupa.status"
JAGARUPA_SEQ: Final = "jagarupa.seq"
JAGARUPA_DEMO_REFUSED: Final = "jagarupa.demo_refused"
JAGARUPA_CREDITS: Final = "jagarupa.credits"
JAGARUPA_QUEUE_POSITION: Final = "jagarupa.queue_position"
JAGARUPA_DEMO: Final = "jagarupa.demo"
JAGARUPA_GATE_VERSION: Final = "jagarupa.gate_version"
JAGARUPA_REASON_CODE: Final = "jagarupa.reason_code"
JAGARUPA_USAGE_CALLS: Final = "jagarupa.usage.calls"
JAGARUPA_LLM_FALLBACK: Final = "jagarupa.llm.fallback"
JAGARUPA_ATTEMPT: Final = "jagarupa.attempt"
JAGARUPA_LOOP_CAP: Final = "jagarupa.loop_cap"
JAGARUPA_HOOK: Final = "jagarupa.hook"
JAGARUPA_PRESET: Final = "jagarupa.preset"
JAGARUPA_DEGRADED: Final = "jagarupa.degraded"
JAGARUPA_FINDINGS: Final = "jagarupa.findings"
JAGARUPA_CHANNEL: Final = "jagarupa.channel"
JAGARUPA_GENERATION_MODE: Final = "jagarupa.generation_mode"
JAGARUPA_CATALOG_VERSION: Final = "jagarupa.catalog_version"
JAGARUPA_RULES_RULE_COUNT: Final = "jagarupa.rules.rule_count"
JAGARUPA_RULES_UNRESOLVED: Final = "jagarupa.rules.unresolved"
JAGARUPA_RULES_FINDINGS_MAJOR: Final = "jagarupa.rules.findings.major"
JAGARUPA_RULES_FINDINGS_MINOR: Final = "jagarupa.rules.findings.minor"
JAGARUPA_RULES_FINDINGS_INFO: Final = "jagarupa.rules.findings.info"
JAGARUPA_PLAYBOOK_KNOWLEDGE_BASE: Final = "jagarupa.playbook.knowledge_base"
JAGARUPA_PLAYBOOK_EFFORT: Final = "jagarupa.playbook.effort"
JAGARUPA_PLAYBOOK_MODE: Final = "jagarupa.playbook.mode"
JAGARUPA_PLAYBOOK_FALLBACK: Final = "jagarupa.playbook.fallback"
JAGARUPA_PLAYBOOK_DOCUMENTS: Final = "jagarupa.playbook.documents"
JAGARUPA_PLAYBOOK_DROPPED: Final = "jagarupa.playbook.dropped"
JAGARUPA_PLAYBOOK_RULE_COUNT: Final = "jagarupa.playbook.rule_count"
JAGARUPA_PLAYBOOK_QUESTION_LENGTH: Final = "jagarupa.playbook.question_length"
JAGARUPA_PLAYBOOK_CITATIONS: Final = "jagarupa.playbook.citations"
JAGARUPA_PLAYBOOK_TOOL_CALLS: Final = "jagarupa.playbook.tool_calls"
JAGARUPA_PLAYBOOK_TOOL_REFUSED: Final = "jagarupa.playbook.tool_refused"
JAGARUPA_PLAYBOOK_NOTICES: Final = "jagarupa.playbook.notices"
JAGARUPA_LOCALE: Final = "jagarupa.locale"
JAGARUPA_ITEMS: Final = "jagarupa.items"
IMAGE_ENGINE_ID: Final = "image.engine_id"
IMAGE_MODEL: Final = "image.model"
IMAGE_PROVIDER: Final = "image.provider"
IMAGE_DEPLOYMENT: Final = "image.deployment"
IMAGE_REGION: Final = "image.region"
IMAGE_OPERATION: Final = "image.operation"
IMAGE_QUALITY: Final = "image.quality"
IMAGE_SIZE_REQUESTED: Final = "image.size_requested"
IMAGE_SIZE_DELIVERED: Final = "image.size_delivered"
IMAGE_REFERENCE_COUNT: Final = "image.reference_count"
IMAGE_MASKED: Final = "image.masked"
IMAGE_FALLBACK_FROM: Final = "image.fallback_from"
IMAGE_COST_USD_EST: Final = "image.cost_usd_est"
IMAGE_COST_USD: Final = "image.cost_usd"
IMAGE_THROTTLED: Final = "image.throttled"
IMAGE_SAFETY_ACTION: Final = "image.safety_action"
GEN_AI_REQUEST_MODEL: Final = "gen_ai.request.model"
GEN_AI_REQUEST_REASONING_EFFORT: Final = "gen_ai.request.reasoning_effort"
GEN_AI_USAGE_INPUT_TOKENS: Final = "gen_ai.usage.input_tokens"
GEN_AI_USAGE_OUTPUT_TOKENS: Final = "gen_ai.usage.output_tokens"
GEN_AI_OPERATION_NAME: Final = "gen_ai.operation.name"
GEN_AI_AGENT_NAME: Final = "gen_ai.agent.name"
GEN_AI_TOOL_NAME: Final = "gen_ai.tool.name"

# name: (type, sensitivity)
ATTRIBUTES: Final[dict[str, tuple[str, str]]] = {
    "jagarupa.tenant": ("string", "id"),
    "jagarupa.run": ("string", "id"),
    "jagarupa.run_kind": ("string", "enum"),
    "jagarupa.outcome": ("string", "enum"),
    "jagarupa.step": ("string", "enum"),
    "jagarupa.stage": ("string", "enum"),
    "jagarupa.engine": ("string", "enum"),
    "jagarupa.loop": ("int", "metric"),
    "jagarupa.verdict": ("string", "enum"),
    "jagarupa.rule_ids": ("string[]", "enum"),
    "jagarupa.cost_usd": ("double", "metric"),
    "jagarupa.cost_source": ("string", "enum"),
    "jagarupa.cost_usd_total": ("double", "metric"),
    "jagarupa.latency_ms": ("int", "metric"),
    "jagarupa.safety.blocked": ("bool", "enum"),
    "jagarupa.safety.stage": ("string", "enum"),
    "jagarupa.safety.category": ("string", "enum"),
    "jagarupa.llm.deployment": ("string", "enum"),
    "jagarupa.usage.reasoning_tokens": ("int", "metric"),
    "jagarupa.eval_run": ("string", "id"),
    "jagarupa.golden_brief": ("string", "id"),
    "jagarupa.quota.wait_s": ("double", "metric"),
    "jagarupa.sse.close_reason": ("string", "enum"),
    "jagarupa.score": ("double", "metric"),
    "jagarupa.slop_score": ("double", "metric"),
    "jagarupa.judge": ("string", "enum"),
    "jagarupa.borderline": ("bool", "enum"),
    "jagarupa.escalated": ("bool", "enum"),
    "jagarupa.hard_gates": ("string[]", "enum"),
    "jagarupa.calibration": ("string", "enum"),
    "jagarupa.mcp.tool": ("string", "enum"),
    "jagarupa.mcp.caller_class": ("string", "enum"),
    "jagarupa.mcp.fallback": ("bool", "enum"),
    "jagarupa.mcp.error_code": ("string", "enum"),
    "jagarupa.mcp.result_count": ("int", "metric"),
    "jagarupa.rules.fingerprint": ("string", "id"),
    "jagarupa.rules.pack_count": ("int", "metric"),
    "jagarupa.rules.findings.blocker": ("int", "metric"),
    "jagarupa.rules.llm.status": ("string", "enum"),
    "jagarupa.playbook.status": ("string", "enum"),
    "jagarupa.approval.id": ("string", "id"),
    "jagarupa.approval.state": ("string", "enum"),
    "jagarupa.audit.seq": ("int", "metric"),
    "jagarupa.audit.chain_ok": ("bool", "enum"),
    "jagarupa.library.assets": ("int", "metric"),
    "jagarupa.brandkit.version": ("int", "metric"),
    "jagarupa.plan": ("string", "id"),
    "jagarupa.plan_item": ("string", "id"),
    "jagarupa.approval": ("string", "id"),
    "jagarupa.state": ("string", "enum"),
    "jagarupa.action": ("string", "enum"),
    "jagarupa.round": ("int", "metric"),
    "jagarupa.open_items": ("int", "metric"),
    "jagarupa.wait_seconds": ("double", "metric"),
    "jagarupa.records": ("int", "metric"),
    "jagarupa.mode": ("string", "enum"),
    "jagarupa.status": ("string", "enum"),
    "jagarupa.seq": ("int", "metric"),
    "jagarupa.demo_refused": ("bool", "enum"),
    "jagarupa.credits": ("int", "metric"),
    "jagarupa.queue_position": ("int", "metric"),
    "jagarupa.demo": ("bool", "enum"),
    "jagarupa.gate_version": ("string", "enum"),
    "jagarupa.reason_code": ("string", "enum"),
    "jagarupa.usage.calls": ("int", "metric"),
    "jagarupa.llm.fallback": ("bool", "enum"),
    "jagarupa.attempt": ("int", "metric"),
    "jagarupa.loop_cap": ("int", "metric"),
    "jagarupa.hook": ("string", "enum"),
    "jagarupa.preset": ("string", "enum"),
    "jagarupa.degraded": ("bool", "enum"),
    "jagarupa.findings": ("int", "metric"),
    "jagarupa.channel": ("string", "enum"),
    "jagarupa.generation_mode": ("string", "enum"),
    "jagarupa.catalog_version": ("string", "enum"),
    "jagarupa.rules.rule_count": ("int", "metric"),
    "jagarupa.rules.unresolved": ("int", "metric"),
    "jagarupa.rules.findings.major": ("int", "metric"),
    "jagarupa.rules.findings.minor": ("int", "metric"),
    "jagarupa.rules.findings.info": ("int", "metric"),
    "jagarupa.playbook.knowledge_base": ("string", "enum"),
    "jagarupa.playbook.effort": ("string", "enum"),
    "jagarupa.playbook.mode": ("string", "enum"),
    "jagarupa.playbook.fallback": ("string", "enum"),
    "jagarupa.playbook.documents": ("int", "metric"),
    "jagarupa.playbook.dropped": ("int", "metric"),
    "jagarupa.playbook.rule_count": ("int", "metric"),
    "jagarupa.playbook.question_length": ("int", "metric"),
    "jagarupa.playbook.citations": ("int", "metric"),
    "jagarupa.playbook.tool_calls": ("int", "metric"),
    "jagarupa.playbook.tool_refused": ("int", "metric"),
    "jagarupa.playbook.notices": ("string[]", "enum"),
    "jagarupa.locale": ("string", "enum"),
    "jagarupa.items": ("int", "metric"),
    "image.engine_id": ("string", "enum"),
    "image.model": ("string", "enum"),
    "image.provider": ("string", "enum"),
    "image.deployment": ("string", "enum"),
    "image.region": ("string", "enum"),
    "image.operation": ("string", "enum"),
    "image.quality": ("string", "enum"),
    "image.size_requested": ("string", "enum"),
    "image.size_delivered": ("string", "enum"),
    "image.reference_count": ("int", "metric"),
    "image.masked": ("bool", "enum"),
    "image.fallback_from": ("string", "enum"),
    "image.cost_usd_est": ("double", "metric"),
    "image.cost_usd": ("double", "metric"),
    "image.throttled": ("bool", "enum"),
    "image.safety_action": ("string", "enum"),
    "gen_ai.request.model": ("string", "enum"),
    "gen_ai.request.reasoning_effort": ("string", "enum"),
    "gen_ai.usage.input_tokens": ("int", "metric"),
    "gen_ai.usage.output_tokens": ("int", "metric"),
    "gen_ai.operation.name": ("string", "enum"),
    "gen_ai.agent.name": ("string", "enum"),
    "gen_ai.tool.name": ("string", "enum"),
}

# deprecated alias: canonical name
DEPRECATED: Final[dict[str, str]] = {
    "jagarupa.tenant_id": "jagarupa.tenant",
    "jagarupa.tenant.id": "jagarupa.tenant",
    "jagarupa.run_id": "jagarupa.run",
    "jagarupa.run.id": "jagarupa.run",
    "jagarupa.iteration": "jagarupa.loop",
    "jagarupa.cost": "jagarupa.cost_usd",
    "jagarupa.cost_usd_est": "jagarupa.cost_usd",
    "jagarupa.cost_usd_est_total": "jagarupa.cost_usd_total",
    "jagarupa.loop.exit_reason": "jagarupa.outcome",
    "jagarupa.guardian.score": "jagarupa.score",
    "jagarupa.slop.score": "jagarupa.slop_score",
    "jagarupa.judge.escalated": "jagarupa.escalated",
    "jagarupa.image.deployment": "image.deployment",
    "jagarupa.image.latency_ms": "jagarupa.latency_ms",
}

FORBIDDEN_NAMES: Final[frozenset[str]] = frozenset(
    {
        "jagarupa.tier",
        "jagarupa.tier_id",
        "jagarupa.bank",
    }
)

FORBIDDEN_FRAGMENTS: Final[tuple[str, ...]] = (
    "text",
    "prompt",
    "transcript",
    "email",
    "phone",
    "token",
    "sas",
    "url",
    "caption",
    "copy_body",
)
