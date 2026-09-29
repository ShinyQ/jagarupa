from __future__ import annotations

from typing import Any

from app.core.config import Settings, get_settings

from .file_search_base import FileSearchProvider, FileSearchResponse, list_thread_files
from .file_search_foundry import FoundryFileSearchProvider


def get_file_search_provider(settings: Settings | None = None) -> FileSearchProvider:
    settings = settings or get_settings()
    # Add new providers here as elif branches keyed on settings.file_search_provider.
    return FoundryFileSearchProvider(settings)


def upload_thread_file(
    *,
    thread_id: str,
    user_id: str,
    filename: str,
    content_type: str,
    payload: bytes,
    settings: Settings,
) -> dict[str, Any]:
    return get_file_search_provider(settings).upload_file(
        thread_id=thread_id,
        user_id=user_id,
        filename=filename,
        content_type=content_type,
        payload=payload,
    )


def delete_thread_file(*, thread_id: str, user_id: str, file_id: str, settings: Settings) -> None:
    get_file_search_provider(settings).delete_file(
        thread_id=thread_id, user_id=user_id, file_id=file_id
    )


def delete_thread_resources(*, thread_id: str, user_id: str, settings: Settings) -> None:
    get_file_search_provider(settings).delete_thread_resources(
        thread_id=thread_id, user_id=user_id
    )


def search_thread_files(
    *,
    thread_id: str,
    user_id: str,
    query: str,
    settings: Settings,
    top_k: int = 5,
) -> FileSearchResponse:
    return get_file_search_provider(settings).search_files(
        thread_id=thread_id,
        user_id=user_id,
        query=query,
        top_k=top_k,
    )


def build_file_search_response(
    *,
    thread_id: str,
    user_id: str,
    input_messages: list[dict[str, Any]],
    settings: Settings,
) -> FileSearchResponse:
    return get_file_search_provider(settings).build_file_search_response(
        thread_id=thread_id,
        user_id=user_id,
        input_messages=input_messages,
    )


__all__ = [
    "get_file_search_provider",
    "upload_thread_file",
    "delete_thread_file",
    "delete_thread_resources",
    "search_thread_files",
    "build_file_search_response",
    "list_thread_files",
]
