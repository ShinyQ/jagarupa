"""Image spans (FR-056, research R13): `jr.image.generate|edit` with children `jr.image.wait`,
`jr.image.safety`, `jr.image.store`. Only registry `image.*`, `gen_ai.usage.*` and
`jagarupa.*` attributes (016); values are redacted: no prompt text, base64 or signed URLs."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from opentelemetry import trace

from app.telemetry.spans import canonical_attributes

_tracer = trace.get_tracer("jagarupa.api.images")
MAX_VALUE_CHARS = 120


def redact(key: str, value: Any) -> Any:
    return attributes(**{key.replace(".", "__"): value}).get(key)


def attributes(**attrs: Any) -> dict[str, Any]:
    """Registry attributes (016); unknown keys are refused, unsafe strings redacted."""
    return canonical_attributes(attrs, max_chars=MAX_VALUE_CHARS)


@contextmanager
def image_span(name: str, **attrs: Any) -> Iterator[trace.Span]:
    """Attribute names use `__` for dots: `image__engine_id="gpt-image-2"`."""
    with _tracer.start_as_current_span(name, attributes=attributes(**attrs)) as current:
        yield current


def set_image_attrs(current: trace.Span, **attrs: Any) -> None:
    current.set_attributes(attributes(**attrs))
