"""Chat orchestration — agent resolution, message normalization, and SSE
streaming — extracted from the HTTP router so the endpoint stays thin.

The router only adapts HTTP (headers, StreamingResponse) and delegates the work
to :class:`ChatService`. Nothing here touches FastAPI request/response objects.
"""

from __future__ import annotations

import base64
import binascii
import json
import logging
import time
import uuid
from collections.abc import AsyncGenerator, Awaitable, Callable
from datetime import UTC, datetime

from agent_framework import Agent, Content, Message, UsageDetails, add_usage_details
from fastapi import HTTPException

from app.core.config import Settings

from .agent_registry import AgentRegistry
from .agent_service import create_agent, get_agent
from .schemas import ChatMessageContent, ChatRequest

logger = logging.getLogger(__name__)

# Type of the optional coroutine that persists a per-turn usage record.
UsageSink = Callable[[dict], Awaitable[None]]


# ── Attachment / message normalization ────────────────────────────────────────


def _default_filename(media_type: str | None) -> str:
    if media_type == "application/pdf":
        return "attachment.pdf"
    if media_type:
        subtype = media_type.split("/", 1)[-1].split("+", 1)[0] or "bin"
        return f"attachment.{subtype}"
    return "attachment.bin"


def _attachment_properties(part: ChatMessageContent, media_type: str | None) -> dict[str, str]:
    filename = part.resolved_filename or _default_filename(media_type)
    return {"filename": filename}


def _content_from_base64_payload(
    part: ChatMessageContent,
    payload: str,
    media_type: str,
) -> Content:
    data_uri = f"data:{media_type};base64,{payload}"
    return Content.from_uri(
        uri=data_uri,
        media_type=media_type,
        additional_properties=_attachment_properties(part, media_type),
    )


def _iter_parts(msg) -> list[ChatMessageContent]:
    """Return the attachment-aware parts list for a ChatMessage, in order."""
    if isinstance(msg.content, list):
        return list(msg.content)
    if msg.parts:
        return list(msg.parts)
    if isinstance(msg.content, str) and msg.content:
        return [ChatMessageContent(type="text", text=msg.content)]
    return []


def _attachment_to_content(part: ChatMessageContent, settings: Settings) -> Content | None:
    """Convert an image/file part to an agent-framework Content, or raise 400.

    Returns None when multimodal is disabled or the part has no usable payload.
    """
    if not settings.multimodal_enabled:
        raise HTTPException(
            status_code=400,
            detail="Attachments are disabled on the server (MULTIMODAL_ENABLED=false).",
        )

    media_type = part.resolved_media_type
    allowed = settings.allowed_mime_type_list
    if media_type and allowed and media_type not in allowed:
        raise HTTPException(
            status_code=400,
            detail=(f"Unsupported attachment type: {media_type!r}. Allowed: {', '.join(allowed)}"),
        )

    limit = settings.max_attachment_size_bytes

    encoded_data = part.data or part.image
    if encoded_data:
        # assistant-ui's data-stream runtime puts a full `data:<mime>;base64,<payload>`
        # URL here; plain base64 payloads are also supported for forward-compat.
        payload = encoded_data
        if payload.startswith("data:"):
            try:
                header, payload = payload.split(",", 1)
            except ValueError as exc:
                raise HTTPException(
                    status_code=400, detail="Invalid data URI in attachment"
                ) from exc
            if not media_type and ";" in header:
                media_type = header[len("data:") :].split(";", 1)[0] or None
        try:
            raw = base64.b64decode(payload, validate=False)
        except (ValueError, binascii.Error) as exc:
            raise HTTPException(
                status_code=400, detail=f"Invalid base64 attachment: {exc}"
            ) from exc
        if len(raw) > limit:
            raise HTTPException(
                status_code=413,
                detail=(
                    f"Attachment is {len(raw) / 1024 / 1024:.1f} MB, "
                    f"limit is {settings.max_attachment_size_mb} MB."
                ),
            )
        media_type = media_type or "application/octet-stream"
        return _content_from_base64_payload(part, payload, media_type)

    if part.url:
        # Data URI — decode to validate size; otherwise pass as remote URI.
        if part.url.startswith("data:"):
            try:
                header, b64 = part.url.split(",", 1)
                raw = base64.b64decode(b64, validate=False)
            except (ValueError, binascii.Error) as exc:
                raise HTTPException(status_code=400, detail=f"Invalid data URI: {exc}") from exc
            if not media_type and ";" in header:
                media_type = header[len("data:") :].split(";", 1)[0] or None
            if len(raw) > limit:
                raise HTTPException(
                    status_code=413,
                    detail=(
                        f"Attachment is {len(raw) / 1024 / 1024:.1f} MB, "
                        f"limit is {settings.max_attachment_size_mb} MB."
                    ),
                )
            media_type = media_type or "application/octet-stream"
            return _content_from_base64_payload(part, b64, media_type)
        return Content.from_uri(
            uri=part.url,
            media_type=media_type,
            additional_properties=_attachment_properties(part, media_type),
        )

    return None


