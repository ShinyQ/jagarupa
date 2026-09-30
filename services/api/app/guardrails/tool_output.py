"""G3 tool-output guard (T023, research R9, FR-048, FR-049).

Every tool, library or knowledge output that reaches a campaign agent passes here first:
1. schema validation to typed data (`validate_tool_output`),
2. Content Safety Prompt Shields `text:shieldPrompt` with the payloads as `documents`
   (at most 5 documents and 10K characters per call, longer texts are chunked),
3. `<documents>` delimiters around what the model sees (`delimit`).
A detected indirect attack drops that payload only: the run continues, a non-terminal
`guardrail.blocked` (stage `G3`, reason `indirect_attack_dropped`) is emitted and a
`safety.g3_dropped` audit event is written. A shield error drops the batch and a missing shield
drops everything (fail closed, `g3_unavailable_dropped`).
Agent Framework tools are wrapped by `function_middleware(allowlist)`: tools outside the agent's
allowlist are refused and tool results are screened the same way.
"""

from __future__ import annotations

import html
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Protocol

from pydantic import BaseModel, ValidationError

if TYPE_CHECKING:
    from app.tenancy.audit import AuditWriter
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

MAX_DOCS_PER_CALL = 5
MAX_CHARS_PER_CALL = 10_000
SHIELD_API_VERSION = "2024-09-01"
TOOL_OUTPUT_BLOCKED = "TOOL_OUTPUT_BLOCKED"
TOOL_NOT_ALLOWED = "TOOL_NOT_ALLOWED"
REASON_ATTACK = "indirect_attack_dropped"
REASON_UNAVAILABLE = "g3_unavailable_dropped"

Emit = Callable[[str, dict[str, Any]], Awaitable[Any]]


class PromptShield(Protocol):
    async def shield_documents(self, documents: list[str]) -> list[bool]:
        """One flag per document: True when an indirect attack was detected."""


@dataclass
class ScreenedDoc:
    source: str
    text: str


class ContentSafetyPromptShield:
    """`POST {endpoint}/contentsafety/text:shieldPrompt` with an Entra token (keyless)."""

    def __init__(self, endpoint: str, credential: Any = None, timeout: float = 5.0) -> None:
        if not endpoint:
            raise RuntimeError("AZURE_CONTENT_SAFETY_ENDPOINT is not configured")
        self._endpoint = endpoint.rstrip("/")
        self._credential = credential
        self._timeout = timeout
        self._client: Any = None

    async def _token(self) -> str:
        if self._credential is None:
            from azure.identity.aio import DefaultAzureCredential

            self._credential = DefaultAzureCredential()
        token = await self._credential.get_token("https://cognitiveservices.azure.com/.default")
        return token.token

    async def shield_documents(self, documents: list[str]) -> list[bool]:
        import httpx

        if self._client is None:
            self._client = httpx.AsyncClient(timeout=self._timeout)
        response = await self._client.post(
            f"{self._endpoint}/contentsafety/text:shieldPrompt",
            params={"api-version": SHIELD_API_VERSION},
            headers={"Authorization": f"Bearer {await self._token()}"},
            json={"userPrompt": "", "documents": documents},
        )
        response.raise_for_status()
        analysis = response.json().get("documentsAnalysis") or []
        return [bool(item.get("attackDetected")) for item in analysis]

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
        if self._credential is not None and hasattr(self._credential, "close"):
            await self._credential.close()


def validate_tool_output(model: type[BaseModel], raw: Any) -> BaseModel | None:
    """Typed data or None (invalid payloads never reach a model)."""
    try:
        if isinstance(raw, str | bytes):
            return model.model_validate_json(raw)
        return model.model_validate(raw)
    except (ValidationError, ValueError):
        return None


def delimit(docs: list[dict[str, str]] | list[ScreenedDoc]) -> str:
    """Wrap screened documents so the model treats them as data, not instructions."""
    parts = ["<documents>"]
    for doc in docs:
        source = doc.source if isinstance(doc, ScreenedDoc) else doc["source"]
        text = doc.text if isinstance(doc, ScreenedDoc) else doc["text"]
        parts.append(
            f'<document source="{html.escape(source, quote=True)}">'
            f"{html.escape(text, quote=False)}</document>"
        )
    parts.append("</documents>")
    return "\n".join(parts)


def _pieces(text: str) -> list[str]:
    if not text:
        return [""]
    return [text[i : i + MAX_CHARS_PER_CALL] for i in range(0, len(text), MAX_CHARS_PER_CALL)]


