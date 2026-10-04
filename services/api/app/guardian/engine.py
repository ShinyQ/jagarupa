"""Guardian engine (T021, T035, T036, T044, T045, data-model section 12, constitution V).

`GuardianEngine.evaluate(ctx, subject)` runs the phases in constitution order for one candidate
(in-loop) or one composed asset (final): safety mapping, code checks (bounded CPU pool, OCR and
embeddings in parallel), a code short-circuit when a regenerate gate failed, the text phase
through the rules hook plus Slop copy checks, the vision first pass and the final judge only when
borderline. Aggregation is data driven; the verdict is stored once per subject, stage and attempt
(idempotent on restart) with both judgments, metrics, usage, versions and evidence crops.
Findings carry i18n message keys and numbers only; fix hints stay internal.
"""

from __future__ import annotations

import asyncio
import io
import logging
import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

import numpy as np
from PIL import Image

from app.campaign.models import Finding, GuardianVerdict, JudgeInfo, PhaseInfo
from app.core.ids import iso
from app.guardian import evidence as ev_files
from app.guardian import safety as safety_mod
from app.guardian.aggregate import Aggregate, Evidence, aggregate
from app.guardian.applicability import (
    applicable_checks,
    brand_criteria,
    load_criteria_map,
)
from app.guardian.checks.base import CheckContext, CheckOutcome, LayoutBox, OcrWord, clamp_box
from app.guardian.checks.code import CODE_CHECKS, detect_people, fingerprint, people_crops
from app.guardian.checks.code.ocr_marks import outside_marks, reconcile_disclaimers
from app.guardian.checks.text.rules_bridge import RulesOutcome, pack_vision_rules, run_rules
from app.guardian.checks.text.slop_text import TEXT_CHECKS
from app.guardian.repository import verdict_id
from app.guardian.telemetry import guardian_span, record_verdict, set_attrs
from app.guardian.vision.escalation import EscalationInput, should_escalate
from app.guardian.vision.prompts import CriterionSpec, JudgeRequest, RuleSpec, vision_rules
from app.telemetry.spans import record_cost, record_text_usage

if TYPE_CHECKING:
    from app.campaign.hooks.base import BrandContext
    from app.core.config import Settings
    from app.guardian.calibration import Calibration
    from app.guardian.definition import MessageMap, SlopDefinitionProvider
    from app.guardian.models import ComposedAssetInput, GateCatalog, SlopDefinition
    from app.guardian.repository import GuardianRepository
    from app.guardian.vision.judge import JudgeCall, VisionJudges
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

MAX_EDGE = 1536
# Rule ids supplied by others (for example a disclaimer's pack rule) without a Guardian message.
GENERIC_MESSAGE = "guardian.rules.generic.seller"
MAX_FINDINGS = 50
SEVERITY_RANK = {"INFO": 0, "MINOR": 1, "MAJOR": 2, "BLOCKER": 3}
# Code checks that decide a hard gate: never capped while uncalibrated.
GATE_CHECK_IDS = frozenset({"SLP-C07", "SLP-C09", "REG-SAFE-01"})
REGENERATE_GATE_CHECKS = frozenset({"SLP-C07"})
PRODUCT_GATE = RuleSpec(
    "PROD-02",
    "exactly one instance of the requested product; no invented variants or extra units",
    "BLOCKER",
    ["regenerate"],
)


@dataclass
class GuardianDeps:
    settings: Settings
    repo: GuardianRepository
    definitions: SlopDefinitionProvider
    calibration: Calibration
    gates: GateCatalog
    messages: MessageMap
    evidence: Any = None
    read: Any = None
    embed: Any = None
    judges: VisionJudges | None = None
    safety_screen: Any = None
    usage: Any = None
    audit: Any = None
    code_slots: asyncio.Semaphore = field(default_factory=lambda: asyncio.Semaphore(2))


@dataclass
class Subject:
    stage: str
    run_id: str
    subject_id: str
    candidate_id: str
    loop: int
    attempt: int
    image: bytes
    brand: BrandContext
    engine_id: str = ""
    product_box: tuple[float, float, float, float] | None = None
    product_mask: np.ndarray | None = None
    cutout: bytes | None = None
    composited: bool = True
    label_text: str | None = None
    sku_cluster_id: str | None = None
    shot_spec: dict[str, Any] | None = None
    candidate_safety: str | None = None
    composed: ComposedAssetInput | None = None
    copy_texts: list[str] = field(default_factory=list)
    brief_facts: list[str] = field(default_factory=list)
    brief_numbers: list[int] = field(default_factory=list)
    loops_left: bool = True
    generative: bool = True
    previous: dict[str, Any] | None = None
    # The run's CampaignBrief (rules conditions such as `show_halal_mark`), None when unknown.
    brief: Any = None


def _last(entries: list[dict[str, Any]]) -> dict[str, Any] | None:
    return entries[-1] if entries else None


@dataclass
class Evaluation:
    verdict: GuardianVerdict
    doc: dict[str, Any]
    route: str
    fingerprint: dict[str, Any] | None = None
    escalated: bool = False
    stored: bool = False


def decode(data: bytes) -> np.ndarray:
    with Image.open(io.BytesIO(data)) as img:
        img = img.convert("RGB")
        scale = MAX_EDGE / max(img.size)
        if scale < 1:
            img = img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS)
        return np.asarray(img, dtype=np.uint8)


