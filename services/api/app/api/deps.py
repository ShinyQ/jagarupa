"""Shared FastAPI dependencies (DB sessions, request id, current user, …)."""

import uuid
from typing import Annotated

from fastapi import Header, HTTPException


def request_id_header(
    x_request_id: Annotated[str | None, Header(alias="X-Request-Id")] = None,
) -> str:
    return x_request_id or str(uuid.uuid4())


def current_user_id(
    x_user_id: Annotated[str, Header(alias="X-User-Id")] = "",
) -> str:
    """Identity propagated by the Next.js BFF as the ``X-User-Id`` header.

    Rejects requests without an identity so every user-scoped route enforces it
    consistently (previously ``/chat`` accepted an empty id while threads/files
    rejected it). This is transport plumbing — it does not verify the identity;
    that trust boundary is the BFF's responsibility.
    """
    uid = (x_user_id or "").strip()
    if not uid:
        raise HTTPException(status_code=400, detail="Missing user identity.")
    return uid
