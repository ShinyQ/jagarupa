"""G1 input gate (FR-009, research R8; 001 FR-053, FR-054).

`ContentSafetyGate` screens every free-text brief field (joined with field markers): the curated
real-person and competitor name list (`config/g1_names.yaml`), Azure AI Content Safety Prompt
Shields (`text:shieldPrompt`, user prompt attack) and text analysis (`text:analyze`) with the
blocklists `jr-id-terms` and `jr-brand-banned` (`haltOnBlocklistHit`). Severity policy for input:
0 passes, 2 or more blocks. Reason codes: `prompt_attack`, `harm_<category>`, `blocklist_<list>`,
`real_person`, `competitor`. The whole check has a 3 s budget; any error or timeout fails closed
(`G1_UNAVAILABLE` via `run_gate`). Capitalized name sequences not on the lists are only flagged on
the decision for the rules hook, never blocked. `AllowAllGate` remains for tests and local runs
without Content Safety.
"""

from __future__ import annotations

import asyncio
import logging
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Protocol

import yaml

from app.core.ids import iso

logger = logging.getLogger(__name__)

NAMES_PATH = Path(__file__).resolve().parents[2] / "config" / "g1_names.yaml"
CONTENT_SAFETY_API_VERSION = "2024-09-01"
G1_BLOCKLISTS = ("jr-id-terms", "jr-brand-banned")
G1_BUDGET_SECONDS = 3.0
BLOCK_SEVERITY = 2
HARM_CODES = {
    "Hate": "harm_hate",
    "SelfHarm": "harm_self_harm",
    "Sexual": "harm_sexual",
    "Violence": "harm_violence",
}
_NAME_SEQUENCE = re.compile(r"\b([A-Z][a-z]{2,})\s+([A-Z][a-z]{2,})\b")


@dataclass(frozen=True)
class GateInput:
    tenant_id: str
    user_id: str
    run_kind: str
    text_fields: dict[str, str] = field(default_factory=dict)
    locale: str = "id"


@dataclass(frozen=True)
class BlocklistHit:
    """Internal only (015): which blocklist item matched. Never serialized to the API, events or
    audit text; the voice screening uses it to tell claim terms from other blocked terms."""

    blocklist: str
    item_id: str
    term: str


@dataclass(frozen=True)
class GateDecision:
    allow: bool
    reason_code: str
    gate_version: str
    checked_at: str = field(default_factory=iso)
    error: bool = False
    field: str | None = None
    flags: tuple[str, ...] = ()
    blocklist_hits: tuple[BlocklistHit, ...] = ()

    def as_doc(self) -> dict:
        doc = {
            "allow": self.allow,
            "reasonCode": self.reason_code,
            "gateVersion": self.gate_version,
            "checkedAt": self.checked_at,
        }
        if self.field:
            doc["field"] = self.field
        if self.flags:
            doc["flags"] = list(self.flags)
        return doc


class InputGate(Protocol):
    version: str

    async def check(self, data: GateInput) -> GateDecision: ...


class AllowAllGate:
    version = "g1-noop-1"

    async def check(self, data: GateInput) -> GateDecision:  # noqa: ARG002 - hook point
        return GateDecision(allow=True, reason_code="ALLOWED", gate_version=self.version)


class FailClosedGate:
    """Used when no Content Safety endpoint is configured outside development: every input with
    free text is refused with `G1_UNAVAILABLE` (FR-009 fail closed). Runs without free text (for
    example replays) have nothing to screen and pass."""

    version = "g1-unconfigured-1"

    async def check(self, data: GateInput) -> GateDecision:
        if not any(v and v.strip() for v in data.text_fields.values()):
            return GateDecision(allow=True, reason_code="ALLOWED", gate_version=self.version)
        return GateDecision(
            allow=False, reason_code="G1_UNAVAILABLE", gate_version=self.version, error=True
        )


def unconfigured_gate(app_env: str) -> InputGate:
    """G1 without Content Safety: allow all only in development, else fail closed."""
    if (app_env or "").strip().lower() == "development":
        return AllowAllGate()
    return FailClosedGate()