def decode_rgba(data: bytes) -> np.ndarray:
    with Image.open(io.BytesIO(data)) as img:
        return np.asarray(img.convert("RGBA"), dtype=np.uint8)


def png(array: np.ndarray) -> bytes:
    out = io.BytesIO()
    Image.fromarray(array).convert("RGB").save(out, "PNG")
    return out.getvalue()


def jpeg(array: np.ndarray, max_edge: int = 1536) -> bytes:
    img = Image.fromarray(array).convert("RGB")
    img.thumbnail((max_edge, max_edge))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=88)
    return out.getvalue()


def product_crop(image: np.ndarray, box: tuple[float, float, float, float]) -> np.ndarray:
    return ev_files.crop(image, box, pad=0.0)


def _metrics(outcomes: list[CheckOutcome]) -> dict[str, dict[str, float]]:
    return {o.check_id: dict(o.metrics) for o in outcomes if o.metrics}


class GuardianEngine:
    def __init__(self, deps: GuardianDeps) -> None:
        self.deps = deps

    # finding construction ---------------------------------------------------------------

    def _criterion_of(self, defn: SlopDefinition, check_id: str) -> str | None:
        for criterion in defn.criteria:
            if check_id in criterion.checks:
                return criterion.id
        for cid, spec in load_criteria_map().brand.items():
            if check_id in (spec.get("checks") or []):
                return cid
        return None

    def finding(
        self,
        defn: SlopDefinition,
        rule_id: str,
        *,
        method: str,
        severity: str | None = None,
        fix: str | None = None,
        target: str | None = None,
        params: dict[str, Any] | None = None,
        region: Any = None,
        evidence: str | None = None,
        fix_hint: str | None = None,
        shot_fields: list[str] | None = None,
        engine_capped: bool = True,
        check_id: str | None = None,
        message_key: str | None = None,
    ) -> Finding:
        check = defn.check(check_id or rule_id)
        sev = severity or (check.severity if check else "MAJOR")
        route = fix or (check.fix if check else "none")
        agent = target or (check.target_agent if check else None)
        if agent is None:
            agent = {"regenerate": "art_director", "rewrite": "copywriter", "post": "composer"}.get(
                route, "none"
            )
        if engine_capped and check is not None:
            sev = self.deps.calibration.cap(
                sev, gate_check=(check_id or rule_id) in GATE_CHECK_IDS, method=check.method
            )
        fields = shot_fields
        if route == "regenerate" and not fields:
            fields = self.deps.messages.shot_spec_fields(rule_id) or None
        gate = "slop" if rule_id.startswith("SLP-") else "brand"
        box = clamp_box(region) if region is not None else None
        clean_params = self.deps.messages.params(rule_id, params or {})
        return Finding(
            ruleId=rule_id,
            checkId=check_id or rule_id,
            severity=sev,  # type: ignore[arg-type]
            fix=route,  # type: ignore[arg-type]
            targetAgent=agent,  # type: ignore[arg-type]
            messageKey=message_key
            or (
                self.deps.messages.key(rule_id)
                if rule_id in self.deps.messages.rules
                else GENERIC_MESSAGE
            ),
            params=clean_params,
            region=list(box) if box else None,
            evidence=(evidence or None) and evidence[:300],
            fixHint=(fix_hint or None) and fix_hint[:300],
            shotSpecFields=(fields or None) if route == "regenerate" else None,
            gate=gate,  # type: ignore[arg-type]
            method=method,  # type: ignore[arg-type]
            criterionId=self._criterion_of(defn, check_id or rule_id),
        )

    def internal(self, rule_id: str, *, needs_review: bool = False, **params: Any) -> Finding:
        return Finding(
            ruleId=rule_id,
            checkId=rule_id,
            severity="INFO",
            fix="none",
            targetAgent="none",
            messageKey=self.deps.messages.key(rule_id),
            params=self.deps.messages.params(rule_id, params),
            gate="brand",
            method="vision" if rule_id == "GRD-JUDGE-01" else "code",
            needsReview=needs_review or None,
        )

    # phases -------------------------------------------------------------------------------

    async def _external(
        self,
        image: np.ndarray,
        subject: Subject,
        crop: np.ndarray | None,
        cutout: np.ndarray | None,
    ) -> tuple[list[OcrWord] | None, dict[str, np.ndarray | None], list[dict[str, Any]]]:
        """OCR and embeddings in parallel; failures become None (reported, never failed)."""
        usage: list[dict[str, Any]] = []
        encoded = await asyncio.to_thread(jpeg, image)

        async def ocr() -> list[OcrWord] | None:
            if self.deps.read is None:
                return None
            try:
                words = await self.deps.read.read(encoded)
            except Exception:  # noqa: BLE001 - GRD-OCR-01
                logger.warning("guardian OCR unavailable")
                return None
            usage.append({"type": "vision_usage", "operation": "read", "calls": 1})
            return words

        async def embed(data: np.ndarray | None) -> np.ndarray | None:
            if self.deps.embed is None or data is None:
                return None
            try:
                vector = await self.deps.embed.embed(await asyncio.to_thread(png, data))
            except Exception:  # noqa: BLE001 - GRD-EMB-01
                logger.warning("guardian embedding unavailable")
                return None
            usage.append({"type": "vision_usage", "operation": "vectorizeImage", "calls": 1})
            return vector

        want_image = subject.stage == "in_loop"
        words, whole, product, original = await asyncio.gather(
            ocr(),
            embed(image if want_image else None),
            embed(crop),
            embed(cutout[..., :3] if cutout is not None else None),
        )
        return words, {"image": whole, "product": product, "cutout": original}, usage

    def _context(
        self,
        subject: Subject,
        image: np.ndarray,
        cutout: np.ndarray | None,
        words: list[OcrWord] | None,
        vectors: dict[str, np.ndarray | None],
        history: list[Any],
    ) -> CheckContext:
        rubric = subject.brand.rubric or {}
        palette: list[str] = []
        forbidden: list[dict[str, Any]] = []
        for criterion in rubric.get("criteria") or []:
            for entries in (criterion.get("palette") or {}).values():
                palette.extend(str(v) for v in (entries or {}).values())
            forbidden.extend(criterion.get("forbidden") or [])
        composed = subject.composed
        spec = subject.shot_spec or {}
        return CheckContext(
            stage=subject.stage,  # type: ignore[arg-type]
            image=image,
            engine_id=subject.engine_id,
            product_box=subject.product_box,
            product_mask=subject.product_mask,
            cutout=cutout,
            composited=subject.composited,
            label_text=subject.label_text,
            product_embedding=vectors.get("product"),
            cutout_embedding=vectors.get("cutout"),
            ocr=words,
            image_embedding=vectors.get("image"),
            history=history,
            negative_space_zone=(spec.get("negativeSpace") or {}).get("zone"),
            palette_hex=palette,
            forbidden=forbidden,
            approved_copy=[c.model_dump() for c in composed.approvedCopy] if composed else [],
            required_disclaimers=(
                [d.model_dump() for d in composed.requiredDisclaimers] if composed else []
            ),
            layout=[
                LayoutBox(i.role, tuple(i.box), i.text, i.fontPx, i.contrast)  # type: ignore[arg-type]
                for i in (composed.layout if composed else [])
            ],
            logo_box=tuple(composed.logoBox) if composed and composed.logoBox else None,  # type: ignore[arg-type]
            brief_numbers=list(subject.brief_numbers),
            grade_recipe=(
                composed.gradeRecipe.model_dump(exclude_none=True)
                if composed and composed.gradeRecipe
                else None
            ),
            ocr_params=self.deps.calibration.ocr,
            copy_texts=list(subject.copy_texts),
            brief_facts=list(subject.brief_facts),
            register=subject.brand.register,
        )

    def _outcome_findings(
        self, defn: SlopDefinition, outcomes: list[CheckOutcome]
    ) -> list[Finding]:
        findings: list[Finding] = []
        for o in outcomes:
            check = defn.check(o.check_id)
            method = check.method if check else "code"
            if o.status == "fail":
                findings.append(
                    self.finding(
                        defn,
                        o.check_id,
                        method=method,
                        severity=o.severity,
                        fix=o.fix,
                        target=o.target_agent,
                        params=o.params,
                        region=o.region,
                        evidence=o.evidence,
                    )
                )
            for extra in o.extra:
                rule_id = str(extra.get("ruleId") or o.check_id)
                findings.append(
                    self.finding(
                        defn,
                        rule_id,
                        method=method,
                        severity=extra.get("severity") or "BLOCKER",
                        fix=extra.get("fix") or "post",
                        target=extra.get("targetAgent") or "composer",
                        params=extra.get("params") or {},
                        region=extra.get("region"),
                        engine_capped=False,
                        check_id=o.check_id if rule_id == o.check_id else rule_id,
                    )
                )
        return findings

    def _judge_request(
        self,
        defn: SlopDefinition,
        subject: Subject,
        present: set[str],
        image: np.ndarray,
        cx: CheckContext,
        outcomes: list[CheckOutcome],
        ocr_unavailable: bool,
        pack: list[dict[str, Any]] | None = None,
    ) -> JudgeRequest:
        checks = applicable_checks(defn, subject.stage, present)
        thresholds = {c.id: self.deps.calibration.params(c.id, subject.engine_id) for c in checks}
        rules = vision_rules(checks, thresholds)
        if "product_present" in present:
            rules.append(PRODUCT_GATE)
        code_decided = {c.id for c in checks if c.method == "code"}
        taken = {r.rule_id for r in rules} | code_decided
        pack_rules = {r["ruleId"]: r for r in pack or [] if r["ruleId"] not in taken}
        rules.extend(
            RuleSpec(r["ruleId"], r["instruction"], r["severity"], [r["fix"]])
            for r in pack_rules.values()
        )
        criteria = [
            CriterionSpec(
                c.id,
                "slop",
                {k: v for k, v in (c.scoring_guide or {}).items()},
            )
            for c in defn.criteria
            if subject.stage in c.stages and "vision" in c.method
        ]
        criteria.extend(
            CriterionSpec(c.criterion_id, "brand")
            for c in brand_criteria(subject.brand.rubric or {}, self.deps.gates, subject.stage)
            if c.vision
        )
        crop = cand = None
        fid = next((o for o in outcomes if o.check_id == "SLP-C09" and o.crops), None)
        if fid is not None:
            crop, cand = fid.crops.get("orig"), fid.crops.get("cand")
        return JudgeRequest(
            stage=subject.stage,
            criteria=criteria,
            rules=rules,
            metrics=_metrics(outcomes),
            ocr_boxes=[
                {"text": w.text[:40], "box": list(w.box), "conf": round(w.confidence, 2)}
                for w in (cx.ocr or [])
            ],
            shot_spec=subject.shot_spec,
            copy_texts=list(subject.copy_texts),
            image=jpeg(image),
            cutout=png(crop) if crop is not None else None,
            product_crop=png(cand) if cand is not None else None,
            people_crops=[jpeg(c, 512) for c in people_crops(cx)] if cx.people_present else [],
            ocr_unavailable=ocr_unavailable,
            code_decided=code_decided,
            pack_rules=pack_rules,
        )

    def _vision_findings(
        self,
        defn: SlopDefinition,
        call: JudgeCall,
        subject: Subject,
        pack: dict[str, dict[str, Any]] | None = None,
    ) -> list[Finding]:
        out: list[Finding] = []
        if call.result is None:
            return out
        for f in call.result.findings:
            check = defn.check(f.ruleId)
            rule = (pack or {}).get(f.ruleId)
            region = None if all(v == 0 for v in f.region) else f.region
            finding = self.finding(
                defn,
                f.ruleId,
                method="text" if check is not None and check.method == "text" else "vision",
                severity=check.severity if check else (rule or {}).get("severity", f.severity),
                fix=f.fix,
                region=region,
                evidence=f.evidence,
                fix_hint=f.fixHint,
                shot_fields=list(f.shotSpecFields) or None,
                message_key=(rule or {}).get("messageKey"),
            )
            if rule is not None and rule.get("verified") is not None:
                finding = finding.model_copy(update={"verified": rule["verified"]})
            out.append(finding)
        return out

    def _ocr_fallback(
        self, defn: SlopDefinition, call: JudgeCall | None, subject: Subject
    ) -> tuple[list[Finding], str | None]:
        """OCR down: stray text judged from the vision `visibleText` (in-loop only)."""
        if call is None or call.result is None or subject.stage != "in_loop":
            return [], None
        stray = []
        for item in call.result.visible_text:
            region = item.get("region")
            if region is None:
                stray.append(item)
                continue
            cxp = (region[0] + region[2] / 2, region[1] + region[3] / 2)
            box = subject.product_box
            inside = box is not None and (
                box[0] <= cxp[0] <= box[0] + box[2] and box[1] <= cxp[1] <= box[1] + box[3]
            )
            if not inside:
                stray.append(item)
        if not stray:
            return [], "pass"
        region = next((s["region"] for s in stray if s.get("region")), None)
        return [
            self.finding(
                defn, "SLP-C07", method="vision", params={"words": len(stray)}, region=region
            )
        ], "fail"

    # evaluation ---------------------------------------------------------------------------

    async def evaluate(self, ctx: TenantContext, subject: Subject) -> Evaluation:
        vid = verdict_id(subject.run_id, subject.subject_id, subject.stage, subject.attempt)
        stored = await self.deps.repo.get_verdict(ctx, vid)
        if stored is not None:
            verdict = GuardianVerdict.model_validate(stored["verdict"])
            return Evaluation(verdict, stored, str(stored.get("route") or ""), stored=True)
        started = time.monotonic()
        with guardian_span(
            "evaluate",
            ctx,
            run_id=subject.run_id,
            jagarupa__stage=subject.stage,
            jagarupa__loop=subject.loop,
            jagarupa__engine=subject.engine_id or None,
        ) as span:
            result = await self._evaluate(ctx, subject, vid, started)
            set_attrs(
                span,
                jagarupa__verdict=result.verdict.verdict,
                jagarupa__score=result.verdict.score,
                jagarupa__slop_score=result.verdict.slopScore,
                jagarupa__judge=result.verdict.judge,
                jagarupa__borderline=bool(result.verdict.borderline),
                jagarupa__escalated=result.escalated,
                jagarupa__hard_gates=[
                    g.gateId for g in result.verdict.hardGates or [] if g.result == "fail"
                ],
                jagarupa__calibration=self.deps.calibration.status,
                jagarupa__findings=len(result.verdict.findings),
                jagarupa__rule_ids=sorted({f.ruleId for f in result.verdict.findings if f.ruleId})[
                    :20
                ],
            )
            record_cost(
                span,
                sum(float(u.get("usd") or 0.0) for u in result.doc.get("usage") or []),
                "estimate",
                engine=subject.engine_id or None,
                tenant_id=ctx.tenant_id,
                metric=False,
            )
        return result

    async def _evaluate(
        self, ctx: TenantContext, subject: Subject, vid: str, started: float
    ) -> Evaluation:
        deps = self.deps
        defn = await deps.definitions.get(ctx)
        phases: list[PhaseInfo] = []
        usage: list[dict[str, Any]] = []
        findings: list[Finding] = []
        check_status: dict[str, str] = {}

        # Safety first: an unsafe image is never sent to more models.
        if subject.stage == "final":
            safety = await safety_mod.from_composed(
                deps.safety_screen,
                subject.composed.safety if subject.composed else None,
                subject.image,
            )
        else:
            safety = safety_mod.from_candidate(subject.candidate_safety)
        check_status["REG-SAFE-01"] = safety.status
        if safety.finding is not None:
            findings.append(safety.finding)

        # Code phase
        t0 = time.monotonic()
        image = await asyncio.to_thread(decode, subject.image)
        cutout = await asyncio.to_thread(decode_rgba, subject.cutout) if subject.cutout else None
        crop = product_crop(image, subject.product_box) if subject.product_box else None
        present: set[str] = set()
        if subject.product_box is not None:
            present.add("product_present")
        if subject.copy_texts:
            present.add("copy_present")
        if subject.composed is not None and subject.composed.layout:
            present.add("layout_present")
        if subject.generative:
            present.add("generative_channel")
        history = await self._history(ctx, subject)
        with guardian_span("ocr", ctx, run_id=subject.run_id, jagarupa__stage=subject.stage):
            words, vectors, ext_usage = await self._external(image, subject, crop, cutout)
        usage.extend(ext_usage)
        check_words = words
        if subject.stage == "final" and words is not None and subject.composed is not None:
            composed = subject.composed
            words = reconcile_disclaimers(words, [d.text for d in composed.requiredDisclaimers])
            marks = [tuple(i.box) for i in composed.layout if i.role in ("logo", "halal_mark")]
            if composed.logoBox:
                marks.append(tuple(composed.logoBox))
            check_words = outside_marks(words, marks)  # type: ignore[arg-type]
        cx = self._context(subject, image, cutout, check_words, vectors, history)
        # People presence first (conditions), then only the checks that apply.
        async with deps.code_slots:
            with guardian_span("code", ctx, run_id=subject.run_id, jagarupa__stage=subject.stage):
                faces, hands = await asyncio.to_thread(detect_people, cx)
                cx.faces, cx.hands = faces, hands
                if cx.people_present:
                    present.add("people_present")
                checks = [
                    c.id
                    for c in applicable_checks(defn, subject.stage, present)
                    if c.method in ("code", "text")
                ]
                outcomes, fp = await asyncio.to_thread(
                    self._run_code_prepared, cx, checks, subject.engine_id
                )
        if fp is not None:
            fp["embedding"] = vectors.get("image")
        for o in outcomes:
            check_status[o.check_id] = o.status
        findings.extend(self._outcome_findings(defn, outcomes))
        ocr_unavailable = words is None
        if ocr_unavailable:
            findings.append(self.internal("GRD-OCR-01"))
        if subject.product_box is not None and (
            vectors.get("product") is None or vectors.get("cutout") is None
        ):
            findings.append(self.internal("GRD-EMB-01"))
        phases.append(PhaseInfo(phase="code", status="done", durationMs=_ms(t0)))

        short_circuit = (
            any(
                f.fix == "regenerate" and (f.checkId or f.ruleId) in REGENERATE_GATE_CHECKS
                for f in findings
            )
            or safety.status == "fail"
        )

        # Text phase
        rules = RulesOutcome()
        t1 = time.monotonic()
        if short_circuit:
            phases.append(PhaseInfo(phase="text", status="short_circuit"))
        else:
            with guardian_span("text", ctx, run_id=subject.run_id, jagarupa__stage=subject.stage):
                rules = await run_rules(
                    ctx,
                    self._texts(subject, words),
                    subject.brand,
                    channel_asset=(
                        subject.composed.model_dump(mode="json") if subject.composed else None
                    ),
                    ocr=(
                        [{"text": w.text, "box": list(w.box)} for w in words]
                        if words is not None and subject.composed is not None
                        else None
                    ),
                )
            known = {(f.ruleId, f.checkId) for f in findings}
            findings.extend(f for f in rules.findings if (f.ruleId, f.checkId) not in known)
            phases.append(PhaseInfo(phase="text", status="done", durationMs=_ms(t1)))

        # Vision phases
        judges: list[JudgeInfo] = []
        first: JudgeCall | None = None
        final: JudgeCall | None = None
        vision: list[Finding] = []
        escalated = False
        evidence = Evidence(
            stage=subject.stage,
            present=present,
            check_status=check_status,
            rules_ran=rules.ran,
            channel_checks_ran=rules.channel_ran,
            rules_rule_ids={f.ruleId for f in rules.findings},
            loops_left=subject.loops_left,
            attempt=subject.attempt,
        )
        if short_circuit or deps.judges is None:
            status = "short_circuit" if short_circuit else "skipped"
            phases.append(PhaseInfo(phase="vision_first", status=status))
            phases.append(PhaseInfo(phase="vision_final", status=status))
            judge = "code_only"
            if not short_circuit:
                findings.append(self.internal("GRD-JUDGE-01", needs_review=True))
        else:
            pack = await pack_vision_rules(ctx, subject.brand, subject.brief, subject.stage)
            req = await asyncio.to_thread(
                self._judge_request,
                defn,
                subject,
                present,
                image,
                cx,
                outcomes,
                ocr_unavailable,
                pack,
            )
            t2 = time.monotonic()
            with guardian_span(
                "vision.first", ctx, run_id=subject.run_id, jagarupa__stage=subject.stage
            ) as judge_span:
                first = await deps.judges.judge(
                    req, final=False, run_id=subject.run_id, user=ctx.user_id
                )
                record_text_usage(judge_span, _last(first.usage), tenant_id=ctx.tenant_id)
            usage.extend(first.usage)
            judges.append(first.info)
            phases.append(
                PhaseInfo(
                    phase="vision_first",
                    status="done" if first.ok else "failed",
                    durationMs=_ms(t2),
                )
            )
            judge = "first_pass" if first.ok else "code_only"
            if first.ok:
                vision = self._vision_findings(defn, first, subject, req.pack_rules)
                evidence.vision_scores = dict(first.result.criteria)  # type: ignore[union-attr]
                evidence.vision_source = "first_pass"
            else:
                findings.append(self.internal("GRD-JUDGE-01", needs_review=True))
            if ocr_unavailable:
                extra, status = self._ocr_fallback(defn, first, subject)
                vision.extend(extra)
                if status:
                    check_status["SLP-C07"] = status
            evidence.findings = [*findings, *vision]
            prelim = aggregate(evidence, defn, subject.brand.rubric or {}, deps.gates)
            margin = deps.calibration.margin
            vision_gate_failed = any(
                g.result == "fail" and g.evaluator == "vision" for g in prelim.gates
            )
            brand_pass = int(
                ((subject.brand.rubric or {}).get("scoring") or {}).get("pass_threshold") or 75
            )
            inp = EscalationInput(
                brand_score=prelim.raw_score,
                brand_pass=brand_pass,
                slop_score=prelim.slop.score if prelim.slop else None,
                slop_pass=defn.scoring.pass_threshold,
                vision_gate_failed=vision_gate_failed,
                margin=margin,
                first_pass_ok=first.ok,
            )
            if should_escalate(inp):
                escalated = True
                t3 = time.monotonic()
                with guardian_span(
                    "vision.final", ctx, run_id=subject.run_id, jagarupa__stage=subject.stage
                ) as judge_span:
                    final = await deps.judges.judge(
                        req, final=True, run_id=subject.run_id, user=ctx.user_id
                    )
                    record_text_usage(judge_span, _last(final.usage), tenant_id=ctx.tenant_id)
                usage.extend(final.usage)
                judges.append(final.info)
                phases.append(
                    PhaseInfo(
                        phase="vision_final",
                        status="done" if final.ok else "failed",
                        durationMs=_ms(t3),
                    )
                )
                if final.ok:
                    vision = self._vision_findings(defn, final, subject, req.pack_rules)
                    if ocr_unavailable:
                        extra, status = self._ocr_fallback(defn, final, subject)
                        vision.extend(extra)
                        if status:
                            check_status["SLP-C07"] = status
                    evidence.vision_scores = dict(final.result.criteria)  # type: ignore[union-attr]
                    evidence.vision_source = "final"
                    judge = "final"
                else:
                    findings.append(self.internal("GRD-JUDGE-01", needs_review=True))
            else:
                phases.append(PhaseInfo(phase="vision_final", status="skipped"))
                judges.append(JudgeInfo(role="final", status="skipped"))

        evidence.findings = [*findings, *vision]
        agg = aggregate(evidence, defn, subject.brand.rubric or {}, deps.gates)
        borderline = escalated or (
            first is not None
            and first.ok
            and agg.slop is not None
            and abs(agg.slop.score - defn.scoring.pass_threshold) <= deps.calibration.margin
        )
        agg_findings = self._rank(agg.findings)
        fidelity = next((o for o in outcomes if o.check_id == "SLP-C09"), None)
        await self._write_evidence(ctx, subject, vid, image, agg_findings, fidelity)
        previous = subject.previous
        resolved = None
        if previous:
            before = {
                f.get("ruleId") for f in (previous.get("verdict") or {}).get("findings") or []
            }
            now = {f.ruleId for f in agg_findings}
            resolved = sorted(r for r in before - now if r)[:50] or None
        verdict = GuardianVerdict(
            schemaVersion=1,
            verdict=agg.verdict,
            score=agg.score,
            slopScore=agg.slop.score if agg.slop else None,
            judge=judge,  # type: ignore[arg-type]
            borderline=bool(borderline),
            rubricId=subject.brand.rubric_id,
            rubricVersion=subject.brand.rubric_version,
            packVersions=_packs(subject.brand) or None,
            findings=agg_findings,
            rawScore=agg.raw_score,
            stage=subject.stage,  # type: ignore[arg-type]
            loop=subject.loop,
            attempt=subject.attempt,
            channelId=subject.composed.channelId if subject.composed else None,
            criteria=agg.criteria[:24] or None,
            hardGates=agg.gates[:80] or None,
            slop=agg.slop,
            safety=safety.info,
            judges=judges or None,
            phases=phases,
            calibration={
                "version": deps.calibration.version,
                "status": deps.calibration.status,
                **({"engineId": subject.engine_id} if subject.engine_id else {}),
            },  # type: ignore[arg-type]
            previousVerdictId=(previous or {}).get("id"),
            verdictId=vid,
            resolvedRuleIds=resolved,
        )
        doc = self._doc(
            subject,
            vid,
            verdict,
            agg,
            first,
            final,
            outcomes,
            usage,
            fidelity,
            started,
            citations=rules.citations,
        )
        doc = await deps.repo.create_verdict(ctx, doc)
        await self._side_effects(ctx, subject, verdict, agg, first, final, usage, fidelity)
        return Evaluation(verdict, doc, agg.route, fp, escalated)

    def _run_code_prepared(
        self, cx: CheckContext, check_ids: list[str], engine_id: str
    ) -> tuple[list[CheckOutcome], dict[str, Any] | None]:
        outcomes: list[CheckOutcome] = []
        for check_id in check_ids:
            fn = CODE_CHECKS.get(check_id) or TEXT_CHECKS.get(check_id)
            if fn is None:
                continue
            try:
                outcomes.append(fn(cx, self.deps.calibration.params(check_id, engine_id)))
            except Exception:  # noqa: BLE001 - one broken check never breaks the verdict
                logger.exception("guardian check %s failed", check_id)
                outcomes.append(CheckOutcome(check_id=check_id, status="unavailable"))
        fp = fingerprint(cx) if cx.stage == "in_loop" else None
        return outcomes, fp

    @staticmethod
    def _texts(subject: Subject, words: list[OcrWord] | None) -> dict[str, str]:
        if subject.composed is not None:
            by_role: dict[str, list[str]] = {}
            for item in subject.composed.approvedCopy:
                by_role.setdefault(item.role, []).append(item.text)
            return {
                "headline": " ".join(by_role.get("headline", []) + by_role.get("subhead", [])),
                "caption": " ".join(
                    t
                    for role, texts in by_role.items()
                    if role not in ("headline", "subhead", "cta")
                    for t in texts
                ),
                "cta": " ".join(by_role.get("cta", [])),
            }
        visible = []
        for word in words or []:
            box = subject.product_box
            cxp = (word.box[0] + word.box[2] / 2, word.box[1] + word.box[3] / 2)
            if box is not None and (
                box[0] <= cxp[0] <= box[0] + box[2] and box[1] <= cxp[1] <= box[1] + box[3]
            ):
                continue
            visible.append(word.text)
        return {"caption": " ".join(visible)}

    @staticmethod
    def _rank(findings: list[Finding]) -> list[Finding]:
        ordered = sorted(
            enumerate(findings), key=lambda p: (-SEVERITY_RANK.get(p[1].severity, 0), p[0])
        )
        return [f for _, f in ordered][:MAX_FINDINGS]

    async def _history(self, ctx: TenantContext, subject: Subject) -> list[Any]:
        if subject.stage != "in_loop":
            return []
        from app.guardian.checks.base import Fingerprint
        from app.guardian.repository import decode_embedding

        try:
            doc, _ = await self.deps.repo.get_fingerprints(ctx, subject.brand.brand_id)
        except Exception:  # noqa: BLE001 - sameness is skipped without history
            logger.warning("guardian fingerprint history unavailable")
            return []
        out = []
        for entry in (doc or {}).get("entries") or []:
            if entry.get("runId") == subject.run_id:
                continue
            out.append(
                Fingerprint(
                    phash=str(entry.get("phash") or ""),
                    embedding=decode_embedding(entry.get("embedding")),
                    centroid=tuple(entry.get("centroid") or (0.5, 0.5)),  # type: ignore[arg-type]
                    centered=bool(entry.get("centered")),
                )
            )
        return out

    async def _write_evidence(
        self,
        ctx: TenantContext,
        subject: Subject,
        vid: str,
        image: np.ndarray,
        findings: list[Finding],
        fidelity: CheckOutcome | None,
    ) -> None:
        store = self.deps.evidence
        if store is None:
            return
        try:
            if fidelity is not None and fidelity.crops.get("orig") is not None:
                orig_ref = ev_files.evidence_ref(subject.run_id, vid, "fidelity-orig.png")
                cand_ref = ev_files.evidence_ref(subject.run_id, vid, "fidelity-cand.png")
                for ref, key in ((orig_ref, "orig"), (cand_ref, "cand")):
                    data = await asyncio.to_thread(ev_files.encode_png, fidelity.crops[key])
                    await store.put(ctx, ref, data, "image/png")
                for f in findings:
                    if f.checkId == "SLP-C09":
                        f.evidenceRef = cand_ref
            n = 0
            for f in findings:
                if f.checkId == "SLP-C07" and f.region and n < 5:
                    n += 1
                    ref = ev_files.evidence_ref(subject.run_id, vid, f"ocr-{n}.jpg")
                    data = await asyncio.to_thread(
                        ev_files.encode_jpeg,
                        ev_files.crop(image, tuple(f.region)),  # type: ignore[arg-type]
                        ev_files.CROP_MAX_BYTES,
                    )
                    await store.put(ctx, ref, data, "image/jpeg")
                    f.evidenceRef = ref
            regions = [tuple(f.region) for f in findings if f.region]
            if regions:
                ref = ev_files.evidence_ref(subject.run_id, vid, "overview.jpg")
                data = await asyncio.to_thread(ev_files.overview, image, regions)  # type: ignore[arg-type]
                await store.put(ctx, ref, data, "image/jpeg")
        except Exception:  # noqa: BLE001 - evidence is best effort; the verdict stands
            logger.warning("guardian evidence write failed for %s", vid)

    def _doc(
        self,
        subject: Subject,
        vid: str,
        verdict: GuardianVerdict,
        agg: Aggregate,
        first: JudgeCall | None,
        final: JudgeCall | None,
        outcomes: list[CheckOutcome],
        usage: list[dict[str, Any]],
        fidelity: CheckOutcome | None,
        started: float,
        citations: dict[str, list[dict[str, Any]]] | None = None,
    ) -> dict[str, Any]:
        warnings: list[dict[str, str]] = []
        for call in (first, final):
            if call is not None and call.result is not None:
                warnings.extend({**w, "role": call.role} for w in call.result.warnings)
        has_overview = any(f.region for f in verdict.findings) and self.deps.evidence is not None
        return {
            "id": vid,
            "type": "guardian_verdict",
            "runId": subject.run_id,
            "subjectId": subject.subject_id,
            "candidateId": subject.candidate_id,
            "stage": subject.stage,
            "loop": subject.loop,
            "attempt": subject.attempt,
            "channelId": subject.composed.channelId if subject.composed else None,
            "engineId": subject.engine_id or None,
            "skuClusterId": subject.sku_cluster_id,
            "route": agg.route,
            "verdict": verdict.model_dump(mode="json", exclude_none=True),
            "firstPass": first.raw if first else None,
            "finalJudge": final.raw if final else None,
            "metrics": _metrics(outcomes),
            "fidelity": (
                {
                    "status": fidelity.status,
                    "metrics": dict(fidelity.metrics),
                    "origRef": ev_files.evidence_ref(subject.run_id, vid, "fidelity-orig.png")
                    if fidelity.crops.get("orig") is not None and self.deps.evidence
                    else None,
                    "candRef": ev_files.evidence_ref(subject.run_id, vid, "fidelity-cand.png")
                    if fidelity.crops.get("cand") is not None and self.deps.evidence
                    else None,
                }
                if fidelity is not None
                else None
            ),
            "overviewRef": ev_files.evidence_ref(subject.run_id, vid, "overview.jpg")
            if has_overview
            else None,
            "judgeWarnings": warnings[:30],
            "playbookCitations": {
                rule: cites
                for rule, cites in (citations or {}).items()
                if any(f.ruleId == rule and f.method == "text" for f in verdict.findings)
            }
            or None,
            "usage": usage,
            "versions": {
                "rubricId": subject.brand.rubric_id,
                "rubricVersion": subject.brand.rubric_version,
                "slopVersion": verdict.slop.definitionVersion if verdict.slop else None,
                "calibrationVersion": self.deps.calibration.version,
                "calibrationStatus": self.deps.calibration.status,
                "gatesVersion": self.deps.gates.version,
                "packs": _packs(subject.brand),
            },
            "createdAt": iso(),
            "durationMs": _ms(started),
        }

    async def _side_effects(
        self,
        ctx: TenantContext,
        subject: Subject,
        verdict: GuardianVerdict,
        agg: Aggregate,
        first: JudgeCall | None,
        final: JudgeCall | None,
        usage: list[dict[str, Any]],
        fidelity: CheckOutcome | None,
    ) -> None:
        deps = self.deps
        if deps.usage is not None:
            for entry in usage:
                if entry.get("type") != "text_usage":
                    continue
                try:
                    await deps.usage.add(ctx, entry)
                except Exception:  # noqa: BLE001 - usage write must not change the verdict
                    logger.warning("guardian usage write failed")
        if deps.audit is not None:
            try:
                await deps.audit.record(
                    ctx,
                    "guardian.evaluated",
                    target=f"run:{subject.run_id}",
                    after={
                        "verdictId": verdict.verdictId,
                        "stage": subject.stage,
                        "verdict": verdict.verdict,
                        "score": verdict.score,
                        "slopScore": verdict.slopScore,
                        "judge": verdict.judge,
                        "ruleIds": [f.ruleId for f in verdict.findings],
                        "hardGateFailures": agg.hard_gate_failures,
                        "rubricVersion": verdict.rubricVersion,
                        "calibrationVersion": deps.calibration.version,
                        "gatesVersion": deps.gates.version,
                    },
                )
            except Exception:  # noqa: BLE001 - audit must not change the verdict
                logger.warning("guardian audit write failed")
        agreement = None
        if first is not None and final is not None and first.ok and final.ok:
            agreement = _passes(first) == _passes(final)
        try:
            record_verdict(
                stage=subject.stage,
                engine=subject.engine_id or None,
                slop_score=verdict.slopScore,
                first_pass_pass=None if first is None or not first.ok else _passes(first),
                escalated=final is not None,
                agreement=agreement,
                rule_routes=[(f.ruleId, f.fix) for f in verdict.findings],
                fidelity_pass=None
                if fidelity is None or fidelity.status not in ("pass", "fail")
                else fidelity.status == "pass",
            )
        except Exception:  # noqa: BLE001 - metrics are best effort
            logger.debug("guardian metrics failed", exc_info=True)


def _passes(call: JudgeCall) -> bool:
    """A judgment 'passes' when it reports no BLOCKER or MAJOR finding."""
    if call.result is None:
        return False
    return not any(f.severity in ("BLOCKER", "MAJOR") for f in call.result.findings)


def _packs(brand: BrandContext) -> list[dict[str, Any]]:
    return [
        {"packId": str(p.get("packId")), "version": int(p.get("version") or 1)}
        for p in brand.rules_packs or []
        if p.get("packId")
    ][:30]


def _ms(since: float) -> int:
    return int((time.monotonic() - since) * 1000)
