"""Map agent or direct-mode output to `playbook-ask-event.v1` (T069, FR-078, FR-082).

The model cites passages as `[ref:<ref_id>]`; this mapper replaces each known ref with
`{{cite:N}}` (N = marker, numbered by first appearance) and emits one `ask.citation` per new
marker right after the delta that introduced it. Refs that are unknown, or whose passage was
dropped by G3, are removed from the text. Markers split across deltas are held back until
complete. Every event carries every data field (null or empty when unused).
"""

from __future__ import annotations

import re
from typing import Any

from app.rules.playbook.models import PlaybookCitation

MAX_TEXT = 4000
_MARKER = re.compile(r"\s?\[ref:\s*([0-9A-Za-z_-]{1,20})\]|【[^】]{0,40}】")
_HOLD = 32


def empty_data(ask_id: str) -> dict[str, Any]:
    return {
        "askId": ask_id,
        "text": None,
        "citations": [],
        "tool": None,
        "toolStatus": None,
        "noticeCode": None,
        "mode": None,
        "model": None,
        "latencyMs": None,
        "citationCount": None,
        "uncited": None,
        "errorCode": None,
        "retryable": None,
    }


class AskStream:
    def __init__(self, ask_id: str) -> None:
        self.ask_id = ask_id
        self.seq = 0
        self.known: dict[str, PlaybookCitation] = {}
        self.markers: dict[str, int] = {}
        self.cited: list[dict[str, Any]] = []
        self.notices: list[str] = []
        self.tool_calls = 0
        self.tool_refused = 0
        self.text_events = 0
        self._buffer = ""

    # Builders ---------------------------------------------------------------------------

    def event(self, kind: str, **data: Any) -> dict[str, Any]:
        self.seq += 1
        payload = empty_data(self.ask_id)
        payload.update(data)
        return {"type": kind, "seq": self.seq, "data": payload}

    def started(self, mode: str, model: str | None) -> dict[str, Any]:
        return self.event("ask.started", mode=mode, model=model)

    def tool(self, name: str | None, status: str) -> dict[str, Any]:
        if status == "refused":
            self.tool_refused += 1
        elif status == "started":
            self.tool_calls += 1
        return self.event("ask.tool", tool=name, toolStatus=status)

    def notice(self, code: str) -> dict[str, Any] | None:
        if code in self.notices:
            return None
        self.notices.append(code)
        return self.event("ask.notice", noticeCode=code)

    def error(self, code: str, retryable: bool) -> dict[str, Any]:
        return self.event("ask.error", errorCode=code, retryable=retryable)

    def completed(self, mode: str, model: str | None, latency_ms: int) -> list[dict[str, Any]]:
        out = self.flush()
        count = len(self.cited)
        if count == 0:
            notice = self.notice("answer_uncited")
            if notice is not None:
                out.append(notice)
        out.append(
            self.event(
                "ask.completed",
                mode=mode,
                model=model,
                latencyMs=max(latency_ms, 0),
                citationCount=count,
                uncited=count == 0,
            )
        )
        return out

    # Citations and text -----------------------------------------------------------------

    def register(self, citations: list[PlaybookCitation]) -> None:
        for citation in citations:
            self.known[citation.refId] = citation

    def forget(self, ref_ids: set[str]) -> None:
        for ref_id in ref_ids:
            self.known.pop(ref_id, None)

    def _replace(self, text: str) -> tuple[str, list[dict[str, Any]]]:
        new: list[dict[str, Any]] = []

        def sub(match: re.Match[str]) -> str:
            ref_id = match.group(1)
            if not ref_id or ref_id not in self.known:
                return ""
            marker = self.markers.get(ref_id)
            if marker is None:
                marker = len(self.markers) + 1
                self.markers[ref_id] = marker
                item = {"marker": marker, **self.known[ref_id].model_dump(mode="json")}
                self.cited.append(item)
                new.append(item)
            return f" {{{{cite:{marker}}}}}"

        return _MARKER.sub(sub, text), new

    def _emit(self, text: str) -> list[dict[str, Any]]:
        if not text:
            return []
        replaced, new = self._replace(text)
        out: list[dict[str, Any]] = []
        for start in range(0, len(replaced), MAX_TEXT):
            piece = replaced[start : start + MAX_TEXT]
            if piece:
                self.text_events += 1
                out.append(self.event("ask.delta", text=piece))
        if new:
            out.append(self.event("ask.citation", citations=new))
        return out

    def text(self, chunk: str) -> list[dict[str, Any]]:
        data = self._buffer + (chunk or "")
        hold_at = max(data.rfind("["), data.rfind("【"))
        if (
            hold_at != -1
            and len(data) - hold_at <= _HOLD
            and not re.search(r"[\]】]", data[hold_at:])
        ):
            self._buffer = data[hold_at:]
            data = data[:hold_at]
        else:
            self._buffer = ""
        return self._emit(data)

    def flush(self) -> list[dict[str, Any]]:
        data, self._buffer = self._buffer, ""
        return self._emit(data)

    @property
    def has_text(self) -> bool:
        return self.text_events > 0 or bool(self._buffer)