async def run_gate(gate: InputGate, data: GateInput, timeout_seconds: float) -> GateDecision:
    """Run the gate with a timeout; any error or timeout blocks with `G1_UNAVAILABLE`."""
    try:
        return await asyncio.wait_for(gate.check(data), timeout=timeout_seconds)
    except Exception as exc:  # noqa: BLE001 - fail closed on anything
        logger.warning("G1 gate failed closed: %s", type(exc).__name__)
        return GateDecision(
            allow=False,
            reason_code="G1_UNAVAILABLE",
            gate_version=getattr(gate, "version", "unknown"),
            error=True,
        )


# Name check ---------------------------------------------------------------------------------


@lru_cache
def name_lists(path: str | None = None) -> dict[str, list[str]]:
    with Path(path or NAMES_PATH).open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    out = {}
    for key in ("realPeople", "competitors"):
        values = data.get(key)
        if not isinstance(values, list):
            raise ValueError(f"g1_names.yaml: missing {key}")
        out[key] = [str(v).strip() for v in values if str(v).strip()]
    return out


@lru_cache(maxsize=1024)
def _term(term: str) -> re.Pattern[str]:
    return re.compile(r"(?<!\w)" + re.escape(term.lower()) + r"(?!\w)")


def name_hit(text: str, names: dict[str, list[str]]) -> str | None:
    lowered = text.lower()
    for key, code in (("realPeople", "real_person"), ("competitors", "competitor")):
        if any(_term(n).search(lowered) for n in names.get(key, [])):
            return code
    return None


def possible_names(text: str) -> bool:
    return _NAME_SEQUENCE.search(text) is not None


# Content Safety -----------------------------------------------------------------------------


@dataclass
class TextAnalysis:
    severities: dict[str, int] = field(default_factory=dict)
    blocklists_hit: list[str] = field(default_factory=list)
    blocklist_hits: list[BlocklistHit] = field(default_factory=list)


class TextSafetyClient(Protocol):
    async def shield_prompt(self, text: str) -> bool:
        """True when a user prompt attack is detected."""

    async def analyze(self, text: str, blocklists: list[str]) -> TextAnalysis: ...


class ContentSafetyTextClient:
    """REST client for `text:shieldPrompt` and `text:analyze` with an Entra token (keyless)."""

    def __init__(
        self, endpoint: str, credential: Any = None, timeout: float = G1_BUDGET_SECONDS
    ) -> None:
        if not endpoint:
            raise RuntimeError("AZURE_CONTENT_SAFETY_ENDPOINT is not configured")
        self._endpoint = endpoint.rstrip("/")
        self._credential = credential
        self._timeout = timeout
        self._client: Any = None

    async def _headers(self) -> dict[str, str]:
        if self._credential is None:
            from azure.identity.aio import DefaultAzureCredential

            self._credential = DefaultAzureCredential()
        token = await self._credential.get_token("https://cognitiveservices.azure.com/.default")
        return {"Authorization": f"Bearer {token.token}"}

    async def _post(self, operation: str, body: dict[str, Any]) -> dict[str, Any]:
        import httpx

        if self._client is None:
            self._client = httpx.AsyncClient(timeout=self._timeout)
        response = await self._client.post(
            f"{self._endpoint}/contentsafety/text:{operation}",
            params={"api-version": CONTENT_SAFETY_API_VERSION},
            headers=await self._headers(),
            json=body,
        )
        response.raise_for_status()
        return response.json()

    async def shield_prompt(self, text: str) -> bool:
        data = await self._post("shieldPrompt", {"userPrompt": text[:10000], "documents": []})
        return bool((data.get("userPromptAnalysis") or {}).get("attackDetected"))

    async def analyze(self, text: str, blocklists: list[str]) -> TextAnalysis:
        data = await self._post(
            "analyze",
            {
                "text": text[:10000],
                "blocklistNames": list(blocklists),
                "haltOnBlocklistHit": bool(blocklists),
                "outputType": "FourSeverityLevels",
            },
        )
        severities = {
            str(item.get("category")): int(item.get("severity") or 0)
            for item in data.get("categoriesAnalysis") or []
        }
        hits = [
            str(m.get("blocklistName"))
            for m in data.get("blocklistsMatch") or []
            if m.get("blocklistName")
        ]
        items = [
            BlocklistHit(
                blocklist=str(m.get("blocklistName")),
                item_id=str(m.get("blocklistItemId") or ""),
                term=str(m.get("blocklistItemText") or ""),
            )
            for m in data.get("blocklistsMatch") or []
            if m.get("blocklistName")
        ]
        return TextAnalysis(
            severities=severities, blocklists_hit=list(dict.fromkeys(hits)), blocklist_hits=items
        )

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
        if self._credential is not None and hasattr(self._credential, "close"):
            await self._credential.close()


