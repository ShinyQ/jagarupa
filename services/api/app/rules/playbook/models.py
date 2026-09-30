"""Playbook guidance shapes (contracts/rules/playbook-guidance.v1.schema.json, data-model 12).

Platform content only: no tenant ids anywhere. Guidance is advisory and never changes a finding.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

RULE_ID = re.compile(r"^[A-Z][A-Z0-9]{1,9}(-[A-Z0-9]{1,10}){1,3}$")
VERSION = re.compile(r"^pb-[0-9]{8}-[a-f0-9]{8}$")
SOURCE_FILE = re.compile(r"^umkm/[a-z0-9-]{3,60}\.md$")
MAX_RULE_IDS = 5
MAX_CITATIONS_PER_RULE = 3
MAX_EXCERPT = 300

GuidanceStatus = Literal["ok", "reused", "degraded", "disabled"]
GuidanceMode = Literal["minimal", "ga_minimal", "none"]
Effort = Literal["minimal", "low"]


class PlaybookCitation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    refId: str = Field(max_length=20)
    sourceFile: str = Field(pattern=SOURCE_FILE.pattern)
    section: str | None = Field(default=None, max_length=200)
    ruleIds: list[str] = Field(default_factory=list, max_length=10)
    excerpt: str = Field(max_length=MAX_EXCERPT)
    playbookVersion: str = Field(pattern=VERSION.pattern)


class PlaybookGuidanceItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ruleId: str = Field(pattern=RULE_ID.pattern)
    citations: list[PlaybookCitation] = Field(default_factory=list, max_length=3)


class PlaybookGuidance(BaseModel):
    """Return shape of `PlaybookRetriever.guidance_for_findings` (playbook-guidance.v1)."""

    model_config = ConfigDict(extra="forbid")

    schemaVersion: Literal[1] = 1
    status: GuidanceStatus
    mode: GuidanceMode
    playbookVersion: str | None = Field(default=None, pattern=VERSION.pattern)
    items: list[PlaybookGuidanceItem] = Field(default_factory=list, max_length=20)
    droppedForSafety: int = Field(default=0, ge=0)
    latencyMs: int = Field(default=0, ge=0)

    def citations_for(self, rule_id: str) -> list[PlaybookCitation]:
        for item in self.items:
            if item.ruleId == rule_id:
                return list(item.citations)
        return []

    def as_doc(self) -> dict:
        return self.model_dump(mode="json", exclude_none=True)

    @classmethod
    def disabled(cls) -> PlaybookGuidance:
        return cls(status="disabled", mode="none")

    @classmethod
    def degraded(cls, latency_ms: int = 0, dropped: int = 0) -> PlaybookGuidance:
        return cls(status="degraded", mode="none", latencyMs=latency_ms, droppedForSafety=dropped)


@dataclass(frozen=True)
class Passage:
    """One extractive chunk parsed from a retrieve response (internal, before G3)."""

    ref_id: str
    source_file: str
    section: str | None
    rule_ids: tuple[str, ...]
    text: str

    def citation(self, version: str) -> PlaybookCitation:
        from app.rules.playbook.citations import excerpt

        section = self.section[:200] if self.section else None
        return PlaybookCitation(
            refId=self.ref_id[:20],
            sourceFile=self.source_file,
            section=section,
            ruleIds=list(self.rule_ids)[:10],
            excerpt=excerpt(self.text),
            playbookVersion=version,
        )


@dataclass
class RetrievalResult:
    """`retrieve` detail used by the ask direct mode: citations plus the applied fallback."""

    citations: list[PlaybookCitation] = field(default_factory=list)
    mode: Literal["low", "minimal", "ga_minimal"] = "low"
    dropped: int = 0
    playbook_version: str | None = None


class PlaybookUnavailable(Exception):
    """The knowledge base (or the manifest) did not answer: callers degrade."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason
