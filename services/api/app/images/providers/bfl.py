"""Black Forest Labs adapter (`flux-2-pro`, optional `flux-1-kontext-pro`): JSON over httpx to
the BFL provider route on the Foundry resource (research R2). Result shapes accepted: base64
(`data[0].b64_json`, `image`), a result URL (`result.sample`), or a polling URL; URLs are
downloaded here and never persisted. Usage = delivered plus reference megapixels."""

from __future__ import annotations

import asyncio
import base64
import time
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


def _b64_from(body: dict[str, Any]) -> str | None:
    data = body.get("data")
    if isinstance(data, list) and data and isinstance(data[0], dict):
        return data[0].get("b64_json")
    for key in ("b64_json", "image"):
        if isinstance(body.get(key), str) and len(body[key]) > 100:
            return body[key]
    return None


def _url_from(body: dict[str, Any]) -> str | None:
    result = body.get("result")
    if isinstance(result, dict) and isinstance(result.get("sample"), str):
        return result["sample"]
    data = body.get("data")
    if isinstance(data, list) and data and isinstance(data[0], dict):
        return data[0].get("url")
    return body.get("sample") if isinstance(body.get("sample"), str) else None


class BflProvider(BaseAdapter):
    def __init__(self, *args: Any, http: httpx.AsyncClient | None = None, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._http = http

    def http(self) -> httpx.AsyncClient:
        if self._http is None:
            self._http = httpx.AsyncClient(timeout=self.timeout)
        return self._http

    async def _headers(self) -> dict[str, str]:
        if self.api_key:
            return {"api-key": self.api_key, "Content-Type": "application/json"}
        return {"Authorization": f"Bearer {await self.token()}", "Content-Type": "application/json"}

    def _url(self) -> str:
        route = self.style.get("route", "providers/blackforestlabs/v1/flux-2-pro")
        version = self.style.get("apiVersion", "preview")
        return f"{self._require_endpoint()}/{route}?api-version={version}"

    async def _call(self, req: ProviderRequest) -> AsyncIterator[ImageEvent]:
        body: dict[str, Any] = {
            "model": self.model,
            "prompt": req.prompt,
            "width": req.size.width,
            "height": req.size.height,
            "output_format": self.style.get("outputFormat", "png"),
        }
        if req.seed is not None:
            body["seed"] = req.seed
        for i, data in enumerate(req.references[: self._caps.max_reference_images]):
            key = "input_image" if i == 0 else f"input_image_{i + 1}"
            body[key] = base64.b64encode(data).decode()
        deadline = time.monotonic() + self.timeout
        try:
            res = await self.http().post(self._url(), json=body, headers=await self._headers())
            if res.status_code >= 400:
                raise map_http_error(res.status_code, res.headers, res.text)
            payload = res.json()
            poll = payload.get("polling_url")
            while not _b64_from(payload) and not _url_from(payload) and poll:
                if time.monotonic() > deadline:
                    raise ProviderError("timeout")
                await asyncio.sleep(float(self.style.get("pollSeconds", 1)))
                res = await self.http().get(poll, headers=await self._headers())
                if res.status_code >= 400:
                    raise map_http_error(res.status_code, res.headers, res.text)
                payload = res.json()
                status = str(payload.get("status", "")).lower()
                if "moderated" in status:
                    raise ProviderError("content_filter", stage="output")
                if status in ("error", "failed"):
                    raise ProviderError("unavailable")
            encoded = _b64_from(payload)
            if encoded:
                image = base64.b64decode(encoded)
            else:
                url = _url_from(payload)
                if not url:
                    raise ProviderError("unavailable")
                download = await self.http().get(url)
                if download.status_code >= 400:
                    raise ProviderError("unavailable", status=download.status_code)
                image = download.content
        except httpx.TimeoutException as exc:
            raise ProviderError("timeout") from exc
        except httpx.TransportError as exc:
            raise ProviderError("unavailable") from exc
        refs = len(req.references[: self._caps.max_reference_images])
        usage = Usage(megapixels=req.size.megapixels + refs, images=1, source="computed")
        yield ImageEvent("final", image, usage=usage)

    async def generate(self, req: ProviderRequest) -> AsyncIterator[ImageEvent]:
        async for event in self._call(req):
            yield event

    async def edit(self, req: ProviderRequest) -> AsyncIterator[ImageEvent]:
        async for event in self._call(req):
            yield event

    async def close(self) -> None:
        if self._http is not None:
            await self._http.aclose()
