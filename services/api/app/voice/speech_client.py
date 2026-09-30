"""Azure AI Speech fast transcription client (T029, FR-009, FR-010, FR-011).

`POST {endpoint}/speechtotext/transcriptions:transcribe?api-version=...` (multipart `audio` +
`definition`) with a Microsoft Entra token of the api managed identity (keyless, no key fallback).
Profanity is masked, the phrase list is sent when present, the whole step has a 30 s budget and one
retry on 429, 5xx and timeouts; afterwards `SPEECH_UNAVAILABLE`. The audio bytes are only held for
the request and never logged.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from dataclasses import dataclass, field
from typing import Any, Protocol

from app.core.errors import JrError

logger = logging.getLogger(__name__)

TOKEN_SCOPE = "https://cognitiveservices.azure.com/.default"
DEFAULT_API_VERSION = "2025-10-15"


@dataclass
class SpeechPhrase:
    text: str
    confidence: float


@dataclass
class SpeechResult:
    text: str
    confidence: float
    phrases: list[SpeechPhrase] = field(default_factory=list)
    duration_ms: int = 0
    latency_ms: int = 0
    retries: int = 0
    phrase_list_size: int = 0


class SpeechTranscriber(Protocol):
    endpoint_label: str
    api_version: str

    async def transcribe(
        self, audio: bytes, mime: str, locale: str, phrases: list[str], timeout: float
    ) -> SpeechResult: ...


def parse_response(data: dict[str, Any]) -> SpeechResult:
    combined = data.get("combinedPhrases") or []
    text = " ".join(str(p.get("text") or "").strip() for p in combined).strip()
    phrases = [
        SpeechPhrase(
            text=str(p.get("text") or "").strip(), confidence=float(p.get("confidence") or 0)
        )
        for p in data.get("phrases") or []
        if str(p.get("text") or "").strip()
    ]
    if not text:
        text = " ".join(p.text for p in phrases).strip()
    weights = [len(p.text) for p in phrases]
    confidence = (
        sum(p.confidence * w for p, w in zip(phrases, weights, strict=True)) / sum(weights)
        if phrases and sum(weights)
        else 0.0
    )
    return SpeechResult(
        text=text,
        confidence=round(max(0.0, min(1.0, confidence)), 3),
        phrases=phrases,
        duration_ms=int(data.get("durationMilliseconds") or 0),
    )


def _retryable(exc: BaseException) -> bool:
    import httpx

    if isinstance(exc, asyncio.TimeoutError | TimeoutError | httpx.TransportError):
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code == 429 or exc.response.status_code >= 500
    return False


class AzureSpeechClient:
    def __init__(
        self,
        endpoint: str,
        *,
        api_version: str = DEFAULT_API_VERSION,
        endpoint_label: str = "eastus2",
        credential: Any = None,
    ) -> None:
        if not endpoint:
            raise RuntimeError("AZURE_SPEECH_ENDPOINT is not configured")
        self._endpoint = endpoint.rstrip("/")
        self.api_version = api_version
        self.endpoint_label = endpoint_label
        self._credential = credential
        self._client: Any = None

    async def _token(self) -> str:
        if self._credential is None:
            from azure.identity.aio import DefaultAzureCredential

            self._credential = DefaultAzureCredential()
        token = await self._credential.get_token(TOKEN_SCOPE)
        return token.token

    async def _once(
        self, audio: bytes, mime: str, locale: str, phrases: list[str], timeout: float
    ) -> dict[str, Any]:
        import httpx

        if self._client is None:
            self._client = httpx.AsyncClient()
        definition: dict[str, Any] = {"locales": [locale], "profanityFilterMode": "Masked"}
        if phrases:
            definition["phraseList"] = {"phrases": phrases}
        response = await self._client.post(
            f"{self._endpoint}/speechtotext/transcriptions:transcribe",
            params={"api-version": self.api_version},
            headers={"Authorization": "Bearer " + await self._token()},
            files={
                "audio": ("clip", audio, mime),
                "definition": (None, json.dumps(definition), "application/json"),
            },
            timeout=timeout,
        )
        response.raise_for_status()
        return response.json()

    async def transcribe(
        self, audio: bytes, mime: str, locale: str, phrases: list[str], timeout: float
    ) -> SpeechResult:
        started = time.monotonic()
        deadline = started + timeout
        retries = 0
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                raise JrError("SPEECH_UNAVAILABLE")
            try:
                data = await asyncio.wait_for(
                    self._once(audio, mime, locale, phrases, left), timeout=left
                )
            except Exception as exc:  # noqa: BLE001 - classified below
                if retries == 0 and _retryable(exc):
                    retries += 1
                    logger.warning("speech transient failure: %s", type(exc).__name__)
                    continue
                logger.warning("speech failed: %s", type(exc).__name__)
                raise JrError("SPEECH_UNAVAILABLE") from exc
            result = parse_response(data)
            result.latency_ms = int((time.monotonic() - started) * 1000)
            result.retries = retries
            result.phrase_list_size = len(phrases)
            return result

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
        if self._credential is not None and hasattr(self._credential, "close"):
            await self._credential.close()
