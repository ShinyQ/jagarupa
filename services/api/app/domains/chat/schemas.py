from __future__ import annotations

from pydantic import AliasChoices, BaseModel, ConfigDict, Field


class ChatMessageContent(BaseModel):
    """A single content part of a message.

    Text parts use ``type="text"`` with ``text``. Attachment parts use
    ``type="image"`` or ``type="file"`` and supply either a ``url`` (which may
    be a ``data:`` URI) or raw base64 in ``data`` alongside a MIME type in
    ``mediaType`` / ``mimeType`` / ``contentType``. The permissive aliasing
    matches what the assistant-ui data-stream protocol can send.
    """

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    type: str = "text"
    text: str = ""

    # Attachment fields (all optional; presence depends on `type`)
    url: str | None = None
    data: str | None = None
    image: str | None = None
    mediaType: str | None = None
    mimeType: str | None = None
    contentType: str | None = None
    name: str | None = None
    filename: str | None = None

    @property
    def resolved_media_type(self) -> str | None:
        return self.mediaType or self.mimeType or self.contentType

    @property
    def resolved_filename(self) -> str | None:
        return self.filename or self.name


class ChatMessage(BaseModel):
    role: str = "user"
    content: str | list[ChatMessageContent] | None = None
    parts: list[ChatMessageContent] | None = None


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    messages: list[ChatMessage]
    model: str | None = None
    agent: str | None = None
    thread_id: str | None = Field(
        default=None,
        alias="threadId",
        validation_alias=AliasChoices("thread_id", "threadId"),
    )


class AgentSummary(BaseModel):
    """Public metadata exposed by GET /agents for UI pickers."""

    name: str
    displayName: str | None = None
    description: str | None = None
    tools: list[dict] | None = None


class MultimodalCapabilities(BaseModel):
    enabled: bool
    maxSizeMb: int
    allowedMimeTypes: list[str]


class FileSearchCapabilities(BaseModel):
    enabled: bool
    allowedMimeTypes: list[str]
    maxSizeMb: int
    maxFilesPerThread: int


class Capabilities(BaseModel):
    """Runtime feature flags exposed by GET /capabilities for the frontend."""

    multimodal: MultimodalCapabilities
    fileSearch: FileSearchCapabilities
