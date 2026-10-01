"""MAI image adapter (`mai-image-2.6-flash`, preview, East US): JSON generate and multipart edit
(up to 5 images) on the MAI API (research R2). Usage from the response when present, else
estimated tokens."""

from __future__ import annotations

import base64
from collections.abc import AsyncIterator
from typing import Any

import httpx

from app.images.pricing import Usage
from app.images.providers.base import (
    BaseAdapter,
    ImageEvent,
    ProviderError,
    ProviderRequest,
    map_http_error,
)


class MaiProvider(BaseAdapter):
    def __init__(self, *args: Any, http: httpx.AsyncClient | None = None, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._http = http

    def http(self) -> httpx.AsyncClient:
        if self._http is None:
            self._http = httpx.AsyncClient(timeout=self.timeout)
        return self._http

    def _url(self, key: str, default: str) -> str:
        return f"{self._require_endpoint()}/{self.style.get(key, default)}"

    @staticmethod
    def _parse(payload: dict[str, Any]) -> ImageEvent:
        data = payload.get("data") or []
        if not data or not data[0].get("b64_json"):
            raise ProviderError("unavailable")
        raw = payload.get("usage") or {}
        usage = (
            Usage(
                input_text_tokens=raw.get("input_tokens"),
                output_tokens=raw.get("output_tokens"),
                source="provider",
            )
            if raw
            else None
        )
        return ImageEvent("final", base64.b64decode(data[0]["b64_json"]), usage=usage)

    async def _post(self, url: str, **kwargs: Any) -> dict[str, Any]:
        if self.api_key:
            headers = {"api-key": self.api_key}
        else:
            headers = {"Authorization": f"Bearer {await self.token()}"}
        try:
            res = await self.http().post(url, headers=headers, **kwargs)
        except httpx.TimeoutException as exc:
            raise ProviderError("timeout") from exc
        except httpx.TransportError as exc:
            raise ProviderError("unavailable") from exc
        if res.status_code >= 400:
            raise map_http_error(res.status_code, res.headers, res.text)
        return res.json()

    async def generate(self, req: ProviderRequest) -> AsyncIterator[ImageEvent]:
        body = {
            "model": self.model,
            "prompt": req.prompt,
            "width": req.size.width,
            "height": req.size.height,
        }
        payload = await self._post(
            self._url("generatePath", "mai/v1/images/generations"), json=body
        )
        yield self._parse(payload)

    async def edit(self, req: ProviderRequest) -> AsyncIterator[ImageEvent]:
        files = [
            ("image", (f"ref-{i}.png", data, "image/png"))
            for i, data in enumerate(req.references[: self._caps.max_reference_images])
        ]
        form = {
            "model": self.model,
            "prompt": req.prompt,
            "width": str(req.size.width),
            "height": str(req.size.height),
        }
        payload = await self._post(
            self._url("editPath", "mai/v1/images/edits"), data=form, files=files
        )
        yield self._parse(payload)

    async def close(self) -> None:
        if self._http is not None:
            await self._http.aclose()
