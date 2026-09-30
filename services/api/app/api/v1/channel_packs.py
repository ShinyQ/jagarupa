"""Channel pack catalog view and `validate_channel_spec` (feature 009, openapi.composer.yaml).

Thin: the catalog view and the validation service live in `app.channels`; the tenant comes only
from the verified caller context. Validation is a POST, so demo sessions get `DEMO_READ_ONLY`
(the demo write allowlist is unchanged)."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter

from app.api.deps import ServicesDep
from app.channels.schemas import (
    ChannelCatalogView,
    ValidateChannelSpecRequest,
    ValidateChannelSpecResponse,
)
from app.core.errors import JrError, error_body
from app.tenancy.context import TenantCtx

router = APIRouter(tags=["channel-packs"])

ERRORS = {
    code: {
        "description": "Error",
        "content": {"application/json": {"example": error_body("CODE", "")}},
    }
    for code in (403, 404, 413, 422)
}


def _channels(services: Any) -> Any:
    if getattr(services, "channels", None) is None:
        raise JrError("INTERNAL_ERROR", "The channel pack catalog is not configured.")
    return services.channels


@router.get(
    "/channel-packs",
    operation_id="getChannelPacks",
    response_model=ChannelCatalogView,
    response_model_exclude_none=True,
    summary="Channel pack catalog view (ids, labels, sizes, modes, verified flags).",
)
async def get_channel_packs(
    ctx: TenantCtx, services: ServicesDep, lang: Literal["id", "en"] | None = None
) -> dict:
    del ctx  # the catalog is platform data; the caller only needs a verified session
    return _channels(services).catalog_view(lang)


@router.post(
    "/channel-packs/validate",
    operation_id="validateChannelSpec",
    response_model=ValidateChannelSpecResponse,
    response_model_exclude_none=True,
    summary="validate_channel_spec: one image against one channel pack; bytes never stored.",
    responses={k: ERRORS[k] for k in (403, 404, 413, 422)},
)
async def validate_channel_spec(
    body: ValidateChannelSpecRequest, ctx: TenantCtx, services: ServicesDep
) -> dict:
    return await _channels(services).validation.validate(ctx, body.model_dump(exclude_none=True))
