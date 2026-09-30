"""Campaign surface facade (T022): options, estimate, pre-check, run detail, pick, reason chips,
candidate links and replays. Routes stay thin and call only this service.

Tenancy: every operation reads through the context tenant; runs, candidates and replays of another
tenant are not found (404). Demo sessions may read, estimate, pre-check and pick (chips sent with a
pick are dropped); chips, pins and unpins are refused (`DEMO_READ_ONLY`).
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from app.campaign import admission, options, preferences, replay
from app.campaign.profile import resolve_profile
from app.core.errors import JrError

if TYPE_CHECKING:
    from app.campaign.deps import CampaignDeps
    from app.runs.models import Run
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

CAMPAIGN_KINDS = frozenset({"campaign", "campaign_replay"})
PROFILE_KEYS = ("loopCap", "n", "draftQuality", "finalQuality", "pickTimeoutS")
COPY_KEYS = ("languages", "register", "disclaimers", "flags", "rewrites")
RESULT_KEYS = (
    "resultId",
    "outcome",
    "candidateId",
    "pickedCandidateId",
    "autoPick",
    "loopsUsed",
    "loopCap",
    "copyId",
    "composition",
    "composedAssetIds",
    "approval",
    "missing",
    "findings",
    "cost",
    "engineServed",
    "degraded",
    "replay",
)


class CampaignService:
    def __init__(self, deps: CampaignDeps) -> None:
        self.deps = deps

    # Brief form ---------------------------------------------------------------------------------

    async def options(self, ctx: TenantContext) -> dict[str, Any]:
        return await options.build_options(self.deps, ctx)

    async def _check_product_refs(self, ctx: TenantContext, brief: Any) -> None:
        """Product references of a draft brief must be the tenant's (404 otherwise)."""
        sku = getattr(brief, "productSkuClusterId", None)
        if sku and await admission.cluster_members(self.deps, ctx, sku) is None:
            raise JrError("NOT_FOUND")
        asset_id = getattr(brief, "productAssetId", None)
        if asset_id and await admission.owned_asset(self.deps, ctx, asset_id) is None:
            raise JrError("NOT_FOUND")

    async def estimate(self, ctx: TenantContext, brief: Any) -> dict[str, Any]:
        ctx.require("runs.start")
        await self._check_product_refs(ctx, brief)
        brand = await options.brand_or_none(ctx)
        profile = admission.profile_for(resolve_profile(None), brand)
        quote = await admission.quote(self.deps, ctx, brief, profile, all_engines=True)
        return {
            "n": max(1, quote.n),
            "nReason": quote.n_reason,
            "loopCap": profile.loop_cap,
            "skipsGeneration": quote.skips_generation,
            "estimates": quote.estimates,
        }

    async def precheck(self, ctx: TenantContext, brief: Any) -> dict[str, Any]:
        ctx.require("runs.start")
        await self._check_product_refs(ctx, brief)
        brand = None
        try:
            from app.campaign import hooks

            brand = await hooks.get("brand_knowledge").resolve(
                ctx, getattr(brief, "productSkuClusterId", None)
            )
        except JrError as exc:
            if exc.code != "BRAND_KIT_NONE":
                raise
        findings = await admission.run_precheck(ctx, brief, brand)
        resolution = await admission.resolve_rules(ctx, brief, brand)
        can_start, majors = admission.precheck_summary(findings)
        if resolution is None:
            from app.campaign.hooks.rules import seed_fingerprint

            fingerprint, pack_versions, advice = seed_fingerprint(), [], True
        else:
            fingerprint = resolution.fingerprint
            pack_versions = list(resolution.pack_versions)
            advice = bool(resolution.advice_label)
        return {
            "findings": [f.model_dump(exclude_none=True) for f in findings],
            "canStart": can_start,
            "confirmRequired": majors,
            "confirmRequiredFingerprints": [
                f.fingerprint for f in findings if f.severity == "MAJOR" and f.fingerprint
            ],
            "packVersions": pack_versions,
            "rulesFingerprint": fingerprint,
            "adviceLabel": advice or any(f.verified is False for f in findings),
        }

    # Runs ---------------------------------------------------------------------------------------

    async def _run(self, ctx: TenantContext, run_id: str) -> Run:
        run = await self.deps.runs.get(ctx, run_id)
        if run.kind not in CAMPAIGN_KINDS:
            raise JrError("NOT_FOUND")
        return run

    @staticmethod
    def _source_run_id(run: Run) -> str:
        """Run whose candidates and copy the detail shows (the source run for replays)."""
        if run.kind == "campaign_replay":
            block = (getattr(run, "campaign", None) or {}).get("replay") or {}
            return block.get("sourceRunId") or run.id
        return run.id

    async def _candidates(self, ctx: TenantContext, run_id: str) -> list[dict[str, Any]]:
        docs = await self.deps.repo.list_run_docs(ctx, run_id, "campaign_candidate")
        return sorted(
            docs, key=lambda d: (int(d.get("loop", 0)), d.get("stage", ""), int(d.get("index", 0)))
        )

    @staticmethod
    def _candidate_summary(doc: dict[str, Any]) -> dict[str, Any]:
        out: dict[str, Any] = {
            "candidateId": doc["id"],
            "index": int(doc.get("index", 0)),
            "loop": int(doc.get("loop", 0)),
            "stage": doc.get("stage", "draft"),
            "status": doc.get("status", "ready"),
            "presetId": preferences.preset_of(doc) or "",
            "composited": doc.get("composite") is not None,
        }
        if doc.get("verdicts"):
            out["verdicts"] = list(doc["verdicts"])
        if doc.get("chips"):
            out["chips"] = list(doc["chips"])
        return out

    def _pick_state(
        self, ctx: TenantContext, run: Run, candidates: list[dict[str, Any]]
    ) -> dict[str, Any]:
        if run.kind == "campaign_replay":
            return {"state": "none", "candidateId": None, "expiresAt": None}
        gate = self.deps.pick_gates.get(ctx.tenant_id, run.id)
        if gate is not None and gate.awaiting:
            return {"state": "awaiting", "candidateId": None, "expiresAt": gate.expires_at}
        stored = (getattr(run, "campaign", None) or {}).get("pick") or {}
        state = stored.get("state")
        if state not in ("none", "awaiting", "received", "auto", "skipped"):
            picked = next((c for c in candidates if c.get("status") == "picked"), None)
            state = "received" if picked else "none"
            stored = {"candidateId": picked["id"] if picked else None}
        if state == "awaiting":
            # The gate is gone (run ended or api restarted): the pick is no longer awaited.
            state = "none"
        return {
            "state": state,
            "candidateId": stored.get("candidateId"),
            "expiresAt": stored.get("expiresAt"),
        }

    async def _copy(self, ctx: TenantContext, run_id: str) -> dict[str, Any] | None:
        docs = await self.deps.repo.list_run_docs(ctx, run_id, "campaign_copy")
        if not docs:
            return None
        doc = docs[-1]
        out = {"copyId": doc["id"]}
        out.update({k: doc[k] for k in COPY_KEYS if doc.get(k) is not None})
        return out

    async def _result(
        self, ctx: TenantContext, run: Run, events: list[dict[str, Any]]
    ) -> dict[str, Any] | None:
        terminal = self.deps.events.terminal(run.id) or next(
            (e for e in reversed(events) if e["type"] == "run.succeeded"), None
        )
        if terminal and isinstance(terminal["data"].get("result"), dict):
            return dict(terminal["data"]["result"])
        if run.kind == "campaign_replay":
            head = await self._replay_head(ctx, run)
            if head is None:
                return None
            from app.runs.kinds.campaign_replay import replay_result

            return replay_result(head.get("result")) if run.terminal else None
        docs = await self.deps.repo.list_run_docs(ctx, run.id, "campaign_result")
        if not docs:
            return None
        doc = docs[0]
        out = {k: doc[k] for k in RESULT_KEYS if doc.get(k) is not None}
        out.setdefault("resultId", doc["id"])
        out.setdefault("replay", False)
        return out

    async def _replay_head(self, ctx: TenantContext, run: Run) -> dict[str, Any] | None:
        replay_id = (run.input or {}).get("replayId")
        if not replay_id:
            return None
        try:
            return await replay.get_head(self.deps, ctx, replay_id)
        except JrError:
            return None

    async def detail(self, ctx: TenantContext, run_id: str) -> dict[str, Any]:
        run = await self._run(ctx, run_id)
        source = self._source_run_id(run)
        campaign = getattr(run, "campaign", None) or {}
        brief = dict(run.input or {})
        profile_doc = campaign.get("profile") or {}
        replay_of: str | None = None
        if run.kind == "campaign_replay":
            head = await self._replay_head(ctx, run)
            replay_of = source if source != run.id else (head or {}).get("sourceRunId")
            if head is not None:
                brief = dict(head.get("brief") or {})
                profile_doc = head.get("profile") or {}
                source = head["sourceRunId"]
        if not profile_doc:
            profile_doc = resolve_profile(None).snapshot()
        profile = {
            "loopCap": profile_doc.get("loopCap"),
            "n": profile_doc.get("nChosen", profile_doc.get("nDefault")),
            "draftQuality": profile_doc.get("draftQuality"),
            "finalQuality": profile_doc.get("finalQuality"),
            "pickTimeoutS": profile_doc.get("pickTimeoutS"),
        }
        candidates = await self._candidates(ctx, source)
        events = await self.deps.events.replay(run.id, 0)
        return {
            "runId": run.id,
            "kind": run.kind,
            "brief": brief,
            "profile": {k: v for k, v in profile.items() if v is not None},
            "candidates": [self._candidate_summary(c) for c in candidates],
            "pick": self._pick_state(ctx, run, candidates),
            "copy": await self._copy(ctx, source),
            "result": await self._result(ctx, run, events),
            "eventsAvailable": bool(events),
            "replayOf": replay_of,
        }

    async def _campaign_run_for_action(self, ctx: TenantContext, run_id: str) -> Run:
        run = await self._run(ctx, run_id)
        if run.kind == "campaign_replay":
            raise JrError("REPLAY_ACTION_UNAVAILABLE")
        return run

    async def _candidate_map(self, ctx: TenantContext, run_id: str) -> dict[str, dict[str, Any]]:
        return {c["id"]: c for c in await self._candidates(ctx, run_id)}

    async def pick(
        self,
        ctx: TenantContext,
        run_id: str,
        candidate_id: str,
        chips: list[dict[str, str]] | None,
    ) -> None:
        ctx.require("runs.start")
        run = await self._campaign_run_for_action(ctx, run_id)
        gate = self.deps.pick_gates.get(ctx.tenant_id, run.id)
        if gate is None or not gate.awaiting:
            state = gate.state if gate is not None else self._pick_state(ctx, run, [])["state"]
            raise JrError("PICK_NOT_AWAITED", details={"state": state})
        # Demo sessions pick, but their chips are neither stored nor learned from (FR-072).
        kept = [] if ctx.demo else list(chips or [])
        candidates: dict[str, dict[str, Any]] = {}
        if kept:
            candidates = await self._candidate_map(ctx, run.id)
            if any(c["candidateId"] not in candidates for c in kept):
                raise JrError("CANDIDATE_NOT_FOUND")
        if candidate_id not in gate.candidate_ids:
            raise JrError("CANDIDATE_NOT_FOUND")
        if kept:
            # Chips are stored before the gate resolves so the run's picked/discarded status
            # write (which re-reads the candidate) keeps them.
            try:
                await preferences.record_chips(self.deps.repo, ctx, run.id, kept, candidates)
            except JrError:
                raise
            except Exception:  # noqa: BLE001 - the pick itself is accepted; chips are best effort
                logger.warning("storing pick chips failed for run %s", run.id)
        gate.submit(candidate_id, ctx.user_id, kept)
        await self.deps.audit.record(
            ctx,
            "campaign.pick",
            target=f"run:{run.id}",
            after={"candidateId": candidate_id, "chips": len(kept), "auto": False},
        )

    async def add_chips(self, ctx: TenantContext, run_id: str, chips: list[dict[str, str]]) -> None:
        if ctx.demo:
            raise JrError("DEMO_READ_ONLY")
        ctx.require("runs.start")
        run = await self._campaign_run_for_action(ctx, run_id)
        candidates = await self._candidate_map(ctx, run.id)
        await preferences.record_chips(self.deps.repo, ctx, run.id, chips, candidates)

    async def candidate_link(
        self, ctx: TenantContext, run_id: str, candidate_id: str
    ) -> dict[str, str]:
        run = await self._run(ctx, run_id)
        source = self._source_run_id(run)
        if run.kind == "campaign_replay" and source == run.id:
            head = await self._replay_head(ctx, run)
            source = (head or {}).get("sourceRunId") or run.id
        doc = await self.deps.repo.get_doc(ctx, candidate_id, "campaign_candidate")
        if doc is None or doc.get("runId") != source or not doc.get("workingRef"):
            raise JrError("CANDIDATE_NOT_FOUND")
        url, expires_at = await self.deps.storage.read_link(ctx, doc["workingRef"])
        return {"url": url, "expiresAt": expires_at}

    # Replays ------------------------------------------------------------------------------------

    async def list_replays(self, ctx: TenantContext) -> dict[str, Any]:
        return await replay.list_replays(self.deps, ctx)

    async def pin(self, ctx: TenantContext, run_id: str, label: str | None) -> dict[str, Any]:
        return await replay.pin(self.deps, ctx, run_id, label)

    async def unpin(self, ctx: TenantContext, replay_id: str) -> None:
        await replay.unpin(self.deps, ctx, replay_id)
