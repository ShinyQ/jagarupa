"""Image spans (FR-056, research R13): `jr.image.generate|edit` with children `jr.image.wait`,
`jr.image.safety`, `jr.image.store`. Only whitelisted `image.*`, `gen_ai.usage.*` and
`jagarupa.*` attributes; values are redacted: no prompt text, base64 or signed URLs."""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from opentelemetry import trace

_tracer = trace.get_tracer("jagarupa.api.images")

IMAGE_ATTRIBUTES = {
    "image.model",
    "image.engine_id",
    "image.provider",
    "image.deployment",
    "image.region",
    "image.operation",
    "image.quality",
    "image.stage",
    "image.size_requested",
    "image.size_delivered",
    "image.reference_count",
    "image.masked",
    "image.fallback_from",
    "image.cost_usd_est",
    "image.cost_usd",
    "image.throttled",
    "image.safety_action",
    "image.attempt",
    "image.wait_ms",
    "gen_ai.usage.input_tokens",
    "gen_ai.usage.output_tokens",
    "jagarupa.tenant",
    "jagarupa.run",
    "jagarupa.engine",
    "jagarupa.cost_usd",
}
MAX_VALUE_CHARS = 120
_BASE64 = re.compile(r"^[A-Za-z0-9+/=]{80,}$")


def redact(key: str, value: Any) -> Any:
    if key not in IMAGE_ATTRIBUTES:
        raise ValueError(f"Span attribute '{key}' is not an allowed image attribute")
    if isinstance(value, bool | int | float):
        return value
    text = str(value)
    if "sig=" in text or "://" in text or _BASE64.match(text) or len(text) > MAX_VALUE_CHARS:
        return "[redacted]"
    return text


def attributes(**attrs: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in attrs.items():
        name = key.replace("__", ".")
        if value is None:
            continue
        out[name] = redact(name, value)
    return out


@contextmanager
def image_span(name: str, **attrs: Any) -> Iterator[trace.Span]:
    """Attribute names use `__` for dots: `image__engine_id="gpt-image-2"`."""
    with _tracer.start_as_current_span(name, attributes=attributes(**attrs)) as current:
        yield current


def set_image_attrs(current: trace.Span, **attrs: Any) -> None:
    current.set_attributes(attributes(**attrs))