def _normalize_messages(request: ChatRequest, settings: Settings) -> list[Message]:
    """Convert incoming chat messages to Agent Framework Message objects.

    Text parts are preserved verbatim. Image / file parts are decoded and
    validated against the multimodal settings, then attached alongside text
    in the same Message.
    """
    messages: list[Message] = []
    for msg in request.messages:
        parts = _iter_parts(msg)
        if not parts:
            continue

        contents: list[Content | str] = []
        for part in parts:
            part_type = (part.type or "text").lower()
            if part_type == "text":
                text = (part.text or "").strip()
                if text:
                    contents.append(text)
                continue
            if part_type in {"image", "file"} or part.url or part.data or part.image:
                attachment = _attachment_to_content(part, settings)
                if attachment is not None:
                    contents.append(attachment)

        if contents:
            messages.append(Message(msg.role, contents))

    return messages


# ── Tool-event serialization ──────────────────────────────────────────────────


def _stringify_tool_result(result: object) -> str:
    if result is None:
        return ""
    if isinstance(result, str):
        return result
    try:
        return json.dumps(result, default=str)
    except (TypeError, ValueError):
        return str(result)


def _stringify_tool_args(args: object) -> str:
    """Serialize tool-call arguments to a JSON string for the UI."""
    if args is None:
        return ""
    if isinstance(args, str):
        return args
    try:
        return json.dumps(args, default=str)
    except (TypeError, ValueError):
        return str(args)


def _web_search_args_from_raw(raw: object) -> str:
    action = getattr(raw, "action", None)
    if action is None:
        return ""

    action_type = getattr(action, "type", None)
    if action_type == "search":
        payload = {
            "type": "search",
            "query": getattr(action, "query", None),
            "queries": getattr(action, "queries", None),
        }
        return _stringify_tool_args(payload)
    if action_type == "open_page":
        payload = {
            "type": "open_page",
            "url": getattr(action, "url", None),
        }
        return _stringify_tool_args(payload)
    if action_type == "find_in_page":
        payload = {
            "type": "find_in_page",
            "url": getattr(action, "url", None),
            "pattern": getattr(action, "pattern", None),
        }
        return _stringify_tool_args(payload)
    return ""


def _content_text(content: object) -> str:
    content_type = getattr(content, "type", None)
    if content_type == "text":
        return getattr(content, "text", None) or ""
    if content_type != "function_result":
        return ""

    item_texts = [
        text for item in (getattr(content, "items", None) or []) if (text := _content_text(item))
    ]
    if item_texts:
        return "\n".join(item_texts)
    return _stringify_tool_result(getattr(content, "result", None))


def _format_error(exc: BaseException) -> str:
    """Render an exception as a readable string for dev responses."""
    return f"[{type(exc).__name__}] {exc}" if str(exc) else f"[{type(exc).__name__}]"


def _sse(data: dict) -> str:
    """Format a dict as an SSE data line."""
    return f"data: {json.dumps(data)}\n\n"


# ── Usage / telemetry recording ───────────────────────────────────────────────


def _usage_int(usage: UsageDetails | None, key: str) -> int:
    val = usage.get(key) if usage else None
    return int(val) if isinstance(val, int) else 0


def _last_user_text(chat_request: ChatRequest) -> str:
    """Best-effort extraction of the latest user prompt text for the log preview."""
    for msg in reversed(chat_request.messages):
        if (msg.role or "").lower() != "user":
            continue
        for part in _iter_parts(msg):
            if (part.type or "text").lower() == "text" and (part.text or "").strip():
                return part.text.strip()
    return ""


