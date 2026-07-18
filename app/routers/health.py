from typing import Annotated

from fastapi import APIRouter, Depends

from app.db import Resources
from app.dependencies import get_resources
from app.models import HealthResponse


router = APIRouter()


@router.get("/health", response_model=HealthResponse, tags=["health"])
async def health(resources: Annotated[Resources, Depends(get_resources)]) -> HealthResponse:
    mongo_status = "up"
    elasticsearch_status = "up"
    try:
        await resources.database.command("ping")
    except Exception:
        mongo_status = "down"
    try:
        if not await resources.elasticsearch.ping():
            elasticsearch_status = "down"
    except Exception:
        elasticsearch_status = "down"
    overall = "ok" if mongo_status == elasticsearch_status == "up" else "degraded"
    return HealthResponse(
        status=overall,
        mongodb=mongo_status,
        elasticsearch=elasticsearch_status,
    )

