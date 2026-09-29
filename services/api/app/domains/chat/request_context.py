from __future__ import annotations

from contextvars import ContextVar, Token
from dataclasses import dataclass


@dataclass(frozen=True)
class ChatRequestContext:
    thread_id: str | None = None
    user_id: str | None = None


_chat_request_context: ContextVar[ChatRequestContext | None] = ContextVar(
    "chat_request_context",
    default=None,
)


def set_chat_request_context(
    *, thread_id: str | None, user_id: str | None
) -> Token[ChatRequestContext]:
    return _chat_request_context.set(ChatRequestContext(thread_id=thread_id, user_id=user_id))


def reset_chat_request_context(token: Token[ChatRequestContext]) -> None:
    _chat_request_context.reset(token)


def get_chat_request_context() -> ChatRequestContext:
    return _chat_request_context.get() or ChatRequestContext()
