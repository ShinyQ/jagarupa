"""Users API.

Prefers a real user directory (``user_directory`` container) with full
role/status records. When that container is empty (e.g. a fresh install with no
identity provider wired), it falls back to deriving a user list from real chat
activity (``chat_usage``) — role/status then use pragmatic defaults since
authentication is intentionally stubbed in this template.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.repositories.usage_repository import UsageRepository, get_usage_repository
from app.repositories.user_repository import UserRepository, get_user_repository

router = APIRouter(prefix="/users", tags=["users"])


class UserRecord(BaseModel):
    id: str
    name: str
    email: str
    role: str
    status: str
    lastActive: str
    joined: str


class UsersResponse(BaseModel):
    users: list[UserRecord]
    total: int


def _display_name(email: str, user_id: str) -> str:
    if email and "@" in email:
        return email.split("@", 1)[0].replace(".", " ").replace("_", " ").title()
    # Fall back to the identity suffix (e.g. "entra:<oid>" -> "<oid>").
    return user_id.split(":", 1)[-1] if user_id else "Unknown"


def _doc_to_user(doc: dict) -> UserRecord:
    """Map an authoritative user-directory document."""
    return UserRecord(
        id=doc.get("id", ""),
        name=doc.get("name") or _display_name(doc.get("email", ""), doc.get("id", "")),
        email=doc.get("email", ""),
        role=doc.get("role", "viewer"),
        status=doc.get("status", "active"),
        lastActive=doc.get("lastActive", ""),
        joined=doc.get("joined", ""),
    )


def _row_to_user(row: dict) -> UserRecord:
    """Derive a user from chat activity when there is no directory."""
    user_id = row.get("userId") or ""
    email = row.get("email") or ""
    return UserRecord(
        id=user_id,
        name=_display_name(email, user_id),
        email=email,
        # No role store — Entra ids default to admin (mirrors session role logic).
        role="admin" if user_id.startswith("entra:") else "viewer",
        status="active",
        lastActive=row.get("lastActive") or "",
        joined=row.get("joined") or "",
    )


@router.get("", response_model=UsersResponse)
async def search_users(
    query: str | None = None,
    role: str | None = None,
    status: str | None = None,
    page: int = Query(default=1, ge=1),
    # The user list is small and the UI fetches it whole for client-side
    # filtering, so allow a large page here.
    page_size: int = Query(default=20, ge=1, le=1000, alias="pageSize"),
    directory: UserRepository = Depends(get_user_repository),
    usage: UsageRepository = Depends(get_usage_repository),
) -> UsersResponse:
    docs = await directory.list_users()
    if docs:
        users = [_doc_to_user(d) for d in docs]
    else:
        users = [_row_to_user(row) for row in await usage.user_activity()]

    if query:
        q = query.lower()
        users = [u for u in users if q in u.name.lower() or q in u.email.lower()]
    if role:
        users = [u for u in users if u.role == role]
    if status:
        users = [u for u in users if u.status == status]

    users.sort(key=lambda u: u.lastActive, reverse=True)
    total = len(users)
    start = (page - 1) * page_size
    return UsersResponse(users=users[start : start + page_size], total=total)