def display_field(name: str) -> str:
    """`claims.0` -> `claims[0]`; other keys (`keyMessage`, `promo.headline`) unchanged."""
    head, _, tail = name.rpartition(".")
    return f"{head}[{tail}]" if head and tail.isdigit() else name


def join_fields(fields: dict[str, str]) -> str:
    return "\n".join(f"[{name}] {value}" for name, value in fields.items() if value)


class ContentSafetyGate:
    version = "g1-cs-1"

    def __init__(
        self,
        client: TextSafetyClient,
        *,
        blocklists: list[str] | tuple[str, ...] = G1_BLOCKLISTS,
        names: dict[str, list[str]] | None = None,
        budget_seconds: float = G1_BUDGET_SECONDS,
    ) -> None:
        self.client = client
        self.blocklists = [b for b in blocklists if b in G1_BLOCKLISTS] or list(G1_BLOCKLISTS)
        self.names = names if names is not None else name_lists()
        self.budget_seconds = budget_seconds

    def _block(
        self,
        code: str,
        field_name: str | None = None,
        hits: tuple[BlocklistHit, ...] = (),
    ) -> GateDecision:
        return GateDecision(
            allow=False,
            reason_code=code,
            gate_version=self.version,
            field=display_field(field_name) if field_name else None,
            blocklist_hits=hits,
        )

    def _verdict(self, attack: bool, analysis: Any) -> str | None:
        if attack:
            return "prompt_attack"
        if analysis.blocklists_hit:
            return f"blocklist_{analysis.blocklists_hit[0]}"
        for category, code in HARM_CODES.items():
            if analysis.severities.get(category, 0) >= BLOCK_SEVERITY:
                return code
        return None

    async def _attribute(self, fields: dict[str, str], code: str) -> str | None:
        """Name the field that triggered a block on the joined text (CHK025): re-screen the
        fields one by one with the check that fired; None when it cannot be attributed."""

        async def one(value: str) -> str | None:
            if code == "prompt_attack":
                return code if await self.client.shield_prompt(value) else None
            return self._verdict(False, await self.client.analyze(value, self.blocklists))

        try:
            async with asyncio.timeout(self.budget_seconds):
                found = await asyncio.gather(*(one(v) for v in fields.values()))
        except Exception:  # noqa: BLE001 - the block stands; only the field name is missing
            return None
        for name, hit in zip(fields, found, strict=True):
            if hit == code:
                return name
        return next((name for name, hit in zip(fields, found, strict=True) if hit), None)

    async def check(self, data: GateInput) -> GateDecision:
        fields = {k: v for k, v in data.text_fields.items() if v and v.strip()}
        if not fields:
            return GateDecision(allow=True, reason_code="ALLOWED", gate_version=self.version)
        for name, value in fields.items():
            code = name_hit(value, self.names)
            if code:
                return self._block(code, name)
        text = join_fields(fields)
        async with asyncio.timeout(self.budget_seconds):
            attack, analysis = await asyncio.gather(
                self.client.shield_prompt(text), self.client.analyze(text, self.blocklists)
            )
        blocked = self._verdict(attack, analysis)
        if blocked:
            name = (
                next(iter(fields)) if len(fields) == 1 else await self._attribute(fields, blocked)
            )
            hits = (
                tuple(getattr(analysis, "blocklist_hits", None) or ())
                if blocked.startswith("blocklist_")
                else ()
            )
            return self._block(blocked, name, hits)
        flags = ("possible_real_person",) if any(possible_names(v) for v in fields.values()) else ()
        return GateDecision(
            allow=True, reason_code="ALLOWED", gate_version=self.version, flags=flags
        )