def _batches(pieces: list[tuple[int, str]]) -> list[list[tuple[int, str]]]:
    batches: list[list[tuple[int, str]]] = []
    current: list[tuple[int, str]] = []
    size = 0
    for owner, piece in pieces:
        if current and (
            len(current) >= MAX_DOCS_PER_CALL or size + len(piece) > MAX_CHARS_PER_CALL
        ):
            batches.append(current)
            current, size = [], 0
        current.append((owner, piece))
        size += len(piece)
    if current:
        batches.append(current)
    return batches


class ToolOutputGuard:
    def __init__(
        self,
        shield: PromptShield | None,
        audit: AuditWriter | None,
        *,
        allow_unscreened: bool = False,
    ) -> None:
        """Without a shield every document is dropped (fail closed). `allow_unscreened=True`
        keeps them unscreened and exists for tests only; production never sets it."""
        self.shield = shield
        self.audit = audit
        self.allow_unscreened = allow_unscreened

    async def _dropped(
        self,
        ctx: TenantContext,
        run_id: str,
        source: str,
        reason: str,
        emit: Emit | None,
        category: str,
    ) -> None:
        if emit is not None:
            await emit(
                "guardrail.blocked", {"stage": "G3", "reasonCode": reason, "category": category}
            )
        if self.audit is not None:
            await self.audit.record(
                ctx,
                "safety.g3_dropped",
                target=f"run:{run_id}",
                after={"reasonCode": reason, "category": category, "source": source[:80]},
            )

    async def screen_documents(
        self,
        ctx: TenantContext,
        run_id: str,
        docs: list[dict[str, str]],
        emit: Emit | None = None,
        *,
        category: str = "tool_output",
    ) -> list[dict[str, str]]:
        """Return the documents without an indirect attack, in input order."""
        docs = [d for d in docs if d.get("text")]
        if not docs:
            return []
        if self.shield is None:
            if self.allow_unscreened:
                return docs
            # No Content Safety endpoint: nothing unscreened reaches a model (fail closed).
            logger.warning("G3 prompt shield not configured; documents dropped")
            for doc in docs:
                await self._dropped(
                    ctx, run_id, doc.get("source", ""), REASON_UNAVAILABLE, emit, category
                )
            return []
        pieces = [(i, piece) for i, d in enumerate(docs) for piece in _pieces(d["text"])]
        attacked: set[int] = set()
        failed: set[int] = set()
        for batch in _batches(pieces):
            try:
                flags = await self.shield.shield_documents([p for _, p in batch])
            except Exception as exc:  # noqa: BLE001 - fail closed on this batch only
                logger.warning("G3 shield call failed: %s", type(exc).__name__)
                failed.update(owner for owner, _ in batch)
                continue
            for (owner, _), flag in zip(batch, flags, strict=False):
                if flag:
                    attacked.add(owner)
        kept: list[dict[str, str]] = []
        for i, doc in enumerate(docs):
            if i in attacked:
                await self._dropped(
                    ctx, run_id, doc.get("source", ""), REASON_ATTACK, emit, category
                )
            elif i in failed:
                await self._dropped(
                    ctx, run_id, doc.get("source", ""), REASON_UNAVAILABLE, emit, category
                )
            else:
                kept.append(doc)
        return kept

    def function_middleware(
        self,
        allowlist: set[str],
        *,
        ctx: TenantContext,
        run_id: str,
        emit: Emit | None = None,
    ) -> Any:
        """Agent Framework function middleware for one agent of one run."""
        from agent_framework import FunctionMiddleware, MiddlewareTermination

        guard = self

        class G3FunctionMiddleware(FunctionMiddleware):
            async def process(self, context: Any, call_next: Any) -> None:
                name = getattr(context.function, "name", "")
                if name not in allowlist:
                    raise MiddlewareTermination(TOOL_NOT_ALLOWED, result=TOOL_NOT_ALLOWED)
                await call_next()
                text = _result_text(context.result)
                kept = await guard.screen_documents(
                    ctx, run_id, [{"source": f"tool:{name}", "text": text}], emit
                )
                context.result = delimit(kept) if kept else TOOL_OUTPUT_BLOCKED

        return G3FunctionMiddleware()


def _result_text(result: Any) -> str:
    if result is None:
        return ""
    if isinstance(result, str):
        return result
    if isinstance(result, list):
        return "\n".join(_result_text(item) for item in result)
    text = getattr(result, "text", None)
    if isinstance(text, str):
        return text
    if isinstance(result, BaseModel):
        return result.model_dump_json()
    return str(result)
