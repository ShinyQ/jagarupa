"""Shared tool handler shape: semantic checks, error outputs and result counts."""

from __future__ import annotations

import re
from typing import Any

from app.contracts import ToolContract

COMPOSED_ASSET_RE = re.compile(r"^ca-[0-9A-Za-z]{10,40}$")


class ToolHandler:
    """Subclasses set `name` and may override the hooks below."""

    name: str = ""
    # validate_channel_spec returns the 009 output unchanged and reports failures as isError.
    passthrough: bool = False
    count_field: str = ""

    def __init__(self, contract: ToolContract) -> None:
        self.contract = contract
        error_schema = contract.output_schema.get("properties", {}).get("errorCode", {})
        self.error_codes: frozenset[str] = frozenset(error_schema.get("enum", []))

    def check(self, arguments: dict[str, Any]) -> bool:
        """Semantic checks the flat schema cannot express; False means BAD_ARGS."""
        return True

    def resolve_code(self, code: str, api_code: str = "") -> str:
        if self.passthrough:
            return code
        if api_code and api_code in self.error_codes:
            return api_code
        return code if code in self.error_codes else "INTERNAL"

    def error_output(self, code: str, arguments: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError

    def result_count(self, output: dict[str, Any]) -> int:
        items = output.get(self.count_field) if self.count_field else None
        return len(items) if isinstance(items, list) else 0
