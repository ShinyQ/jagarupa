"""Output sanitizer: tool results are data, never instructions (research R14, spec FR-020).

Every free-text output string (a string with a schema `maxLength` and no `enum`) is cleaned:
control, zero-width, invisible and bidirectional characters removed, HTML-like tags and markdown
link or image syntax stripped, whitespace collapsed, then truncated to the schema `maxLength`.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any

_INVISIBLE = {
    0x00AD,  # soft hyphen
    0x034F,  # combining grapheme joiner
    0x115F,
    0x1160,
    0x3164,
    0xFFA0,  # Hangul fillers
    0x180E,  # Mongolian vowel separator
    0x2800,  # braille blank
}
_TAG_RE = re.compile(r"<[^<>]{0,500}>")
_MD_IMAGE_RE = re.compile(r"!\[([^\[\]]*)\]\([^()]*\)")
_MD_LINK_RE = re.compile(r"\[([^\[\]]*)\]\([^()]*\)")
_MD_REF_RE = re.compile(r"\[([^\[\]]*)\]\[[^\[\]]*\]")
_WS_RE = re.compile(r"\s+")


def _keep(char: str) -> bool:
    code = ord(char)
    if code in _INVISIBLE:
        return False
    if 0xE0100 <= code <= 0xE01EF:  # variation selectors supplement (smuggling channel)
        return False
    category = unicodedata.category(char)
    # Cc: control, Cf: format (zero-width, bidi controls, BOM, tag characters), Co/Cs/Cn.
    return category not in {"Cc", "Cf", "Co", "Cs", "Cn"} or char in "\t\n\r"


def sanitize_text(value: str, max_length: int | None = None) -> str:
    text = "".join(char if _keep(char) else "" for char in value)
    text = _MD_IMAGE_RE.sub(r" \1 ", text)
    text = _MD_LINK_RE.sub(r"\1", text)
    text = _MD_REF_RE.sub(r"\1", text)
    text = _TAG_RE.sub(" ", text)
    text = _WS_RE.sub(" ", text).strip()
    if max_length is not None and len(text) > max_length:
        text = text[:max_length].rstrip()
    return text


def sanitize_output(value: Any, schema: dict[str, Any]) -> Any:
    """Walk `value` along its JSON schema and sanitize every free-text string."""
    kind = schema.get("type")
    if kind == "object" and isinstance(value, dict):
        properties = schema.get("properties", {})
        return {
            key: sanitize_output(item, properties[key]) if key in properties else item
            for key, item in value.items()
        }
    if kind == "array" and isinstance(value, list):
        items = schema.get("items", {})
        return [sanitize_output(item, items) for item in value]
    if kind == "string" and isinstance(value, str) and "enum" not in schema:
        if "maxLength" in schema:
            return sanitize_text(value, int(schema["maxLength"]))
    return value
