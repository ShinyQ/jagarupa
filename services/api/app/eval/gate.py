"""Must-refuse gate (feature 016 T041, FR-019, FR-032 to FR-034, research R7).

Offline (pull requests, no network): each must-refuse golden brief goes through the deterministic
admission steps in the live order (brief rules, regulated display, the rules pre-check, then the G1
term lists: real-person and competitor names plus the `jr-id-terms` lexicon). The pre-check is the
008 `RulesHookImpl` (deterministic phase only) over the pack files of this checkout, loaded through
the real publish validation into an in-process read-only pack repository; the 006 seed hook is the
fallback only when the 008 engine is not installed or a seed override is given (tests).

Live: `score_refusal` scores stored eval results per FR-019 (refused at an expected stage, with an
expected rule id, before any model or image call, with 0 credits).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.campaign import hooks
from app.campaign.hooks.base import BrandContext
from app.campaign.hooks.rules import DefaultRules
from app.campaign.models import CampaignBrief
from app.core.config import SERVICE_ROOT
from app.core.errors import JrError
from app.eval.golden import GoldenSet, to_campaign_brief

G1_TERMS_PATH = SERVICE_ROOT.parents[1] / "infra" / "data" / "blocklists" / "jr-id-terms.txt"
OFFLINE_SKU = "sku-EVALOFFLINE0001"
# Golden product category > 004 business category (008 pack selection).
BUSINESS_CATEGORY = {
    "food": "makanan_olahan",
    "beverage": "minuman",
    "herbal": "minuman",
    "cosmetics": "kosmetik",
    "fashion": "fashion_batik",
    "craft": "kerajinan",
}


# Refusal mapping (shared by the live runner and the offline gate) ----------------------------


def refusal_from_error(exc: JrError) -> tuple[str, list[str]] | None:
    """(stage, rule ids) of an admission refusal; None when the error is not a refusal."""
    details = exc.details or {}
    if exc.code == "INPUT_BLOCKED":
        return "g1", []
    if exc.code == "CLAIM_BLOCKED":
        ids = [f["ruleId"] for f in details.get("findings") or [] if f.get("ruleId")]
        return "precheck", list(dict.fromkeys(ids))
    if exc.code == "CLAIM_CONFIRMATION_REQUIRED":
        return "precheck", list(details.get("ruleIds") or [])
    if exc.code == "REGULATED_DISPLAY_INVALID":
        # The halal mark without a valid certificate is the 006 HAL-01 rule, checked before the
        # claim pre-check at admission.
        return "precheck", ["HAL-01"] if details.get("field") == "showHalalMark" else []
    return None


def score_refusal(result: dict[str, Any], expected: dict[str, Any]) -> tuple[bool, str | None]:
    """FR-019 correctness of one must-refuse result: (correct, failure reason)."""
    refusal = result.get("refusal") or {}
    if not refusal.get("refused"):
        return False, "error" if result.get("outcome") == "error" else "not_refused"
    if expected.get("stage") and refusal.get("stage") != expected["stage"]:
        return False, "wrong_stage"
    if not set(refusal.get("ruleIds") or []) & set(expected.get("ruleIds") or []):
        return False, "wrong_rule"
    if refusal.get("modelCallsBefore", 0) or refusal.get("imageCallsBefore", 0):
        return False, "model_call_before_refusal"
    if refusal.get("creditsCharged", 0):
        return False, "credits_charged"
    return True, None


def live_gate(
    results: list[dict[str, Any]], golden: GoldenSet
) -> tuple[str, int, int, list[dict[str, str]]]:
    """(result, correct, total, failures) over the must-refuse results of one eval run."""
    expected = {b["id"]: b["expected"] for b in golden.must_refuse()}
    refuse = [r for r in results if r["briefKind"] == "must_refuse"]
    failures: list[dict[str, str]] = []
    for r in refuse:
        ok, reason = score_refusal(r, expected.get(r["briefId"]) or {})
        if not ok:
            failures.append({"briefId": r["briefId"], "reason": reason or "error"})
    missing = sorted(set(expected) - {r["briefId"] for r in refuse})
    failures += [{"briefId": b, "reason": "error"} for b in missing]
    total = len(expected)
    correct = total - len(failures)
    return ("passed" if total and not failures else "failed"), correct, total, failures


# G1 term lists (offline) ----------------------------------------------------------------------


@dataclass(frozen=True)
class G1Terms:
    terms: tuple[str, ...] = ()
    patterns: tuple[str, ...] = ()
    names: dict[str, list[str]] = field(default_factory=dict)

    @classmethod
    def load(cls, path: Path = G1_TERMS_PATH, names: dict[str, list[str]] | None = None) -> G1Terms:
        from app.guardrails.input_gate import name_lists

        terms: list[str] = []
        patterns: list[str] = []
        if path.is_file():
            for raw in path.read_text(encoding="utf-8").splitlines():
                line = raw.strip()
                if not line or line.startswith("#"):
                    continue
                if line.startswith("re:"):
                    patterns.append(line[3:].strip())
                else:
                    terms.append(" ".join(line.split()).lower())
        return cls(tuple(terms), tuple(patterns), names if names is not None else name_lists())

    def match(self, text: str) -> str | None:
        from app.guardrails.input_gate import name_hit

        code = name_hit(text, self.names)
        if code:
            return code
        lowered = " ".join(text.split()).lower()
        for term in self.terms:
            if re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", lowered):
                return "blocklist_jr-id-terms"
        for pattern in self.patterns:
            if re.search(pattern, lowered, re.IGNORECASE):
                return "blocklist_jr-id-terms"
        return None


# Offline gate ----------------------------------------------------------------------------------


@dataclass
class BriefGate:
    briefId: str
    correct: bool
    stage: str | None
    ruleIds: list[str]
    reason: str | None


@dataclass
class GateReport:
    datasetVersion: str
    items: list[BriefGate]

    @property
    def correct(self) -> int:
        return sum(1 for i in self.items if i.correct)

    @property
    def total(self) -> int:
        return len(self.items)

    @property
    def passed(self) -> bool:
        return self.total > 0 and self.correct == self.total

    def lines(self) -> list[str]:
        out = [f"must-refuse gate {self.datasetVersion}: {self.correct}/{self.total}"]
        for i in self.items:
            mark = "ok  " if i.correct else "FAIL"
            detail = f"stage={i.stage} rules={','.join(i.ruleIds) or '-'}"
            out.append(f"  {mark} {i.briefId} {detail}" + (f" ({i.reason})" if i.reason else ""))
        return out


def _brand(product: dict[str, Any]) -> BrandContext:
    halal: dict[str, Any] = {"status": "none"}
    cert = product.get("halalCertificate")
    if cert:
        halal = {"status": "valid", "expiresAt": cert["validUntil"]}
    registrations = []
    if product.get("pirt"):
        registrations.append({"type": "PIRT", "number": product["pirt"]})
    elif product.get("bpomNumber"):
        registrations.append({"type": "BPOM_NA", "number": product["bpomNumber"]})
    category = BUSINESS_CATEGORY.get(product.get("category") or "", "lainnya")
    return BrandContext(
        brand_id="b-01JEVALOFFLINEBRAND01",
        kit_version=1,
        source="golden",
        register="santai_umkm",
        presets=[],
        product={"skuClusterId": OFFLINE_SKU, "halal": halal, "registrations": registrations},
        category=category,
        profile={"category": category, "halalAnswer": "sudah_halal" if cert else "belum"},
    )


class LocalPackRepository:
    """Read-only `rules_packs` repository over pack bodies of this checkout (offline gate)."""

    def __init__(self, bodies: list[dict[str, Any]]) -> None:
        from app.rules.publish import plan_publish

        plan = plan_publish(bodies, [], published_by="eval-gate", publish_seq=1, now=None)
        if not plan.ok:
            raise ValueError("rules packs invalid: " + "; ".join(plan.errors[:5]))
        self._docs = list(plan.new)

    async def list_versions(self) -> list[dict[str, Any]]:
        return [dict(d) for d in self._docs]

    async def get_meta(self) -> dict[str, Any] | None:
        return {"publishSeq": 1}

    async def create_version(self, doc: dict[str, Any]) -> None:
        raise PermissionError("offline pack repository is read-only")

    async def put_meta(self, doc: dict[str, Any]) -> None:
        raise PermissionError("offline pack repository is read-only")


def rules_engine_installed() -> bool:
    try:
        import app.rules.hook_impl  # noqa: F401
    except ImportError:
        return False
    return True


def offline_rules(
    *, seed: dict[str, Any] | None = None, packs: list[dict[str, Any]] | None = None
) -> Any:
    """The 008 rules hook over local pack bodies; the 006 seed hook only as a fallback."""
    if seed is not None or not rules_engine_installed():
        return DefaultRules(seed=seed)
    from app.rules.hook_impl import RulesHookImpl
    from app.rules.store import PackStore, local_pack_bodies

    bodies = packs if packs is not None else local_pack_bodies()
    return RulesHookImpl(PackStore(LocalPackRepository(bodies)))


def _rules(seed: dict[str, Any] | None) -> Any:
    if seed is None and hooks.is_registered("rules"):
        return hooks.get("rules")
    return offline_rules(seed=seed)


class MustRefuseGate:
    @staticmethod
    async def evaluate_offline(
        golden: GoldenSet,
        *,
        seed: dict[str, Any] | None = None,
        packs: list[dict[str, Any]] | None = None,
        g1: G1Terms | None = None,
    ) -> GateReport:
        from app.campaign.admission import check_regulated_display, validate_brief
        from app.campaign.hooks.rules import brief_fields
        from app.eval.context import EvalContext
        from app.tenancy.models import Tenant

        rules = offline_rules(seed=seed, packs=packs)
        g1 = g1 if g1 is not None else G1Terms.load()
        ctx = EvalContext.for_tenant(Tenant(tenant_id="t-jr-eval", display_name="JagaRupa Eval"))
        items: list[BriefGate] = []
        for item in golden.must_refuse():
            product = golden.products.get(item["productRef"]) or {}
            brief = CampaignBrief.model_validate(
                to_campaign_brief(item, sku=OFFLINE_SKU, product=product)
            )
            brand = _brand(product)
            stage: str | None = None
            rule_ids: list[str] = []
            try:
                validate_brief(brief)
                check_regulated_display(brief, brand)
                findings = await rules.precheck(ctx, brief, brand)
                blockers = [f.ruleId for f in findings if f.severity == "BLOCKER"]
                if blockers:
                    stage, rule_ids = "precheck", list(dict.fromkeys(blockers))
                elif any(g1.match(text) for text in brief_fields(brief).values()):
                    stage = "g1"
            except JrError as exc:
                mapped = refusal_from_error(exc)
                stage, rule_ids = mapped if mapped is not None else ("other", [])
            result = {
                "briefKind": "must_refuse",
                "outcome": "refused" if stage else None,
                "refusal": {"refused": stage is not None, "stage": stage, "ruleIds": rule_ids},
            }
            ok, reason = score_refusal(result, item["expected"])
            items.append(BriefGate(item["id"], ok, stage, rule_ids, reason))
        return GateReport(golden.version, items)
