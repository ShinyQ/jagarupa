"""Azure OpenAI images adapter (`gpt-image-*`): OpenAI SDK on the v1 endpoint with an Entra
bearer token provider (research R2). Streams partial images when the engine supports it."""

from __future__ import annotations

import base64
from collections.abc import AsyncIterator
from typing import Any

from app.images.pricing import Usage
from app.images.providers.base import (
    BaseAdapter,
    ImageEvent,
    ProviderError,
    ProviderRequest,
    map_http_error,
)


def _usage(raw: Any) -> Usage | None:
    if raw is None:
        return None
    get = raw.get if isinstance(raw, dict) else lambda k, d=None: getattr(raw, k, d)
    details = get("input_tokens_details") or {}
    dget = details.get if isinstance(details, dict) else lambda k, d=None: getattr(details, k, d)
    return Usage(
        input_text_tokens=dget("text_tokens"),
        input_image_tokens=dget("image_tokens"),
        output_tokens=get("output_tokens"),
        source="provider",
    )


class AoaiImagesProvider(BaseAdapter):
    def __init__(self, *args: Any, client: Any = None, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._client = client

    def client(self) -> Any:
        if self._client is None:
            from openai import AsyncOpenAI

            if self.api_key:
                self._client = AsyncOpenAI(
                    base_url=self._require_endpoint() + "/",
                    api_key=self.api_key,
                    default_headers={"api-key": self.api_key},
                    max_retries=0,
                    timeout=self.timeout,
                )
            else:
                self._client = AsyncOpenAI(
                    base_url=self._require_endpoint() + "/",
                    api_key=self.token,
                    max_retries=0,
                    timeout=self.timeout,
                )
        return self._client

    def _params(self, req: ProviderRequest) -> dict[str, Any]:
        params: dict[str, Any] = {
            "model": self.model,
            "prompt": req.prompt,
            "size": req.size.label(),
            "n": 1,
            "output_format": self.style.get("outputFormat", "png"),
        }
        if req.quality and req.quality != "fixed":
            params["quality"] = req.quality
        partials = min(req.partial_images, self._caps.max_partial_images)
        if self._caps.streaming_partials and partials > 0:
            params["stream"] = True
            params["partial_images"] = partials
        return params

    async def _run(self, call: Any, params: dict[str, Any]) -> AsyncIterator[ImageEvent]:
        import openai

        try:
            response = await call(**params)
            if params.get("stream"):
                async for event in response:
                    kind = getattr(event, "type", "")
                    data = getattr(event, "b64_json", None)
                    if not data:
                        continue
                    if kind.endswith("partial_image"):
                        index = int(getattr(event, "partial_image_index", 0) or 0)
                        yield ImageEvent("partial", base64.b64decode(data), index=index)
                    elif kind.endswith("completed"):
                        usage = _usage(getattr(event, "usage", None))
                        yield ImageEvent("final", base64.b64decode(data), usage=usage)
                return
            item = response.data[0]
            yield ImageEvent("final", base64.b64decode(item.b64_json), usage=_usage(response.usage))
        except openai.APITimeoutError as exc:
            raise ProviderError("timeout") from exc
        except openai.APIConnectionError as exc:
            raise ProviderError("unavailable") from exc
        except openai.APIStatusError as exc:
            raise map_http_error(
                exc.status_code, dict(exc.response.headers), getattr(exc, "body", None) or str(exc)
            ) from exc
        except openai.APIError as exc:
            # Errors inside a stream arrive as the base class (no HTTP status).
            raise map_http_error(500, None, getattr(exc, "body", None) or str(exc)) from exc

    async def generate(self, req: ProviderRequest) -> AsyncIterator[ImageEvent]:
        async for event in self._run(self.client().images.generate, self._params(req)):
            yield event

    async def edit(self, req: ProviderRequest) -> AsyncIterator[ImageEvent]:
        params = self._params(req)
        params["image"] = [
            (f"ref-{i}.png", data, "image/png") for i, data in enumerate(req.references)
        ]
        if req.mask is not None:
            params["mask"] = ("mask.png", req.mask, "image/png")
        async for event in self._run(self.client().images.edit, params):
            yield event
