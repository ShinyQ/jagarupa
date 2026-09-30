"""Pure ASGI gateway in front of the MCP transport (research R5 order).

1. body size limit (4 MiB, 413)   2. Host / Origin check with the SDK transport security (421)
3. x-api-key and caller class resolution (401)   4. rate limit on tools/call (429 + Retry-After)
Only then does the request reach the SDK and the tool handlers. `/healthz` is open.
"""

from __future__ import annotations

import json
import logging
import uuid
from collections import deque
from typing import Any

from mcp.server.transport_security import (
    DEFAULT_MAX_REQUEST_BODY_SIZE,
    TransportSecurityMiddleware,
    TransportSecuritySettings,
)
from starlette.datastructures import Headers
from starlette.requests import Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.auth.caller import TOKEN_HEADER, AuthError, CallerResolver
from app.config import ToolPolicy
from app.limits import RateLimiter
from app.telemetry import record_refusal
from app.tools import CALLER_STATE_KEY, REQUEST_ID_STATE_KEY

logger = logging.getLogger(__name__)

OPEN_PATHS = frozenset({"/healthz"})


class _TooLarge(Exception):
    pass


async def _send_json(
    send: Send, status: int, code: str, message: str, extra: list[tuple[bytes, bytes]] = ()
) -> None:
    body = json.dumps({"error": {"code": code, "message": message}}).encode()
    await send(
        {
            "type": "http.response.start",
            "status": status,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode()),
                *extra,
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})


async def _read_body(receive: Receive, limit: int) -> tuple[bytes, deque[Message]]:
    body = bytearray()
    trailing: deque[Message] = deque()
    while True:
        message = await receive()
        if message["type"] != "http.request":
            trailing.append(message)
            break
        body.extend(message.get("body", b""))
        if len(body) > limit:
            raise _TooLarge
        if not message.get("more_body", False):
            break
    return bytes(body), trailing


def _tool_calls(body: bytes) -> list[str]:
    """Tool names of every tools/call message in the JSON-RPC body (single or batch)."""
    try:
        payload: Any = json.loads(body)
    except ValueError:
        return []
    messages = payload if isinstance(payload, list) else [payload]
    names: list[str] = []
    for message in messages:
        if isinstance(message, dict) and message.get("method") == "tools/call":
            params = message.get("params")
            name = params.get("name") if isinstance(params, dict) else None
            names.append(name if isinstance(name, str) else "")
    return names


class GatewayMiddleware:
    def __init__(
        self,
        app: ASGIApp,
        *,
        resolver: CallerResolver,
        limiter: RateLimiter,
        policy: ToolPolicy,
        security: TransportSecuritySettings,
        require_key: bool = True,
        max_body_size: int = DEFAULT_MAX_REQUEST_BODY_SIZE,
    ) -> None:
        self.app = app
        self._resolver = resolver
        self._limiter = limiter
        self._policy = policy
        self._security = TransportSecurityMiddleware(security)
        self._require_key = require_key
        self._max_body_size = max_body_size

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] in OPEN_PATHS:
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)

        # 1. Size limit before anything reads or parses the body.
        declared = headers.get("content-length", "")
        if declared.isdigit() and int(declared) > self._max_body_size:
            record_refusal("body_too_large")
            await _send_json(send, 413, "PAYLOAD_TOO_LARGE", "Request body too large")
            return
        try:
            body, trailing = await _read_body(receive, self._max_body_size)
        except _TooLarge:
            record_refusal("body_too_large")
            await _send_json(send, 413, "PAYLOAD_TOO_LARGE", "Request body too large")
            return

        # 2. Host and Origin (DNS rebinding) with the SDK's own check.
        refused = await self._security.validate_request(Request(scope), is_post=False)
        if refused is not None:
            record_refusal("host" if refused.status_code == 421 else "origin")
            await refused(scope, receive, send)
            return

        # 3. Authentication and caller class.
        api_key = headers.get("x-api-key")
        token = headers.get(TOKEN_HEADER)
        caller = None
        if api_key or self._require_key:
            try:
                caller = await self._resolver.resolve(api_key, token)
            except AuthError as exc:
                record_refusal("unauthenticated")
                logger.info("Refused MCP caller: %s", exc.reason)
                await _send_json(send, 401, "UNAUTHENTICATED", "unauthorized")
                return

        # 4. Rate limit, per tool call; refusals are never queued.
        if caller is not None:
            for name in _tool_calls(body):
                bucket = self._policy.buckets.get(name, "read")
                retry_after = self._limiter.check(caller.tenant_id, caller.caller_class, bucket)
                if retry_after:
                    record_refusal("rate_limited")
                    await _send_json(
                        send,
                        429,
                        "RATE_LIMITED",
                        "Too many requests",
                        [(b"retry-after", str(retry_after).encode())],
                    )
                    return

        state = scope.setdefault("state", {})
        state[CALLER_STATE_KEY] = caller
        state[REQUEST_ID_STATE_KEY] = uuid.uuid4().hex

        replay: deque[Message] = deque(
            [{"type": "http.request", "body": body, "more_body": False}, *trailing]
        )

        async def receive_replay() -> Message:
            if replay:
                return replay.popleft()
            return await receive()

        await self.app(scope, receive_replay, send)
