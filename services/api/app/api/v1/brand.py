"""Brand endpoints (feature 004, contracts/openapi.brand.yaml). Thin: every operation calls
`BrandService`; tenant only from the verified caller context. Kit runs start through the 001
`createRun` operation with `kind: brand_kit`."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Header, Path, Query, Response

from app.api.deps import ServicesDep
from app.brand.models import (
    BrandCatalogView,
    BrandStatus,
    KitDraftPatch,
    KitDraftView,
    KitSuggestions,
    KitVersionList,
    KitVersionSummary,
    KitVersionView,
    ReadLink,
    RegulatedProfilePut,
    RegulatedProfileView,
)
from app.brand.service import BrandService
from app.core.errors import JrError, error_body
from app.tenancy.context import TenantCtx

router = APIRouter(tags=["brand"])

VersionPath = Annotated[int, Path(ge=1, le=999999)]
IfMatch = Annotated[str | None, Header(alias="If-Match")]
ERRORS = {
    code: {
        "description": "Error",
        "content": {"application/json": {"example": error_body("CODE", "")}},
    }
    for code in (403, 404, 409, 412, 422)
}


def _brand(services: Any) -> BrandService:
    if services.brand is None:
        raise JrError("INTERNAL_ERROR", "Brand kit is not configured.")
    return services.brand


def _etag(response: Response, etag: str) -> None:
    response.headers["ETag"] = f'"{etag.strip(chr(34))}"'


@router.get("/brand", operation_id="getBrand", response_model=BrandStatus)
async def get_brand(ctx: TenantCtx, services: ServicesDep) -> BrandStatus:
    return await _brand(services).status(ctx)


@router.get("/brand/catalog", operation_id="getBrandCatalog", response_model=BrandCatalogView)
async def get_catalog(ctx: TenantCtx, services: ServicesDep) -> BrandCatalogView:  # noqa: ARG001
    return _brand(services).catalog()


@router.get(
    "/brand/kit/suggestions",
    operation_id="getKitSuggestions",
    response_model=KitSuggestions,
    responses={403: ERRORS[403]},
)
async def get_suggestions(ctx: TenantCtx, services: ServicesDep) -> KitSuggestions:
    return await _brand(services).suggest_inputs(ctx)


@router.get(
    "/brand/kit/draft",
    operation_id="getKitDraft",
    response_model=KitDraftView,
    responses={404: ERRORS[404]},
)
async def get_draft(ctx: TenantCtx, services: ServicesDep, response: Response) -> KitDraftView:
    view = await _brand(services).get_draft(ctx)
    _etag(response, view.etag)
    return view


@router.post(
    "/brand/kit/draft",
    operation_id="createKitDraftFromActive",
    status_code=201,
    response_model=KitDraftView,
    responses={k: ERRORS[k] for k in (403, 409)},
)
async def create_draft(ctx: TenantCtx, services: ServicesDep, response: Response) -> KitDraftView:
    view = await _brand(services).create_draft_from_active(ctx)
    _etag(response, view.etag)
    return view


@router.patch(
    "/brand/kit/draft",
    operation_id="updateKitDraft",
    response_model=KitDraftView,
    responses={k: ERRORS[k] for k in (403, 404, 412, 422)},
)
async def update_draft(
    body: KitDraftPatch,
    ctx: TenantCtx,
    services: ServicesDep,
    response: Response,
    if_match: IfMatch = None,
) -> KitDraftView:
    if not body.model_fields_set:
        raise JrError("VALIDATION_ERROR", details={"fields": {"body": "at least one field"}})
    view = await _brand(services).update_draft(ctx, body, if_match)
    _etag(response, view.etag)
    return view


@router.delete(
    "/brand/kit/draft",
    operation_id="discardKitDraft",
    status_code=204,
    responses={k: ERRORS[k] for k in (404, 412)},
)
async def discard_draft(
    ctx: TenantCtx, services: ServicesDep, if_match: IfMatch = None
) -> Response:
    await _brand(services).discard_draft(ctx, if_match)
    return Response(status_code=204)


@router.post(
    "/brand/kit/draft/confirm",
    operation_id="confirmKitDraft",
    status_code=201,
    response_model=KitVersionSummary,
    responses={k: ERRORS[k] for k in (403, 404, 409, 412, 422)},
)
async def confirm_draft(
    ctx: TenantCtx, services: ServicesDep, if_match: IfMatch = None
) -> KitVersionSummary:
    return await _brand(services).confirm_draft(ctx, if_match)


@router.get("/brand/kit/versions", operation_id="listKitVersions", response_model=KitVersionList)
async def list_versions(ctx: TenantCtx, services: ServicesDep) -> KitVersionList:
    return await _brand(services).list_versions(ctx)


@router.get(
    "/brand/kit/versions/{version}",
    operation_id="getKitVersion",
    response_model=KitVersionView,
    responses={404: ERRORS[404]},
)
async def get_version(
    version: VersionPath, ctx: TenantCtx, services: ServicesDep
) -> KitVersionView:
    return await _brand(services).get_version(ctx, version)


@router.post(
    "/brand/kit/versions/{version}/rollback",
    operation_id="rollbackKitVersion",
    status_code=201,
    response_model=KitVersionSummary,
    responses={k: ERRORS[k] for k in (403, 404, 409)},
)
async def rollback(
    version: VersionPath, ctx: TenantCtx, services: ServicesDep
) -> KitVersionSummary:
    return await _brand(services).rollback(ctx, version)


@router.get(
    "/brand/kit/versions/{version}/brandbook",
    operation_id="getBrandbookLink",
    response_model=ReadLink,
    responses={404: ERRORS[404]},
)
async def brandbook_link(
    version: VersionPath,
    ctx: TenantCtx,
    services: ServicesDep,
    lang: Annotated[Literal["id", "en"], Query()] = "id",
) -> ReadLink:
    return await _brand(services).brandbook_link(ctx, version, lang)


@router.get(
    "/brand/resolved",
    operation_id="getResolvedBrand",
    summary="Resolved Brand {profile, rubric, rules_packs} (resolved-brand.v1).",
    responses={404: ERRORS[404]},
)
async def get_resolved(
    ctx: TenantCtx,
    services: ServicesDep,
    version: Annotated[int | None, Query(ge=1)] = None,
) -> dict[str, Any]:
    service = _brand(services)
    from app.brand.permissions import require_read

    require_read(ctx)
    resolved = await service.resolve(ctx, version=version)
    if resolved is None:
        raise JrError("NOT_FOUND" if version is not None else "BRAND_KIT_NONE")
    return resolved


@router.get(
    "/brand/regulated", operation_id="getRegulatedProfile", response_model=RegulatedProfileView
)
async def get_regulated(
    ctx: TenantCtx, services: ServicesDep, response: Response
) -> RegulatedProfileView:
    view = await _brand(services).get_regulated(ctx)
    _etag(response, view.etag)
    return view


@router.put(
    "/brand/regulated",
    operation_id="putRegulatedProfile",
    response_model=RegulatedProfileView,
    responses={k: ERRORS[k] for k in (403, 412, 422)},
)
async def put_regulated(
    body: RegulatedProfilePut,
    ctx: TenantCtx,
    services: ServicesDep,
    response: Response,
    if_match: IfMatch = None,
) -> RegulatedProfileView:
    view = await _brand(services).put_regulated(ctx, body, if_match)
    _etag(response, view.etag)
    return view
