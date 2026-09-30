from fastapi import APIRouter, Request

from app.api.v1.schemas import Health

router = APIRouter()


@router.get("/health", operation_id="health", response_model=Health)
def health_check(request: Request) -> Health:
    return Health(status="ok", version=request.app.version)
