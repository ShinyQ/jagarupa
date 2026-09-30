"""Composer run events (T018, FR-056): `composer.asset_ready`, `composer.completed` and
`agent.step` phases. Payloads carry ids, enums and counts only: no text, URLs or tenant ids."""

from __future__ import annotations

from typing import Any


def asset_ready(doc: dict[str, Any]) -> dict[str, Any]:
    data: dict[str, Any] = {
        "channelId": doc["channelId"],
        "status": doc["status"],
        "attempt": int(doc.get("attempt") or 1),
    }
    if doc.get("status") != "missing":
        data["composedAssetId"] = doc["id"]
    file = doc.get("file") or {}
    for key in ("width", "height", "bytes", "format"):
        if file.get(key) is not None:
            data[key] = file[key]
    if doc.get("missingReason"):
        data["reasonCode"] = doc["missingReason"]
    return data


def completed(docs: list[dict[str, Any]], catalog_version: int, attempt: int) -> dict[str, Any]:
    status = [d["status"] for d in docs]
    return {
        "composed": status.count("composed"),
        "missing": status.count("missing"),
        "blocked": status.count("blocked"),
        "catalogVersion": catalog_version,
        "attempt": attempt,
    }


def step(status: str, phase: str, **params: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "agent": "composer",
        "status": status,
        "messageKey": f"timeline.agent.composer.{status}",
        "phase": phase,
    }
    clean = {k: v for k, v in params.items() if isinstance(v, str | int | float | bool)}
    if clean:
        data["params"] = clean
    return data
