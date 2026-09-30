"""Composer telemetry (T018, FR-061, constitution X): `jr.composer.*` spans with whitelisted
`jagarupa.*` attributes and counters for missing and blocked assets. No text or URLs."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from opentelemetry import metrics, trace

_tracer = trace.get_tracer("jagarupa.api.composer")
_meter = metrics.get_meter("jagarupa.api.composer")
_missing = _meter.create_counter("jr.composer.missing", description="Channels without a file")
_blocked = _meter.create_counter("jr.composer.blocked", description="Composed files blocked")

ALLOWED = frozenset(
    {
        "jagarupa.tenant",
        "jagarupa.run",
        "jagarupa.channel",
        "jagarupa.generation_mode",
        "jagarupa.catalog_version",
        "jagarupa.asset_status",
        "jagarupa.duration_ms",
        "jagarupa.bytes",
        "jagarupa.quality",
        "jagarupa.attempt",
        "jagarupa.reason_code",
    }
)


def _attrs(values: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in values.items():
        name = key.replace("__", ".")
        if name not in ALLOWED or value is None:
            continue
        out[name] = value if isinstance(value, bool | int | float) else str(value)[:64]
    return out


@contextmanager
def composer_span(name: str, **attrs: Any) -> Iterator[Any]:
    with _tracer.start_as_current_span(f"jr.composer.{name}", attributes=_attrs(attrs)) as span:
        yield span


def set_attrs(span: Any, **attrs: Any) -> None:
    for key, value in _attrs(attrs).items():
        span.set_attribute(key, value)


def count(status: str, channel_id: str, mode: str) -> None:
    labels = {"jagarupa.channel": channel_id, "jagarupa.generation_mode": mode}
    if status == "missing":
        _missing.add(1, labels)
    elif status == "blocked":
        _blocked.add(1, labels)
