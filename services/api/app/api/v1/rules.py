"""Rules packs and compliance endpoints (feature 008, contracts/openapi.rules.yaml). Thin: every
operation calls `RulesViews`; tenant only from the verified caller context. Tenant and brand packs,
runs, snapshots and confirmations of other tenants are indistinguishable from not found. The
standalone confirmation is refused for demo sessions by the 001 demo policy (`DEMO_READ_ONLY`);
pre-check confirmations travel inside run start (`majorConfirmations`)."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Path, Query
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import ServicesDep
from app.core.errors import error_body
from app.rules.models import FINGERPRINT, PACK_ID, RULE_ID, SLUG, Confirmation, Finding
from app.rules.views import RulesViews
from app.tenancy.context import TenantCtx

router = APIRouter(tags=["rules"])

RunIdPath = Annotated[str, Path(pattern=r"^r-[0-9A-Za-z]{10,40}$")]
NamespacePath = Annotated[str, Path(pattern=r"^[a-z]+$")]
NamePath = Annotated[str, Path(pattern=r"^[a-z0-9-]{2,60}$")]
VersionPath = Annotated[int, Path(ge=1)]
ERRORS = {
    code: {
        "description": "Error",
        "content": {"application/json": {"example": error_body("CODE", "")}},
    }
    for code in (403, 404, 409, 422, 503)
}
Layer = Literal["global", "category", "tenant", "brand"]


class _Flat(BaseModel):
    model_config = ConfigDict(extra="forbid")


class BilingualText(_Flat):
    id: str
    en: str


class PartialText(_Flat):
    id: str | None = None
    en: str | None = None


class ResolvedPack(_Flat):
    packId: str = Field(pattern=PACK_ID)
    version: int | None = Field(default=None, ge=1)
    layer: Literal["global", "category", "channel", "tenant", "brand"]
    resolved: bool
    verified: bool | None = None
    fingerprint: str | None = Field(default=None, pattern=FINGERPRINT)
    referencedVersion: int | None = Field(default=None, ge=1)
    lagging: bool | None = None
    reason: str | None = Field(default=None, max_length=80)


class ResolvedRuleCount(_Flat):
    total: int = Field(ge=0)
    unverified: int = Field(ge=0)
    blocker: int | None = Field(default=None, ge=0)
    major: int | None = Field(default=None, ge=0)
    minor: int | None = Field(default=None, ge=0)
    delegated: int | None = Field(default=None, ge=0)
    notices: int | None = Field(default=None, ge=0)


class ResolvedWarning(_Flat):
    code: Literal[
        "pack_unresolved",
        "reference_lagging",
        "weakening_ignored",
        "reference_ignored",
        "severity_conflict",
    ]
    messageKey: str = Field(pattern=r"^rules\.[A-Za-z0-9_.-]{3,120}$")
    packId: str | None = None
    ruleId: str | None = None


class ResolvedRules(_Flat):
    """resolved-rules.v1 (summary, no tenant ids)."""

    schemaVersion: Literal[1]
    fingerprint: str = Field(pattern=FINGERPRINT)
    evaluationDate: str
    packs: list[ResolvedPack] = Field(min_length=1, max_length=40)
    ruleCount: ResolvedRuleCount
    warnings: list[ResolvedWarning] = Field(max_length=30)


class RuleFinding(Finding):
    """rule-finding.v1."""


class RuleConfirmation(Confirmation):
    """rule-confirmation.v1."""


class RunRulesFinding(_Flat):
    stage: Literal["precheck", "copy", "in_loop", "final"]
    subjectId: str | None = Field(default=None, max_length=60)
    finding: RuleFinding


class RunRules(_Flat):
    resolved: ResolvedRules
    findings: list[RunRulesFinding] = Field(max_length=300)
    openMajor: list[RuleFinding] = Field(max_length=50)
    confirmations: list[RuleConfirmation] = Field(max_length=50)
    adviceLabel: bool | None = None


class ConfirmRequest(_Flat):
    ruleId: str = Field(pattern=RULE_ID)
    findingFingerprint: str = Field(pattern=FINGERPRINT)
    reasonId: str = Field(pattern=SLUG)
    reasonText: str | None = Field(default=None, min_length=10, max_length=300)


class PackVersionItem(_Flat):
    version: int = Field(ge=1)
    publishedAt: str
    changeNote: str | None = Field(default=None, max_length=300)
    effectiveFrom: str
    effectiveTo: str | None = None
    verified: bool
    ruleCount: int = Field(ge=0)
    fingerprint: str | None = None


class PackVersionList(_Flat):
    packId: str
    layer: Layer
    activeVersion: int | None = Field(default=None, ge=1)
    versions: list[PackVersionItem] = Field(max_length=100)


class RuleSourceView(_Flat):
    citation: str
    url: str | None = None
    status: Literal["verified", "secondary", "unverified", "house_rule"]


class RuleView(_Flat):
    ruleId: str = Field(pattern=RULE_ID)
    title: BilingualText
    topic: str | None = None
    severity: Literal["BLOCKER", "MAJOR", "MINOR"]
    checkType: Literal["code", "text", "vision"]
    evaluatorKind: Literal["deterministic", "llm_assisted", "vision", "delegated"]
    delegatedTo: Literal["003", "007", "009"] | None = None
    verified: bool
    packId: str
    packVersion: int = Field(ge=1)
    sources: list[RuleSourceView] = Field(max_length=5)
    fixHint: BilingualText
    effectiveFrom: str | None = None
    effectiveTo: str | None = None
    status: Literal["active", "notice", "inactive"]
    extendedBy: list[str] | None = Field(default=None, max_length=5)
    lexiconTermCount: int | None = Field(default=None, ge=0)


class PackDisclaimerView(_Flat):
    id: str
    text: PartialText
    placement: str


class PackView(_Flat):
    packId: str
    version: int = Field(ge=1)
    layer: Layer
    title: BilingualText
    description: PartialText | None = None
    verified: bool
    checked: str
    effectiveFrom: str
    effectiveTo: str | None = None
    rules: list[RuleView] = Field(max_length=60)
    disclaimers: list[PackDisclaimerView] = Field(max_length=20)


def _views(services: Any) -> RulesViews:
    return RulesViews.from_services(services)


@router.get(
    "/rules/active",
    operation_id="getActiveRules",
    response_model=ResolvedRules,
    response_model_exclude_none=True,
    summary="Resolved rules packs for the caller's tenant and a brand (default the active brand) "
    "as a pre-check would use them today, with lagging references and warnings.",
    responses={k: ERRORS[k] for k in (404, 503)},
)
async def get_active_rules(
    ctx: TenantCtx,
    services: ServicesDep,
    brandId: Annotated[str | None, Query(pattern=r"^b-[0-9A-Za-z]{10,40}$")] = None,  # noqa: N803
) -> dict:
    return await _views(services).active(ctx, brandId)


@router.get(
    "/rules/packs/{namespace}/{name}/versions",
    operation_id="listRulesPackVersions",
    response_model=PackVersionList,
    response_model_exclude_none=True,
    summary="Version history of a pack visible to the caller's tenant (newest first).",
    responses={404: ERRORS[404]},
)
async def list_pack_versions(
    namespace: NamespacePath, name: NamePath, ctx: TenantCtx, services: ServicesDep
) -> dict:
    return await _views(services).pack_versions(ctx, namespace, name)


@router.get(
    "/rules/packs/{namespace}/{name}/versions/{version}",
    operation_id="getRulesPackVersion",
    response_model=PackView,
    response_model_exclude_none=True,
    summary="One pack version for display (binding omitted, lexicon term counts only).",
    responses={404: ERRORS[404]},
)
async def get_pack_version(
    namespace: NamespacePath,
    name: NamePath,
    version: VersionPath,
    ctx: TenantCtx,
    services: ServicesDep,
) -> dict:
    return await _views(services).pack_view(ctx, namespace, name, version)


@router.get(
    "/runs/{runId}/rules",
    operation_id="getRunRules",
    response_model=RunRules,
    response_model_exclude_none=True,
    summary="Rules snapshot of a run, findings by stage, open MAJOR findings and confirmations.",
    responses={404: ERRORS[404]},
)
async def get_run_rules(runId: RunIdPath, ctx: TenantCtx, services: ServicesDep) -> dict:  # noqa: N803
    return await _views(services).run_rules(ctx, runId)


@router.post(
    "/runs/{runId}/rules/confirmations",
    operation_id="confirmRuleFinding",
    status_code=201,
    response_model=RuleConfirmation,
    response_model_exclude_none=True,
    summary="Record the owner's confirmation with a reason for an open MAJOR finding of the run. "
    "BLOCKER and MINOR findings are refused; refused for demo sessions.",
    responses={k: ERRORS[k] for k in (403, 404, 409, 422)},
)
async def confirm_rule_finding(
    runId: RunIdPath,  # noqa: N803
    body: ConfirmRequest,
    ctx: TenantCtx,
    services: ServicesDep,
) -> dict:
    return await _views(services).confirm(
        ctx, runId, body.ruleId, body.findingFingerprint, body.reasonId, body.reasonText
    )
