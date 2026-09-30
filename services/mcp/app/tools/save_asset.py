"""save_asset: save one composed asset of a finished run as a final asset (workflow only).

Never approves anything; connection callers are refused with CALLER_NOT_ALLOWED before the api.
"""

from __future__ import annotations

from typing import Any

from app.tools.base import COMPOSED_ASSET_RE, ToolHandler


class SaveAsset(ToolHandler):
    name = "save_asset"

    def check(self, arguments: dict[str, Any]) -> bool:
        # idempotencyKey is runId:composedAssetId; its asset part must match the argument.
        key = str(arguments.get("idempotencyKey", ""))
        return key.rpartition(":")[2] == arguments.get("composedAssetId")

    def error_output(self, code: str, arguments: dict[str, Any]) -> dict[str, Any]:
        composed = arguments.get("composedAssetId", "")
        if not isinstance(composed, str) or not COMPOSED_ASSET_RE.fullmatch(composed):
            composed = ""
        return {
            "ok": False,
            "finalAssetId": "",
            "composedAssetId": composed,
            "campaignId": "",
            "reviewStatus": "none",
            "version": 0,
            "indexed": False,
            "createdAt": "",
            "errorCode": code,
        }

    def result_count(self, output: dict[str, Any]) -> int:
        return 1 if output.get("ok") else 0
