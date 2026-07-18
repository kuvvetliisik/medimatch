from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.config import Settings, get_settings
from app.db import Resources
from app.dependencies import get_resources
from app.models import (
    Drug,
    EquivalentDrug,
    Interaction,
    InteractionCheckRequest,
    InteractionCheckResponse,
    SearchResult,
)
from app.services.drugs import DrugService


router = APIRouter()


def get_service(
    resources: Annotated[Resources, Depends(get_resources)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> DrugService:
    return DrugService(resources, settings)


@router.get("/drugs/search", response_model=SearchResult, summary="İlaç ara")
async def search_drugs(
    service: Annotated[DrugService, Depends(get_service)],
    settings: Annotated[Settings, Depends(get_settings)],
    q: str | None = Query(default=None, min_length=2),
    atc_code: str | None = Query(default=None),
    active_ingredient: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1),
) -> SearchResult:
    size = min(size, settings.search_max_page_size)
    return await service.search(q, atc_code, active_ingredient, page, size)


@router.get("/drugs/{drug_id}", response_model=Drug, summary="İlaç detayını getir")
async def get_drug(
    drug_id: str,
    service: Annotated[DrugService, Depends(get_service)],
) -> Drug:
    drug = await service.get_by_id(drug_id)
    if not drug:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="İlaç bulunamadı.")
    return drug


@router.get(
    "/drugs/{drug_id}/equivalents",
    response_model=list[EquivalentDrug],
    summary="Muadil ilaçları bul",
)
async def get_equivalents(
    drug_id: str,
    service: Annotated[DrugService, Depends(get_service)],
    limit: int = Query(default=20, ge=1, le=100),
) -> list[EquivalentDrug]:
    equivalents = await service.equivalents(drug_id, limit)
    if equivalents is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="İlaç bulunamadı.")
    return equivalents


@router.get(
    "/interactions",
    response_model=list[Interaction],
    summary="İki ilaç arasındaki etkileşimleri sorgula",
)
async def get_interactions(
    service: Annotated[DrugService, Depends(get_service)],
    drug_a: str = Query(min_length=1),
    drug_b: str = Query(min_length=1),
) -> list[Interaction]:
    return await service.interactions_between(drug_a, drug_b)


@router.post(
    "/interactions/check",
    response_model=InteractionCheckResponse,
    summary="Bir ilaç listesindeki tüm çiftleri kontrol et",
)
async def check_interactions(
    request: InteractionCheckRequest,
    service: Annotated[DrugService, Depends(get_service)],
) -> InteractionCheckResponse:
    return await service.check_interactions(request.drugs)

