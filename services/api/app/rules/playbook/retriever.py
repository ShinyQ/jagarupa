"""`PlaybookRetriever` over the shared Foundry IQ knowledge base `kb-umkm-playbook` (T067).

- `guidance_for_findings`: one extractive retrieve at effort `minimal` (no model) per stage for at
  most 5 distinct rule ids (one intent each), passages filtered to headings tagged with the rule
  id and to the run's resolved rule set, at most 3 citations per rule id, G3 screened, cached 24
  hours per `(ruleId, playbookVersion)` in memory (platform content only, safe across tenants),
  10 s timeout; any failure returns `degraded` and the caller continues without guidance.
- `retrieve`: "Tanya aturan" direct mode at effort `low`; when the KB model path fails (spike S4
  cross-region connection, `kb-model` throttling, preview API rejected) it retries once at
  `minimal` and records `ga_minimal` (latched for 15 minutes).
Queries carry rule ids or the seller's own question only, never tenant ids or tenant data (FR-086).
Guidance is advisory: this module never reads or writes findings beyond their `ruleId`.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import TYPE_CHECKING, Any, Protocol

from pydantic import BaseModel

from app.core.ids import iso, ulid
from app.rules.playbook import telemetry
from app.rules.playbook.citations import parse_retrieve_response
from app.rules.playbook.manifest import ManifestCache
from app.rules.playbook.models import (
    MAX_CITATIONS_PER_RULE,
    MAX_RULE_IDS,
    RULE_ID,
    Effort,
    Passage,
    PlaybookCitation,
    PlaybookGuidance,
    PlaybookGuidanceItem,
    PlaybookUnavailable,
    RetrievalResult,
)
from app.rules.playbook.screening import screen_passages

if TYPE_CHECKING:
    from app.guardrails.tool_output import ToolOutputGuard

logger = logging.getLogger(__name__)

CACHE_TTL_SECONDS = 24 * 3600.0
GA_MINIMAL_LATCH_SECONDS = 15 * 60.0
GUIDANCE_MAX_DOCUMENTS = MAX_RULE_IDS * MAX_CITATIONS_PER_RULE
ASK_MAX_DOCUMENTS = 8
PLAYBOOK_USAGE_TYPE = "playbook_usage"


class KnowledgeBaseClient(Protocol):
    async def retrieve(self, body: dict[str, Any]) -> Mapping[str, Any]:
        """One `POST /knowledgebases/{kb}/retrieve`; returns the REST JSON (camelCase)."""


class AzureKnowledgeBaseClient:
    """aio `KnowledgeBaseRetrievalClient` (azure-search-documents 12.1.0b2, API
    2026-08-01-preview) with the api managed identity (keyless)."""

    def __init__(self, endpoint: str, knowledge_base: str, credential: Any = None) -> None:
        if not endpoint:
            raise RuntimeError("AZURE_SEARCH_ENDPOINT is not configured")
        self._endpoint = endpoint
        self._kb = knowledge_base
        self._credential = credential
        self._client: Any = None

    def _get(self) -> Any:
        if self._client is None:
            from azure.search.documents.knowledgebases.aio import KnowledgeBaseRetrievalClient

            if self._credential is None:
                from azure.identity.aio import DefaultAzureCredential

                self._credential = DefaultAzureCredential()
            self._client = KnowledgeBaseRetrievalClient(
                self._endpoint, self._credential, knowledge_base_name=self._kb
            )
        return self._client

    async def retrieve(self, body: dict[str, Any]) -> Mapping[str, Any]:
        result = await self._get().retrieve(body)
        as_dict = getattr(result, "as_dict", None)
        return as_dict() if callable(as_dict) else dict(result)

    async def close(self) -> None:
        if self._client is not None:
            await self._client.close()
        if self._credential is not None and hasattr(self._credential, "close"):
            await self._credential.close()


def minimal_body(searches: Sequence[str], max_documents: int) -> dict[str, Any]:
    """Effort `minimal`: explicit intents, no query planning model."""
    return {
        "intents": [{"type": "semantic", "search": s} for s in searches],
        "retrievalReasoningEffort": {"kind": "minimal"},
        "outputMode": "extractiveData",
        "maxOutputDocuments": max_documents,
        "includeActivity": False,
    }


def low_body(question: str, max_documents: int = ASK_MAX_DOCUMENTS) -> dict[str, Any]:
    return {
        "messages": [{"role": "user", "content": [{"type": "text", "text": question}]}],
        "retrievalReasoningEffort": {"kind": "low"},
        "outputMode": "extractiveData",
        "maxOutputDocuments": max_documents,
        "includeActivity": False,
    }


def finding_rule_id(finding: Any) -> str | None:
    if isinstance(finding, Mapping):
        value = finding.get("ruleId")
    elif isinstance(finding, BaseModel):
        value = getattr(finding, "ruleId", None) or getattr(finding, "rule_id", None)
    else:
        value = getattr(finding, "ruleId", None)
    return value if isinstance(value, str) and RULE_ID.match(value) else None


class PlaybookRetriever:
    def __init__(
        self,
        kb: KnowledgeBaseClient,
        manifest: ManifestCache,
        guard: ToolOutputGuard,
        *,
        enabled: bool = True,
        knowledge_base: str = "kb-umkm-playbook",
        timeout: float = 10.0,
        ask_timeout: float = 20.0,
        cache_ttl: float = CACHE_TTL_SECONDS,
        clock: Callable[[], float] = time.monotonic,
        usage: Any = None,
    ) -> None:
        self.kb = kb
        self.manifest = manifest
        self.guard = guard
        self.enabled = enabled
        self.knowledge_base = knowledge_base
        self.timeout = timeout
        self.ask_timeout = ask_timeout
        self.cache_ttl = cache_ttl
        self.clock = clock
        self.usage = usage
        self._cache: dict[tuple[str, str], tuple[float, list[PlaybookCitation]]] = {}
        self._ga_minimal_until = 0.0

    # Cache ------------------------------------------------------------------------------

    def _cached(self, rule_id: str, version: str) -> list[PlaybookCitation] | None:
        hit = self._cache.get((rule_id, version))
        if hit is None:
            return None
        expires, citations = hit
        if self.clock() >= expires:
            self._cache.pop((rule_id, version), None)
            return None
        return citations

    def _store(self, rule_id: str, version: str, citations: list[PlaybookCitation]) -> None:
        self._cache[(rule_id, version)] = (self.clock() + self.cache_ttl, citations)

    @property
    def ga_minimal(self) -> bool:
        return self.clock() < self._ga_minimal_until

    async def playbook_version(self) -> str | None:
        try:
            return await self.manifest.version()
        except PlaybookUnavailable:
            return None

    async def _usage(self, ctx: Any, *, operation: str, effort: str, documents: int) -> None:
        if self.usage is None or ctx is None:
            return
        try:
            await self.usage.add(
                ctx,
                {
                    "id": f"pu-{ulid()}",
                    "type": PLAYBOOK_USAGE_TYPE,
                    "operation": operation,
                    "knowledgeBase": self.knowledge_base,
                    "effort": effort,
                    "documents": documents,
                    "credits": 0,
                    "createdAt": iso(),
                },
            )
        except Exception as exc:  # noqa: BLE001 - usage never breaks guidance
            logger.warning("playbook usage write failed: %s", type(exc).__name__)

    # Guidance for findings --------------------------------------------------------------

    async def guidance_for_findings(
        self,
        ctx: Any,
        findings: Sequence[Mapping[str, Any] | BaseModel],
        stage: str,
        *,
        resolved_rule_ids: Iterable[str] | None = None,
        run_id: str | None = None,
    ) -> PlaybookGuidance:
        """Cited guidance per rule id of `findings`. Never raises; never changes findings."""
        if not self.enabled:
            return PlaybookGuidance.disabled()
        started = self.clock()
        resolved = set(resolved_rule_ids) if resolved_rule_ids is not None else None
        rule_ids: list[str] = []
        for finding in findings:
            rule_id = finding_rule_id(finding)
            if rule_id is None or rule_id in rule_ids:
                continue
            if resolved is not None and rule_id not in resolved:
                continue
            rule_ids.append(rule_id)
            if len(rule_ids) >= MAX_RULE_IDS:
                break
        allowed = resolved if resolved is not None else set(rule_ids)
        with telemetry.span(
            "retrieve",
            tenant=getattr(ctx, "tenant_id", None),
            run=run_id,
            stage=stage,
            knowledge_base=self.knowledge_base,
            effort="minimal",
            rule_count=len(rule_ids),
        ) as current:
            try:
                guidance = await asyncio.wait_for(
                    self._guidance(ctx, rule_ids, allowed, run_id), timeout=self.timeout
                )
            except Exception as exc:  # noqa: BLE001 - degraded, the run continues (FR-076)
                reason = getattr(exc, "reason", None) or type(exc).__name__
                logger.warning("playbook guidance degraded: %s", reason)
                telemetry.set_attrs(current, status="degraded", reason_code=str(reason))
                return PlaybookGuidance.degraded(latency_ms=self._ms(started))
            guidance.latencyMs = self._ms(started)
            telemetry.set_attrs(
                current,
                status=guidance.status,
                mode=guidance.mode,
                dropped=guidance.droppedForSafety,
                documents=sum(len(i.citations) for i in guidance.items),
            )
            return guidance

    def _ms(self, started: float) -> int:
        return max(int((self.clock() - started) * 1000), 0)

    async def _guidance(
        self, ctx: Any, rule_ids: list[str], allowed: set[str], run_id: str | None
    ) -> PlaybookGuidance:
        version = await self.manifest.version()
        mode = "ga_minimal" if self.ga_minimal else "minimal"
        if not rule_ids:
            return PlaybookGuidance(status="ok", mode=mode, playbookVersion=version)
        found: dict[str, list[PlaybookCitation]] = {}
        missing: list[str] = []
        for rule_id in rule_ids:
            cached = self._cached(rule_id, version)
            if cached is None:
                missing.append(rule_id)
            else:
                found[rule_id] = cached
        dropped = 0
        if missing:
            data = await self.kb.retrieve(minimal_body(missing, GUIDANCE_MAX_DOCUMENTS))
            passages = parse_retrieve_response(data)
            passages = [p for p in passages if any(r in allowed for r in p.rule_ids)]
            kept, dropped = await screen_passages(self.guard, ctx, passages, run_id=run_id or "")
            await self._usage(ctx, operation="guidance", effort="minimal", documents=len(kept))
            for rule_id in missing:
                citations = [p.citation(version) for p in kept if rule_id in p.rule_ids][
                    :MAX_CITATIONS_PER_RULE
                ]
                found[rule_id] = citations
                # Screening failures are not cached: the next stage retries them.
                if not dropped:
                    self._store(rule_id, version, citations)
        items = [
            PlaybookGuidanceItem(ruleId=r, citations=found[r]) for r in rule_ids if found.get(r)
        ]
        status = "reused" if not missing else "ok"
        return PlaybookGuidance(
            status=status,
            mode=mode,
            playbookVersion=version,
            items=items,
            droppedForSafety=dropped,
        )

    # Direct retrieval ("Tanya aturan") --------------------------------------------------

    async def retrieve(
        self, query: str, effort: Effort = "low", *, ctx: Any = None
    ) -> list[PlaybookCitation]:
        return (await self.retrieve_detailed(query, effort, ctx=ctx)).citations

    async def retrieve_detailed(
        self, query: str, effort: Effort = "low", *, ctx: Any = None
    ) -> RetrievalResult:
        """Screened citations for the seller's question; raises `PlaybookUnavailable` when the
        knowledge base cannot answer at all (the ask maps it to `ASK_UNAVAILABLE`)."""
        if not self.enabled:
            raise PlaybookUnavailable("disabled")
        started = self.clock()
        with telemetry.span(
            "retrieve",
            tenant=getattr(ctx, "tenant_id", None),
            stage="ask",
            knowledge_base=self.knowledge_base,
            effort=effort,
        ) as current:
            try:
                version = await self.manifest.version()
            except PlaybookUnavailable:
                telemetry.set_attrs(current, status="degraded", reason_code="manifest")
                raise
            used = effort
            data: Mapping[str, Any] | None = None
            if effort == "low" and not self.ga_minimal:
                try:
                    data = await asyncio.wait_for(
                        self.kb.retrieve(low_body(query)), timeout=self.ask_timeout
                    )
                except Exception as exc:  # noqa: BLE001 - S4 fallback below
                    logger.warning("playbook retrieve low failed: %s", type(exc).__name__)
                    self._ga_minimal_until = self.clock() + GA_MINIMAL_LATCH_SECONDS
            if data is None:
                used = "ga_minimal" if effort == "low" else "minimal"
                try:
                    data = await asyncio.wait_for(
                        self.kb.retrieve(minimal_body([query], ASK_MAX_DOCUMENTS)),
                        timeout=self.timeout,
                    )
                except Exception as exc:  # noqa: BLE001 - the KB is unavailable
                    logger.warning("playbook retrieve minimal failed: %s", type(exc).__name__)
                    telemetry.set_attrs(current, status="degraded", fallback=used)
                    raise PlaybookUnavailable("retrieve_failed") from exc
            passages: list[Passage] = parse_retrieve_response(data)
            kept, dropped = await screen_passages(self.guard, ctx, passages)
            await self._usage(ctx, operation="ask", effort=used, documents=len(kept))
            telemetry.set_attrs(
                current,
                status="ok",
                fallback=used if used == "ga_minimal" else None,
                documents=len(kept),
                dropped=dropped,
            )
            logger.debug("playbook retrieve %s in %d ms", used, self._ms(started))
            return RetrievalResult(
                citations=[p.citation(version) for p in kept],
                mode=used,  # type: ignore[arg-type]
                dropped=dropped,
                playbook_version=version,
            )

    async def close(self) -> None:
        for client in (self.kb, self.manifest):
            closer = getattr(client, "close", None)
            if closer is not None:
                await closer()
