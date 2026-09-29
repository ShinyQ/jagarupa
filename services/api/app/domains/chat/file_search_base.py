from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException
from pydantic import BaseModel, Field

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)

_THREAD_FILE_RECORDS_MEMORY: dict[str, dict[str, Any]] = {}


class ThreadFileRecord(BaseModel):
    id: str
    threadId: str
    userId: str
    vectorStoreId: str | None = None
    files: list[dict[str, Any]] = Field(default_factory=list)
    createdAt: str
    updatedAt: str
    lastActiveAt: str


class FileSearchCitation(BaseModel):
    filename: str | None = None
    fileId: str | None = None
    index: int | None = None

    def to_text(self) -> str:
        label = self.filename or self.fileId or "uploaded file"
        if self.index is not None:
            return f"{label} [ref {self.index + 1}]"
        return label


class FileSearchResponse(BaseModel):
    text: str
    citations: list[FileSearchCitation] = Field(default_factory=list)


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _get_thread_files_container():
    from app.db.cosmos import get_cosmos_gateway

    settings = get_settings()
    return get_cosmos_gateway(settings).container(settings.cosmos_thread_files_container)


def _validate_thread_access(record: ThreadFileRecord | None, thread_id: str, user_id: str) -> None:
    if record is None:
        return
    if record.threadId != thread_id or record.userId != user_id:
        raise HTTPException(status_code=404, detail="Thread file resources not found.")


def get_thread_file_record(thread_id: str, user_id: str) -> ThreadFileRecord | None:
    settings = get_settings()
    if settings.skip_database:
        item = _THREAD_FILE_RECORDS_MEMORY.get(thread_id)
        if item is None:
            return None
        record = ThreadFileRecord.model_validate(item)
        _validate_thread_access(record, thread_id, user_id)
        return record
    try:
        container = _get_thread_files_container()
        item = container.read_item(item=thread_id, partition_key=thread_id)
    except Exception as exc:
        exc_type = type(exc).__name__
        if "NotFound" in exc_type or "ResourceNotFound" in exc_type:
            return None
        raise
    record = ThreadFileRecord.model_validate(item)
    _validate_thread_access(record, thread_id, user_id)
    return record


def upsert_thread_file_record(record: ThreadFileRecord) -> ThreadFileRecord:
    settings = get_settings()
    if settings.skip_database:
        _THREAD_FILE_RECORDS_MEMORY[record.threadId] = record.model_dump()
        return record
    container = _get_thread_files_container()
    container.upsert_item(record.model_dump())
    return record


def delete_thread_file_record(thread_id: str) -> None:
    settings = get_settings()
    if settings.skip_database:
        _THREAD_FILE_RECORDS_MEMORY.pop(thread_id, None)
        return
    try:
        container = _get_thread_files_container()
        container.delete_item(item=thread_id, partition_key=thread_id)
    except Exception:
        logger.warning("Failed deleting thread file record for %s", thread_id, exc_info=True)


def list_thread_files(thread_id: str, user_id: str) -> list[dict[str, Any]]:
    record = get_thread_file_record(thread_id, user_id)
    return list(record.files) if record else []


class FileSearchProvider(ABC):
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @abstractmethod
    def upload_file(
        self,
        *,
        thread_id: str,
        user_id: str,
        filename: str,
        content_type: str,
        payload: bytes,
    ) -> dict[str, Any]: ...

    @abstractmethod
    def delete_file(self, *, thread_id: str, user_id: str, file_id: str) -> None: ...

    @abstractmethod
    def delete_thread_resources(self, *, thread_id: str, user_id: str) -> None: ...

    @abstractmethod
    def search_files(
        self,
        *,
        thread_id: str,
        user_id: str,
        query: str,
        top_k: int = 5,
    ) -> FileSearchResponse: ...

    @abstractmethod
    def build_file_search_response(
        self,
        *,
        thread_id: str,
        user_id: str,
        input_messages: list[dict[str, Any]],
    ) -> FileSearchResponse: ...
