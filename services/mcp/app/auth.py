"""Pure ASGI middleware: every path except /healthz needs a valid `x-api-key`."""

from __future__ import annotations

import hmac
import json

from starlette.types import ASGIApp, Receive, Scope, Send

OPEN_PATHS = frozenset({"/healthz"})
_UNAUTHORIZED = json.dumps({"error": "unauthorized"}).encode()


class ApiKeyMiddleware:
    def __init__(self, app: ASGIApp, *, keys: list[str], require: bool = True) -> None:
        self.app = app
        self.keys = [key.encode() for key in keys if key]
        self.require = require

    def _authorized(self, scope: Scope) -> bool:
        if not self.require:
            return True
        presented = next(
            (value for name, value in scope.get("headers", []) if name == b"x-api-key"), None
        )
        if not presented or not self.keys:
            return False
        # Compare against every key so timing does not reveal which one matched.
        matched = False
        for key in self.keys:
            matched |= hmac.compare_digest(presented, key)
        return matched

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] in OPEN_PATHS or self._authorized(scope):
            await self.app(scope, receive, send)
            return
        await send(
            {
                "type": "http.response.start",
                "status": 401,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(_UNAUTHORIZED)).encode()),
                ],
            }
        )
        await send({"type": "http.response.body", "body": _UNAUTHORIZED})
