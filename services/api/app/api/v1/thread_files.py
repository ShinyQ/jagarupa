from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel

from app.api.deps import current_user_id
from app.core.config import get_settings
from app.domains.chat.file_search import delete_thread_file, list_thread_files, upload_thread_file

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/threads", tags=["thread-files"])


class ThreadFileResponse(BaseModel):
    id: str
    filename: str
    contentType: str
    sizeBytes: int
    uploadedAt: str


@router.get("/{thread_id}/files", response_model=list[ThreadFileResponse])
async def get_thread_files(
    thread_id: str,
    user_id: str = Depends(current_user_id),
) -> list[ThreadFileResponse]:
    settings = get_settings()
    if not settings.file_search_enabled:
        return []

    return [
        ThreadFileResponse.model_validate(item) for item in list_thread_files(thread_id, user_id)
    ]


@router.post("/{thread_id}/files", response_model=ThreadFileResponse, status_code=201)
async def post_thread_file(
    thread_id: str,
    file: UploadFile = File(...),
    user_id: str = Depends(current_user_id),
) -> ThreadFileResponse:
    settings = get_settings()
    if not settings.file_search_enabled:
        raise HTTPException(status_code=503, detail="Thread file search is disabled.")

    payload = await file.read()
    uploaded = upload_thread_file(
        thread_id=thread_id,
        user_id=user_id,
        filename=file.filename or "attachment",
        content_type=file.content_type or "application/octet-stream",
        payload=payload,
        settings=settings,
    )
    return ThreadFileResponse.model_validate(uploaded)


@router.delete("/{thread_id}/files/{file_id}", status_code=204)
async def remove_thread_file(
    thread_id: str,
    file_id: str,
    user_id: str = Depends(current_user_id),
) -> None:
    settings = get_settings()
    if not settings.file_search_enabled:
        return

    delete_thread_file(thread_id=thread_id, user_id=user_id, file_id=file_id, settings=settings)
