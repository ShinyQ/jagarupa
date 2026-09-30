"""Read views of the rules (T047, T053; FR-048, FR-063, FR-064, openapi.rules.yaml).

- `active`: the resolved-rules.v1 summary a pre-check would use today for the caller's tenant and
  its active brand (the seller "Aturan yang dicek" list).
- `pack_versions` and `pack_view`: platform packs and the caller tenant's own tenant and brand
  packs only; any other pack is `PACK_NOT_FOUND` (indistinguishable from nonexistent). The pack
  binding is never returned.
- `run_rules` and `confirm`: the rules snapshot of a run, its findings by stage, open MAJOR findings
  and the owner's confirmations. Runs of another tenant are `NOT_FOUND` through the 001 run
  repository (tenant-keyed reads).

Tenant identity only comes from the `TenantContext`.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import date, timedelta
from typing import TYPE_CHECKING, Any

from pydantic import ValidationError

from app.core.errors import JrError
from app.rules.confirmations import ConfirmationService, public, require_owner
from app.rules.models import Finding
from app.rules.resolve import pick_version, today_jakarta
from app.rules.store import PLATFORM

if TYPE_CHECKING:
    from app.campaign.repository import CampaignRepository
    from app.rules.store import PackStore, PackVersion
    from app.runs.models import Run
    from app.runs.service import RunService
    from app.tenancy.audit import AuditWriter
    from app.tenancy.context import TenantContext

CAMPAIGN_KINDS = frozenset({"campaign", "campaign_replay"})
TENANT_NAMESPACES = frozenset({"tenant", "brand"})
NAMESPACE_LAYER = {"global": "global", "tenant": "tenant", "brand": "brand"}
EVALUATOR_KIND = {"llm_text": "llm_assisted", "vision": "vision", "delegated": "delegated"}
DELEGATED_OWNERS = frozenset({"003", "007", "009"})
VERDICT_STAGES = frozenset({"in_loop", "final"})
MAX_FINDINGS, MAX_OPEN, MAX_CONFIRMATIONS, MAX_RULES = 300, 50, 50, 60


def _d(value: Any) -> date | None:
    if value in (None, ""):
        return None
    return value if isinstance(value, date) else date.fromisoformat(str(value)[:10])


def _iso(value: Any) -> str | None:
    found = _d(value)
    return found.isoformat() if found else None


def rule_status(rule: Mapping[str, Any], at: date) -> str:
    """`active`, `notice` (inside the notice window before `effectiveFrom`) or `inactive`."""
    start, end = _d(rule.get("effectiveFrom")), _d(rule.get("effectiveTo"))
    if end is not None and at > end:
        return "inactive"
    if start is None or at >= start:
        return "active"
    notice = int(rule.get("noticeDays") or 0)
    if notice and at >= start - timedelta(days=notice):
        return "notice"
    return "inactive"


def _clean(value: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in value.items() if v is not None}


def rule_view(body: Mapping[str, Any], rule: Mapping[str, Any], at: date) -> dict[str, Any]:
    sources = {s["id"]: s for s in body.get("sources") or []}
    params = rule.get("params") or {}
    evaluator = rule.get("evaluator") or ""
    view: dict[str, Any] = {
        "ruleId": rule["id"],
        "title": dict(rule["title"]),
        "topic": rule.get("topic"),
        "severity": rule["severity"],
        "checkType": rule["checkType"],
        "evaluatorKind": EVALUATOR_KIND.get(evaluator, "deterministic"),
        "verified": bool(rule.get("verified")),
        "packId": body["packId"],
        "packVersion": int(body["version"]),
        "sources": [
            _clean({"citation": s["citation"], "url": s.get("url"), "status": s["status"]})
            for s in (sources.get(sid) for sid in rule.get("sourceIds") or [])
            if s is not None
        ][:5],
        "fixHint": dict(rule["fixHint"]),
        "effectiveFrom": _iso(rule.get("effectiveFrom")),
        "effectiveTo": _iso(rule.get("effectiveTo")),
        "status": rule_status(rule, at),
    }
    if evaluator == "delegated" and str(params.get("owner")) in DELEGATED_OWNERS:
        view["delegatedTo"] = str(params["owner"])
    if evaluator == "lexicon":
        lexicons = {lx["id"]: lx for lx in body.get("lexicons") or []}
        view["lexiconTermCount"] = sum(
            len(lexicons[lid].get("terms") or [])
            for lid in params.get("lexiconIds") or []
            if lid in lexicons
        )
    return _clean(view)


def pack_view(pv: PackVersion, at: date) -> dict[str, Any]:
    """PackView of one version (binding, lexicon terms, parameters and reasons omitted)."""
    body = pv.body
    return _clean(
        {
            "packId": pv.pack_id,
            "version": pv.version,
            "layer": body.get("layer") or pv.layer,
            "title": dict(body["title"]),
            "description": dict(body["description"]) if body.get("description") else None,
            "verified": bool(body.get("verified")),
            "checked": _iso(body.get("checked")),
            "effectiveFrom": _iso(body.get("effectiveFrom")),
            "effectiveTo": _iso(body.get("effectiveTo")),
            "rules": [rule_view(body, r, at) for r in body.get("rules") or []][:MAX_RULES],
            "disclaimers": [
                {"id": d["id"], "text": dict(d.get("text") or {}), "placement": d["placement"]}
                for d in body.get("disclaimers") or []
            ][:20],
        }
    )


def version_entry(pv: PackVersion) -> dict[str, Any]:
    body = pv.body
    effective_from = _iso(body.get("effectiveFrom")) or "1970-01-01"
    return _clean(
        {
            "version": pv.version,
            "publishedAt": pv.published_at or f"{effective_from}T00:00:00Z",
            "changeNote": (pv.change_note or body.get("changeNote") or None),
            "effectiveFrom": effective_from,
            "effectiveTo": _iso(body.get("effectiveTo")),
            "verified": bool(body.get("verified")),
            "ruleCount": len(body.get("rules") or []),
            "fingerprint": pv.fingerprint,
        }
    )


def valid_finding(raw: Any) -> dict[str, Any] | None:
    """A stored finding as rule-finding.v1, or None for 006 compact or malformed items."""
    if not isinstance(raw, Mapping):
        dump = getattr(raw, "model_dump", None)
        if dump is None:
            return None
        raw = dump(exclude_none=True)
    try:
        return Finding.model_validate(raw).model_dump(exclude_none=True, by_alias=True)
    except ValidationError:
        return None


class RulesViews:
    def __init__(
        self,
        *,
        store: PackStore | None,
        hook: Any,
        repo: CampaignRepository | None,
        runs: RunService,
        audit: AuditWriter | None = None,
        brand_resolver: Callable[..., Any] | None = None,
        today: Callable[[], date] | None = None,
    ) -> None:
        self.store = store
        self.hook = hook
        self.repo = repo
        self.runs = runs
        self.brand_resolver = brand_resolver
        self.today = today or getattr(hook, "today", None) or today_jakarta
        self.confirmations = ConfirmationService(repo, audit) if repo is not None else None

    @classmethod
    def from_services(cls, services: Any) -> RulesViews:
        return cls(
            store=getattr(services, "rules_store", None),
            hook=getattr(services, "rules", None),
            repo=getattr(services, "campaign_repo", None),
            runs=services.runs,
            audit=services.audit,
        )

    # Active rules and packs -----------------------------------------------------------------

    async def _brand(self, ctx: TenantContext) -> Any:
        resolver = self.brand_resolver
        if resolver is None:
            from app.campaign import hooks

            try:
                resolver = hooks.get("brand_knowledge").resolve
            except KeyError:
                return None
        try:
            return await resolver(ctx, None)
        except JrError as exc:
            if exc.code != "BRAND_KIT_NONE":
                raise
            return None

    async def active(self, ctx: TenantContext, brand_id: str | None = None) -> dict[str, Any]:
        if self.hook is None or not hasattr(self.hook, "resolve"):
            raise JrError("RULES_UNAVAILABLE")
        brand = await self._brand(ctx)
        if brand_id is not None and getattr(brand, "brand_id", None) != brand_id:
            raise JrError("NOT_FOUND")
        rules = await self.hook.resolve(ctx, brand, None)
        return rules.summary

    async def _versions(self, ctx: TenantContext, namespace: str, name: str) -> list[PackVersion]:
        if self.store is None:
            raise JrError("PACK_NOT_FOUND")
        await self.store.ensure_loaded()
        pack_id = f"{namespace}/{name}"
        if namespace in TENANT_NAMESPACES:
            found = [
                v
                for v in self.store.versions(pack_id, ctx.tenant_id)
                if v.tenant_id == ctx.tenant_id
                and ((v.body.get("binding") or {}).get("tenantId") in (None, ctx.tenant_id))
            ]
        else:
            found = [v for v in self.store.versions(pack_id) if v.tenant_id == PLATFORM]
        if not found:
            raise JrError("PACK_NOT_FOUND")
        return sorted(found, key=lambda v: v.version)

    async def pack_versions(self, ctx: TenantContext, namespace: str, name: str) -> dict[str, Any]:
        versions = await self._versions(ctx, namespace, name)
        latest = versions[-1]
        active = pick_version(versions, self.today())
        return _clean(
            {
                "packId": latest.pack_id,
                "layer": latest.body.get("layer") or latest.layer,
                "activeVersion": active.version if active else None,
                "versions": [version_entry(v) for v in reversed(versions)][:100],
            }
        )

    async def pack_view(
        self, ctx: TenantContext, namespace: str, name: str, version: int
    ) -> dict[str, Any]:
        found = next(
            (v for v in await self._versions(ctx, namespace, name) if v.version == version), None
        )
        if found is None:
            raise JrError("PACK_NOT_FOUND")
        return pack_view(found, self.today())

    # Run rules --------------------------------------------------------------------------------

    async def _run(self, ctx: TenantContext, run_id: str) -> Run:
        run = await self.runs.get(ctx, run_id)
        if run.kind not in CAMPAIGN_KINDS or self.repo is None:
            raise JrError("NOT_FOUND")
        if run.kind == "campaign_replay":
            source = ((run.campaign or {}).get("replay") or {}).get("sourceRunId")
            if source and source != run.id:
                run = await self.runs.get(ctx, source)
        return run

    async def _collect(
        self, ctx: TenantContext, run: Run
    ) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
        assert self.repo is not None
        snapshot = await self.repo.get_doc(ctx, f"rrs-{run.id}", "run_rules_snapshot")
        if snapshot is not None and snapshot.get("runId") != run.id:
            snapshot = None
        items: list[dict[str, Any]] = []
        seen: set[tuple[str, str, str]] = set()

        def add(stage: str, subject: str | None, raw: Any) -> None:
            finding = valid_finding(raw)
            if finding is None:
                return
            key = (stage, subject or "", finding["fingerprint"])
            if key in seen:
                return
            seen.add(key)
            finding.pop("confirmation", None)
            item: dict[str, Any] = {"stage": stage, "finding": finding}
            if subject:
                item["subjectId"] = subject[:60]
            items.append(item)

        admission = (run.campaign or {}).get("rules") or {}
        for raw in admission.get("precheck") or []:
            add("precheck", None, raw)
        for doc in await self.repo.list_run_docs(ctx, run.id, "campaign_copy"):
            for raw in doc.get("ruleFindings") or doc.get("findings") or []:
                add("copy", doc.get("id"), raw)
        candidates = await self.repo.list_run_docs(ctx, run.id, "campaign_candidate")
        for doc in candidates:
            for verdict in doc.get("verdicts") or []:
                if not isinstance(verdict, Mapping):
                    continue
                stage = verdict.get("stage")
                stage = stage if stage in VERDICT_STAGES else "in_loop"
                for raw in verdict.get("rulesFindings") or []:
                    add(stage, doc.get("id"), raw)
        return snapshot, items[:MAX_FINDINGS]

    def _layer(self, ctx: TenantContext, pack_id: str) -> str:
        if self.store is not None:
            latest = self.store.latest(pack_id, ctx.tenant_id)
            if latest is not None:
                return latest.body.get("layer") or latest.layer
        return NAMESPACE_LAYER.get(pack_id.split("/", 1)[0], "category")

    def _resolved(
        self, ctx: TenantContext, run: Run, snapshot: dict[str, Any] | None
    ) -> dict[str, Any]:
        if snapshot is not None and isinstance(snapshot.get("summary"), Mapping):
            return dict(snapshot["summary"])
        admission = (run.campaign or {}).get("rules") or {}
        versions = [p for p in admission.get("packVersions") or [] if p.get("packId")]
        fingerprint = admission.get("rulesFingerprint")
        if not versions or not fingerprint:
            raise JrError("NOT_FOUND")
        return {
            "schemaVersion": 1,
            "fingerprint": fingerprint,
            "evaluationDate": str(run.createdAt)[:10],
            "packs": [
                {
                    "packId": p["packId"],
                    "version": int(p["version"]),
                    "layer": self._layer(ctx, p["packId"]),
                    "resolved": True,
                }
                for p in versions
            ][:40],
            "ruleCount": {"total": 0, "unverified": 0},
            "warnings": [],
        }

    async def run_rules(self, ctx: TenantContext, run_id: str) -> dict[str, Any]:
        run = await self._run(ctx, run_id)
        snapshot, items = await self._collect(ctx, run)
        resolved = self._resolved(ctx, run, snapshot)
        assert self.confirmations is not None
        current = {i["finding"]["fingerprint"] for i in items}
        confirmations = [
            c
            for c in await self.confirmations.list(ctx, run.id)
            if not items or c["findingFingerprint"] in current
        ]
        confirmed = {c["findingFingerprint"]: c for c in confirmations}
        open_major: dict[str, dict[str, Any]] = {}
        for item in items:
            finding = item["finding"]
            found = confirmed.get(finding["fingerprint"])
            if found is not None and finding["severity"] == "MAJOR":
                finding["confirmation"] = {
                    "confirmationId": found["confirmationId"],
                    "status": "final",
                }
            elif finding["severity"] == "MAJOR":
                open_major.setdefault(finding["fingerprint"], finding)
        advice = (
            int((resolved.get("ruleCount") or {}).get("unverified") or 0) > 0
            or any(p.get("verified") is False for p in resolved.get("packs") or [])
            or any(i["finding"].get("verified") is False for i in items)
        )
        return {
            "resolved": resolved,
            "findings": items,
            "openMajor": list(open_major.values())[:MAX_OPEN],
            "confirmations": [public(c) for c in confirmations][:MAX_CONFIRMATIONS],
            "adviceLabel": advice,
        }

    def _text_reason_ids(self, ctx: TenantContext, run: Run) -> frozenset[str]:
        """Pack reasons flagged `requiresText` across the run's pinned pack versions."""
        if self.store is None:
            return frozenset()
        pinned = ((run.campaign or {}).get("rules") or {}).get("packVersions") or []
        out: set[str] = set()
        for ref in pinned:
            for pv in self.store.versions(ref.get("packId", ""), ctx.tenant_id):
                if pv.version != ref.get("version"):
                    continue
                out.update(
                    r["id"] for r in pv.body.get("confirmReasons") or [] if r.get("requiresText")
                )
        return frozenset(out)

    async def confirm(
        self,
        ctx: TenantContext,
        run_id: str,
        rule_id: str,
        fingerprint: str,
        reason_id: str,
        reason_text: str | None,
    ) -> dict[str, Any]:
        if ctx.demo:
            raise JrError("DEMO_READ_ONLY")
        require_owner(ctx)
        run = await self._run(ctx, run_id)
        snapshot, items = await self._collect(ctx, run)
        by_fp: dict[str, dict[str, Any]] = {}
        for item in items:
            fp = item["finding"]["fingerprint"]
            if fp not in by_fp or item["finding"]["severity"] == "MAJOR":
                by_fp[fp] = item
        target = by_fp.get(fingerprint)
        if target is None:
            severity = self._rule_severity(snapshot, items, rule_id)
            if severity in ("BLOCKER", "MINOR", "INFO"):
                raise JrError(
                    "RULE_NOT_OVERRIDABLE", details={"ruleId": rule_id, "severity": severity}
                )
            raise JrError("FINDING_NOT_OPEN", details={"ruleId": rule_id})
        finding = target["finding"]
        if finding["ruleId"] != rule_id:
            raise JrError("FINDING_NOT_OPEN", details={"ruleId": rule_id})
        assert self.confirmations is not None
        doc, _ = await self.confirmations.create(
            ctx,
            run.id,
            target["stage"],
            finding,
            reason_id,
            reason_text,
            self._text_reason_ids(ctx, run),
        )
        await self.confirmations.supersede_stale(ctx, run.id, by_fp)
        return public(doc)

    @staticmethod
    def _rule_severity(
        snapshot: dict[str, Any] | None, items: list[dict[str, Any]], rule_id: str
    ) -> str | None:
        for item in items:
            if item["finding"]["ruleId"] == rule_id:
                return item["finding"]["severity"]
        for rule in (snapshot or {}).get("effectiveRules") or []:
            if rule.get("ruleId") == rule_id:
                return rule.get("severity")
        return None
