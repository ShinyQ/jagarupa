"""Operator calibration set endpoints (feature 016 T084, FR-058 to FR-060).

Behind `require_platform_ops` (registered in the v1 router); no operation accepts a tenant id.
Sets, images and manifests live only in `_platform` and `platform/calibration/`.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, File, Form, Path, Request, UploadFile
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import ServicesDep
from app.core.errors import JrError, error_body
from app.eval.calibration import MAX_UPLOAD_BYTES, get_calibration
from app.eval.ops_guard import OpsCtx

router = APIRouter(prefix="/ops/calibration/sets", tags=["ops-calibration"])

SetIdPath = Annotated[str, Path(pattern=r"^[a-z0-9-]{3,40}$")]
ImageIdPath = Annotated[str, Path(pattern=r"^ci-[0-9a-z]{10}$")]
GATE_ID = r"^[A-Z][A-Z0-9]{1,9}(-[A-Z0-9]{1,10}){1,3}$"
ERRORS = {
    code: {
        "description": "Error",
        "content": {"application/json": {"example": error_body("CODE", "")}},
    }
    for code in (403, 404, 409, 413, 422)
}


def _errors(*codes: int) -> dict[int | str, dict[str, Any]]:
    return {c: ERRORS[c] for c in (403, *codes)}


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CreateSet(_Body):
    setId: str = Field(pattern=r"^[a-z0-9-]{3,40}$")


class Harvest(_Body):
    evalRunId: str = Field(pattern=r"^[0-9A-Za-z_-]{6,60}$")
    maxGenerated: int = Field(default=60, ge=0, le=60)
    maxPairs: int = Field(default=40, ge=0, le=40)


class GateLabel(_Body):
    gateId: str = Field(pattern=GATE_ID)
    result: Literal["pass", "fail"]


class GateLabelInput(_Body):
    gates: list[GateLabel] = Field(min_length=1, max_length=10)


@router.get(
    "",
    operation_id="listCalibrationSets",
    summary="Latest version of each calibration set with 10 minute image read links.",
    responses=_errors(),
)
async def list_calibration_sets(ops: OpsCtx, services: ServicesDep) -> dict[str, Any]:
    del ops
    return {"items": await get_calibration(services).list()}


@router.post("", operation_id="createCalibrationSet", status_code=201, responses=_errors(422))
async def create_calibration_set(
    body: CreateSet, ops: OpsCtx, services: ServicesDep
) -> dict[str, Any]:
    return await get_calibration(services).create(body.setId, ops.user_id)


@router.post(
    "/{setId}/images",
    operation_id="addCalibrationImage",
    status_code=201,
    responses=_errors(404, 413, 422),
)
async def add_calibration_image(
    setId: SetIdPath,  # noqa: N803
    request: Request,
    ops: OpsCtx,
    services: ServicesDep,
    file: Annotated[UploadFile, File()],
    image_class: Annotated[Literal["real", "hard_gate"], Form(alias="class")],
    photographer: Annotated[str | None, Form(max_length=80)] = None,
    consentDate: Annotated[str | None, Form(max_length=10)] = None,  # noqa: N803
    license: Annotated[str | None, Form(max_length=40)] = None,  # noqa: A002
    peoplePresent: Annotated[bool, Form()] = False,  # noqa: N803
    peopleConsentTag: Annotated[str | None, Form(max_length=80)] = None,  # noqa: N803
) -> dict[str, Any]:
    del ops
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > MAX_UPLOAD_BYTES + 65536:
        raise JrError("STIMULUS_TOO_LARGE")
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    consent = {
        "photographer": photographer,
        "date": consentDate,
        "license": license,
        "peoplePresent": peoplePresent,
        "peopleConsentTag": peopleConsentTag,
    }
    return await get_calibration(services).add_image(setId, data, image_class, consent)


@router.post(
    "/{setId}/harvest",
    operation_id="harvestCalibrationImages",
    status_code=202,
    summary="Copies raw generations and fidelity pairs from a completed eval run.",
    responses=_errors(404, 422),
)
async def harvest_calibration_images(
    setId: SetIdPath,  # noqa: N803
    body: Harvest,
    ops: OpsCtx,
    services: ServicesDep,
) -> dict[str, Any]:
    del ops
    return await get_calibration(services).start_harvest(
        setId, body.evalRunId, body.maxGenerated, body.maxPairs
    )


@router.post(
    "/{setId}/images/{imageId}/labels",
    operation_id="labelCalibrationImage",
    status_code=201,
    responses=_errors(404, 409),
)
async def label_calibration_image(
    setId: SetIdPath,  # noqa: N803
    imageId: ImageIdPath,  # noqa: N803
    body: GateLabelInput,
    ops: OpsCtx,
    services: ServicesDep,
) -> dict[str, Any]:
    gates = [g.model_dump() for g in body.gates]
    return await get_calibration(services).label(setId, imageId, gates, ops.user_id)


@router.post(
    "/{setId}/export",
    operation_id="exportCalibrationSet",
    summary="Writes platform/calibration/<setId>/<version>/manifest.json (007 format).",
    responses=_errors(404, 422),
)
async def export_calibration_set(
    setId: SetIdPath,  # noqa: N803
    ops: OpsCtx,
    services: ServicesDep,
) -> dict[str, Any]:
    return await get_calibration(services).export(setId, ops.user_id)