def _build_usage_record(
    chat_request: ChatRequest,
    settings: Settings,
    user_id: str,
    user_email: str,
    usage: UsageDetails | None,
    output_parts: list[str],
    status: str,
    started: float,
) -> dict:
    """Assemble one per-turn usage/telemetry document for the ``chat_usage`` container."""
    latency_ms = int((time.monotonic() - started) * 1000)
    return {
        "id": str(uuid.uuid4()),
        "userId": user_id,
        "userEmail": user_email or "",
        "conversationId": chat_request.thread_id or "",
        "model": chat_request.model or settings.default_model,
        "agent": chat_request.agent or settings.default_agent,
        "status": status,
        "inputTokens": _usage_int(usage, "input_token_count"),
        "outputTokens": _usage_int(usage, "output_token_count"),
        "totalTokens": _usage_int(usage, "total_token_count"),
        "latencyMs": latency_ms,
        "timestamp": datetime.now(UTC).isoformat(),
        "input": _last_user_text(chat_request)[:500],
        "output": "".join(output_parts).strip()[:2000],
    }


# ── Streaming + agent resolution ──────────────────────────────────────────────


async def _stream_agent_response(
    agent: Agent,
    chat_request: ChatRequest,
    settings: Settings,
    user_id: str = "",
    user_email: str = "",
    usage_sink: UsageSink | None = None,
) -> AsyncGenerator[str, None]:
    """Run the agent and yield SSE events in assistant-stream format.

    When ``usage_sink`` is provided, a per-turn usage record (model, tokens,
    latency, status, truncated I/O) is persisted best-effort once the stream
    finishes — this feeds the logs and analytics domains.
    """
    expose_errors = not settings.is_production
    started = time.monotonic()
    output_parts: list[str] = []
    usage = UsageDetails()
    status = "success"

    try:
        messages = _normalize_messages(chat_request, settings)

        if not messages:
            yield _sse({"type": "step-start"})
            yield _sse({"type": "text-delta", "textDelta": "No messages provided."})
            yield _sse({"type": "step-finish", "finishReason": "stop", "isContinued": False})
            return

        yield _sse({"type": "step-start"})

        streamed_text = False
        latest_tool_result = ""
        # Tracks call_ids we've already announced to the UI so we don't emit
        # duplicate tool-call-start events when the provider re-sends the
        # same function_call content across stream chunks.
        announced_tool_calls: dict[str, str] = {}
        try:
            async for chunk in agent.run(messages, stream=True):
                if chunk.text:
                    streamed_text = True
                    output_parts.append(chunk.text)
                    yield _sse({"type": "text-delta", "textDelta": chunk.text})
                    continue

                for content in getattr(chunk, "contents", None) or []:
                    ctype = getattr(content, "type", None)
                    raw = getattr(content, "raw_representation", None)
                    raw_type = getattr(raw, "type", None)
                    if ctype == "usage":
                        usage = add_usage_details(usage, getattr(content, "usage_details", None))
                        continue
                    if ctype == "function_call":
                        call_id = getattr(content, "call_id", None) or ""
                        tool_name = getattr(content, "name", None) or "tool"
                        if not call_id:
                            continue
                        if call_id not in announced_tool_calls:
                            announced_tool_calls[call_id] = tool_name
                            yield _sse(
                                {
                                    "type": "tool-call-start",
                                    "toolCallId": call_id,
                                    "toolName": tool_name,
                                }
                            )
                            args_text = _stringify_tool_args(getattr(content, "arguments", None))
                            if args_text:
                                yield _sse(
                                    {
                                        "type": "tool-call-delta",
                                        "toolCallId": call_id,
                                        "argsText": args_text,
                                    }
                                )
                            yield _sse(
                                {
                                    "type": "tool-call-end",
                                    "toolCallId": call_id,
                                }
                            )
                        continue

                    if raw_type == "web_search_call":
                        call_id = (
                            getattr(raw, "id", None) or getattr(content, "call_id", None) or ""
                        )
                        if not call_id:
                            continue
                        status = getattr(raw, "status", None)
                        if call_id not in announced_tool_calls:
                            announced_tool_calls[call_id] = "web_search"
                            yield _sse(
                                {
                                    "type": "tool-call-start",
                                    "toolCallId": call_id,
                                    "toolName": "web_search",
                                }
                            )
                            args_text = _web_search_args_from_raw(raw)
                            if args_text:
                                yield _sse(
                                    {
                                        "type": "tool-call-delta",
                                        "toolCallId": call_id,
                                        "argsText": args_text,
                                    }
                                )
                            yield _sse(
                                {
                                    "type": "tool-call-end",
                                    "toolCallId": call_id,
                                }
                            )
                        if status in {"completed", "failed"}:
                            result_payload = {
                                "status": status,
                                "action": _stringify_tool_args(getattr(raw, "action", None)),
                            }
                            yield _sse(
                                {
                                    "type": "tool-result",
                                    "toolCallId": call_id,
                                    "result": result_payload,
                                    "isError": status == "failed",
                                }
                            )
                        continue

                    if ctype == "function_result":
                        call_id = getattr(content, "call_id", None) or ""
                        result_text = _content_text(content) or _stringify_tool_result(
                            getattr(content, "result", None)
                        )
                        exception = getattr(content, "exception", None)
                        if result_text:
                            latest_tool_result = result_text
                        if call_id and call_id in announced_tool_calls:
                            yield _sse(
                                {
                                    "type": "tool-result",
                                    "toolCallId": call_id,
                                    "result": result_text,
                                    "isError": bool(exception),
                                }
                            )
        except BaseException as exc:
            logger.exception("Agent streaming error")
            status = "error"
            detail = (
                _format_error(exc)
                if expose_errors
                else "Sorry, I encountered an error processing your request."
            )
            output_parts.append(detail)
            yield _sse({"type": "text-delta", "textDelta": detail})
            streamed_text = True

        if not streamed_text and latest_tool_result:
            logger.info("Streaming latest tool result because agent returned no text")
            output_parts.append(latest_tool_result)
            yield _sse({"type": "text-delta", "textDelta": latest_tool_result})

        yield _sse({"type": "step-finish", "finishReason": "stop", "isContinued": False})
    except BaseException as exc:
        logger.exception("Chat stream setup error")
        status = "error"
        detail = (
            _format_error(exc)
            if expose_errors
            else "Sorry, the assistant is unavailable right now."
        )
        output_parts.append(detail)
        yield _sse({"type": "step-start"})
        yield _sse({"type": "text-delta", "textDelta": detail})
        yield _sse({"type": "step-finish", "finishReason": "stop", "isContinued": False})
    finally:
        # Persist a lightweight per-turn usage/telemetry record (model, tokens,
        # latency, status, truncated I/O) for the logs & analytics domains. Chat
        # *history* is still the assistant-ui adapter's job via
        # POST /api/v1/threads/{id}/messages — this is a separate container, so
        # there is no double-write of message rows. Best-effort: never break the
        # stream if recording fails.
        if usage_sink is not None and (output_parts or status == "error"):
            record = _build_usage_record(
                chat_request, settings, user_id, user_email, usage, output_parts, status, started
            )
            try:
                await usage_sink(record)
            except Exception:
                logger.warning("Failed to record chat usage", exc_info=True)
        yield "data: [DONE]\n\n"


