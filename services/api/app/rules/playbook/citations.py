"""Parse extractive knowledge base output into playbook passages and citations (FR-073).

Two inputs share one parser:
- the `retrieve` REST response of `kb-umkm-playbook` (`response[].content[].text` holds a JSON
  array of chunks `{ref_id, title, content}`; `references[]` maps `id` to `blobUrl`/`docKey`),
- the `knowledge_base_retrieve` MCP tool output seen in the agent stream (same chunk array, or
  the full response object, as text).
Section headings carry the rule ids they explain: `## Klaim kesehatan pada makanan [BPOM-FOOD-01]`.
Chunks without a playbook file path are dropped (citations must name a file in `umkm/`).
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping
from typing import Any
from urllib.parse import unquote

from app.rules.playbook.models import MAX_EXCERPT, RULE_ID, SOURCE_FILE, Passage

_HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(?P<title>.+?)\s*\[(?P<ids>[A-Z0-9][A-Z0-9 ,;-]*)\]\s*$")
_ANY_HEADING = re.compile(r"^\s{0,3}#{1,6}\s+")
_FILE = re.compile(r"umkm/[a-z0-9-]{3,60}\.md")
_MARKUP = re.compile(r"[*_`>|]+")
_SPACES = re.compile(r"\s+")


def heading_tags(text: str) -> tuple[str | None, tuple[str, ...]]:
    """First tagged heading title and the union of rule ids of every tagged heading."""
    section: str | None = None
    ids: list[str] = []
    for line in (text or "").splitlines():
        match = _HEADING.match(line)
        if not match:
            continue
        if section is None:
            section = _SPACES.sub(" ", _MARKUP.sub("", match.group("title"))).strip() or None
        for raw in re.split(r"[\s,;]+", match.group("ids")):
            if RULE_ID.match(raw) and raw not in ids:
                ids.append(raw)
    return section, tuple(ids)


def excerpt(text: str, limit: int = MAX_EXCERPT) -> str:
    """Body text without headings or markup, whitespace collapsed, at most `limit` characters."""
    lines = [line for line in (text or "").splitlines() if not _ANY_HEADING.match(line)]
    body = _SPACES.sub(" ", _MARKUP.sub("", " ".join(lines))).strip()
    if len(body) <= limit:
        return body
    cut = body[: limit - 3]
    space = cut.rfind(" ")
    if space > limit // 2:
        cut = cut[:space]
    return cut.rstrip(" ,.;:") + "..."


def source_file(*candidates: Any) -> str | None:
    for value in candidates:
        if not isinstance(value, str) or not value:
            continue
        match = _FILE.search(unquote(value))
        if match and SOURCE_FILE.match(match.group(0)):
            return match.group(0)
    return None


def _chunks_from_text(text: str) -> list[Mapping[str, Any]]:
    try:
        data = json.loads(text)
    except (TypeError, ValueError):
        return []
    if isinstance(data, list):
        return [c for c in data if isinstance(c, Mapping)]
    if isinstance(data, Mapping):
        return _chunks_from_response(data)
    return []


def _chunks_from_response(data: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    chunks: list[Mapping[str, Any]] = []
    for message in data.get("response") or []:
        for part in (message or {}).get("content") or []:
            if isinstance(part, Mapping) and isinstance(part.get("text"), str):
                chunks.extend(_chunks_from_text(part["text"]))
    for key in ("chunks", "documents", "results"):
        for item in data.get(key) or []:
            if isinstance(item, Mapping):
                chunks.append(item)
    return chunks


def _references(data: Mapping[str, Any] | None) -> dict[str, Mapping[str, Any]]:
    out: dict[str, Mapping[str, Any]] = {}
    for ref in (data or {}).get("references") or []:
        if isinstance(ref, Mapping) and ref.get("id") is not None:
            out[str(ref["id"])] = ref
    return out


def _passages(
    chunks: Iterable[Mapping[str, Any]], refs: Mapping[str, Mapping[str, Any]]
) -> list[Passage]:
    out: list[Passage] = []
    seen: set[tuple[str, str]] = set()
    for chunk in chunks:
        ref_id = str(chunk.get("ref_id", chunk.get("refId", chunk.get("id", ""))))[:20]
        text = str(chunk.get("content") or chunk.get("text") or "")
        if not ref_id or not text.strip():
            continue
        ref = refs.get(ref_id) or {}
        path = source_file(
            ref.get("blobUrl"),
            ref.get("docKey"),
            (ref.get("sourceData") or {}).get("blobUrl")
            if isinstance(ref.get("sourceData"), Mapping)
            else None,
            chunk.get("blobUrl"),
            chunk.get("url"),
            chunk.get("title"),
            chunk.get("docKey"),
        )
        if path is None:
            continue
        section, ids = heading_tags(text)
        if section is None and isinstance(chunk.get("title"), str):
            title_section, title_ids = heading_tags("# " + chunk["title"])
            section, ids = title_section, ids or title_ids
        key = (path, text.strip())
        if key in seen:
            continue
        seen.add(key)
        out.append(
            Passage(ref_id=ref_id, source_file=path, section=section, rule_ids=ids, text=text)
        )
    return out


def parse_retrieve_response(data: Mapping[str, Any]) -> list[Passage]:
    """Passages of a `retrieve` response (REST JSON shape, camelCase keys)."""
    return _passages(_chunks_from_response(data), _references(data))


def parse_tool_output(output: Any) -> list[Passage]:
    """Passages of a `knowledge_base_retrieve` MCP tool output (text, list or object)."""
    if isinstance(output, Mapping):
        return parse_retrieve_response(output)
    if isinstance(output, list):
        texts = [p.get("text") for p in output if isinstance(p, Mapping)]
        return [p for t in texts if isinstance(t, str) for p in parse_tool_output(t)]
    if not isinstance(output, str):
        return []
    try:
        data = json.loads(output)
    except ValueError:
        return []
    if isinstance(data, Mapping):
        return parse_retrieve_response(data)
    if isinstance(data, list):
        return _passages([c for c in data if isinstance(c, Mapping)], {})
    return []
