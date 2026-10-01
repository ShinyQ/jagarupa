"""Telemetry value redaction (016 FR-039).

Span values are ids, enums and numbers. Strings longer than 200 characters, signed or SAS URLs,
base64 blobs, email addresses and phone numbers never reach a span: they are replaced with
`REDACTED`. Prompt and response capture stays off for every tenant; `EVAL_SENSITIVE_DATA` may
enable it for the eval tenant only.
"""

from __future__ import annotations

import re
from typing import Any

REDACTED = "[redacted]"
MAX_STRING_CHARS = 200
EVAL_TENANT_ID = "t-jr-eval"

_URL = re.compile(r"[a-z][a-z0-9+.-]*://", re.IGNORECASE)
_SAS = re.compile(r"(^|[?&])(sig|se|sv|sp|skoid|sktid|st|spr|srt|ss)=", re.IGNORECASE)
_BASE64 = re.compile(r"^[A-Za-z0-9+/=_-]{80,}$")
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
# Indonesian mobile numbers (+62 8.., 62 8.., 08..) and any other international number.
_PHONE = re.compile(r"(?<![\w-])(?:(?:\+|00)?62|0)8\d{1,3}[\s.-]?\d{3,4}[\s.-]?\d{3,5}(?!\w)")
_INTL_PHONE = re.compile(r"(?<![\w-])\+\d{1,3}[\s.-]?\d{2,4}[\s.-]?\d{3,4}[\s.-]?\d{3,5}(?!\w)")


def unsafe_reason(text: str) -> str | None:
    """Why a string value may not reach a span, or None when it is safe."""
    if len(text) > MAX_STRING_CHARS:
        return "long"
    if _URL.search(text) or _SAS.search(text):
        return "url"
    if _BASE64.match(text):
        return "base64"
    if _EMAIL.search(text):
        return "email"
    if _PHONE.search(text) or _INTL_PHONE.search(text):
        return "phone"
    return None


def redact_string(text: str) -> tuple[str, str | None]:
    reason = unsafe_reason(text)
    return (REDACTED, reason) if reason else (text, None)


def sensitive_capture_enabled(tenant_id: str | None, settings: Any = None) -> bool:
    """Prompt and response capture: off for every tenant, except the eval tenant when
    `EVAL_SENSITIVE_DATA` is true."""
    if settings is None or not tenant_id:
        return False
    if not bool(getattr(settings, "eval_sensitive_data", False)):
        return False
    return tenant_id == str(getattr(settings, "eval_tenant_id", EVAL_TENANT_ID) or EVAL_TENANT_ID)