def _resolve_agent(
    chat_request: ChatRequest,
    settings: Settings,
    registry: AgentRegistry | None,
) -> Agent:
    """Resolve the requested agent, validating before any streaming begins."""
    agent_name = chat_request.agent or settings.default_agent

    if registry is None:
        # Fallback path: no registry (tests / degraded startup). Any explicit
        # non-default agent name is rejected, matching what the user would
        # expect from the /agents endpoint.
        if chat_request.agent and chat_request.agent != settings.default_agent:
            raise HTTPException(
                status_code=400,
                detail=f"Unknown agent: {chat_request.agent!r}",
            )
        return create_agent(settings, model=chat_request.model)

    if not registry.has(agent_name):
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unknown agent: {agent_name!r}. "
                f"Available: {', '.join(registry.names()) or '(none)'}"
            ),
        )
    return get_agent(registry, agent_name, settings, model=chat_request.model)


class ChatService:
    """Thin façade over the chat orchestration functions, bound to ``settings``.

    ``usage_repo`` is optional — when present, each completed turn is recorded to
    the ``chat_usage`` container for the logs/analytics domains.
    """

    def __init__(self, settings: Settings, usage_repo=None) -> None:
        self.settings = settings
        self.usage_repo = usage_repo

    def resolve_agent(
        self, chat_request: ChatRequest, registry: AgentRegistry | None
    ) -> Agent:
        """Resolve (and validate) the requested agent before streaming."""
        return _resolve_agent(chat_request, self.settings, registry)

    def stream(
        self,
        agent: Agent,
        chat_request: ChatRequest,
        user_id: str = "",
        user_email: str = "",
    ) -> AsyncGenerator[str, None]:
        """Return the SSE event stream for a resolved agent + request."""
        return _stream_agent_response(
            agent,
            chat_request,
            self.settings,
            user_id=user_id,
            user_email=user_email,
            usage_sink=self._usage_sink(),
        )

    def _usage_sink(self) -> UsageSink | None:
        repo = self.usage_repo
        if repo is None:
            return None

        async def sink(record: dict) -> None:
            await repo.record(record)

        return sink
