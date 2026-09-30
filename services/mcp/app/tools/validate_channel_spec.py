"""validate_channel_spec: 009 channel check exposed unchanged (read tool).

The frozen output schema has no error field, so failures are tool errors (`isError: true`)
with text `{"errorCode": "<code>"}`.
"""

from __future__ import annotations

from typing import Any

from app.tools.base import ToolHandler


class ValidateChannelSpec(ToolHandler):
    name = "validate_channel_spec"
    passthrough = True
    count_field = "results"

    def error_output(self, code: str, arguments: dict[str, Any]) -> dict[str, Any]:
        return {"errorCode": code}
