from __future__ import annotations

import io
import logging
from typing import Any

from fastapi import HTTPException

from .file_search_base import (
    FileSearchCitation,
    FileSearchProvider,
    FileSearchResponse,
    ThreadFileRecord,
    _now_iso,
    delete_thread_file_record,
    get_thread_file_record,
    upsert_thread_file_record,
)
from .foundry_common import build_foundry_openai_client, close_foundry_project

logger = logging.getLogger(__name__)


class FoundryFileSearchProvider(FileSearchProvider):
    def upload_file(
        self,
        *,
        thread_id: str,
        user_id: str,
        filename: str,
        content_type: str,
        payload: bytes,
    ) -> dict[str, Any]:
        settings = self.settings
        if not settings.file_search_is_configured:
            raise HTTPException(
                status_code=503,
                detail="Document search is not available right now. Please try again later.",
            )

        if content_type not in settings.file_search_allowed_mime_type_list:
            raise HTTPException(
                status_code=400,
                detail="This file type is not supported. Please use PDF, DOCX, PPT, TXT, or MD.",
            )

        if len(payload) > settings.max_attachment_size_bytes:
            raise HTTPException(
                status_code=413,
                detail=(
                    f"This file is too large. Please upload a file up to "
                    f"{settings.max_attachment_size_mb} MB."
                ),
            )

        openai_client, project = build_foundry_openai_client(settings)
        record = get_thread_file_record(thread_id, user_id)
        now = _now_iso()

        if record and len(record.files) >= settings.max_thread_file_items:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"You can attach up to {settings.max_thread_file_items} files in this chat. "
                    "Remove one first to add another."
                ),
            )

        try:
            if record and record.vectorStoreId:
                vector_store_id = record.vectorStoreId
            else:
                vector_store = openai_client.vector_stores.create(name=f"thread-{thread_id}")
                vector_store_id = vector_store.id

            file_obj = io.BytesIO(payload)
            file_obj.name = filename
            uploaded = openai_client.vector_stores.files.upload_and_poll(
                vector_store_id=vector_store_id,
                file=file_obj,
            )
        except Exception as exc:
            logger.exception("Failed uploading thread file to Foundry")
            raise HTTPException(
                status_code=502, detail="Failed to upload file to Foundry."
            ) from exc
        finally:
            close_foundry_project(project)

        file_record = {
            "id": uploaded.id,
            "filename": filename,
            "contentType": content_type,
            "sizeBytes": len(payload),
            "uploadedAt": now,
        }

        if record is None:
            record = ThreadFileRecord(
                id=thread_id,
                threadId=thread_id,
                userId=user_id,
                vectorStoreId=vector_store_id,
                files=[file_record],
                createdAt=now,
                updatedAt=now,
                lastActiveAt=now,
            )
        else:
            record.vectorStoreId = vector_store_id
            record.files = [f for f in record.files if f.get("id") != uploaded.id]
            record.files.append(file_record)
            record.updatedAt = now
            record.lastActiveAt = now

        upsert_thread_file_record(record)
        return file_record

    def delete_file(self, *, thread_id: str, user_id: str, file_id: str) -> None:
        record = get_thread_file_record(thread_id, user_id)
        if record is None:
            return

        openai_client, project = build_foundry_openai_client(self.settings)
        try:
            try:
                openai_client.files.delete(file_id)
            except Exception:
                logger.warning("Foundry file delete failed for %s", file_id, exc_info=True)
            record.files = [f for f in record.files if f.get("id") != file_id]
            record.updatedAt = _now_iso()
            record.lastActiveAt = record.updatedAt
            if record.files:
                upsert_thread_file_record(record)
            else:
                if record.vectorStoreId:
                    try:
                        openai_client.vector_stores.delete(record.vectorStoreId)
                    except Exception:
                        logger.warning(
                            "Foundry vector store delete failed for %s",
                            record.vectorStoreId,
                            exc_info=True,
                        )
                delete_thread_file_record(thread_id)
        finally:
            close_foundry_project(project)

    def delete_thread_resources(self, *, thread_id: str, user_id: str) -> None:
        record = get_thread_file_record(thread_id, user_id)
        if record is None:
            return

        openai_client, project = build_foundry_openai_client(self.settings)
        try:
            for item in record.files:
                file_id = item.get("id")
                if not file_id:
                    continue
                try:
                    openai_client.files.delete(file_id)
                except Exception:
                    logger.warning("Foundry file delete failed for %s", file_id, exc_info=True)
            if record.vectorStoreId:
                try:
                    openai_client.vector_stores.delete(record.vectorStoreId)
                except Exception:
                    logger.warning(
                        "Foundry vector store delete failed for %s",
                        record.vectorStoreId,
                        exc_info=True,
                    )
        finally:
            close_foundry_project(project)
        delete_thread_file_record(thread_id)

    def search_files(
        self,
        *,
        thread_id: str,
        user_id: str,
        query: str,
        top_k: int = 5,
    ) -> FileSearchResponse:
        return self.build_file_search_response(
            thread_id=thread_id,
            user_id=user_id,
            input_messages=[
                {
                    "role": "user",
                    "content": [{"type": "input_text", "text": query}],
                }
            ],
        )

    def build_file_search_response(
        self,
        *,
        thread_id: str,
        user_id: str,
        input_messages: list[dict[str, Any]],
    ) -> FileSearchResponse:
        record = get_thread_file_record(thread_id, user_id)
        if record is None or not record.vectorStoreId:
            raise HTTPException(status_code=404, detail="No uploaded thread files found.")

        openai_client, project = build_foundry_openai_client(self.settings)
        try:
            response = openai_client.responses.create(
                model=self.settings.azure_ai_foundry_model_deployment_name,
                input=input_messages,
                tools=[
                    {
                        "type": "file_search",
                        "vector_store_ids": [record.vectorStoreId],
                    }
                ],
            )
        except Exception as exc:
            logger.exception("Foundry file_search response failed")
            raise HTTPException(status_code=502, detail="Foundry file search failed.") from exc
        finally:
            close_foundry_project(project)

        output_text = getattr(response, "output_text", None) or ""
        citations: list[FileSearchCitation] = []
        try:
            output = getattr(response, "output", None) or []
            for item in output:
                if getattr(item, "type", None) != "message":
                    continue
                for content in getattr(item, "content", None) or []:
                    if getattr(content, "type", None) != "output_text":
                        continue
                    for idx, annotation in enumerate(getattr(content, "annotations", None) or []):
                        citations.append(
                            FileSearchCitation(
                                fileId=getattr(annotation, "file_id", None),
                                filename=getattr(annotation, "filename", None),
                                index=idx,
                            )
                        )
        except Exception:
            logger.warning("Failed parsing file search citations", exc_info=True)

        if citations:
            sources = "\n".join(f"- {citation.to_text()}" for citation in citations)
            output_text = f"{output_text}\n\nSources\n{sources}".strip()

        record.lastActiveAt = _now_iso()
        record.updatedAt = record.lastActiveAt
        upsert_thread_file_record(record)

        return FileSearchResponse(text=output_text, citations=citations)
