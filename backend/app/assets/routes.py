from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query

from app.assets.dependencies import Service
from app.assets.schemas import CreateAsset, SetAssetRate

router = APIRouter(prefix="/api/assets", tags=["assets"])


@router.get("")
def list_assets(service: Service,
                     offset: Annotated[int, Query(ge=0, le=1000000)] = 0):
    return service.list(offset)


@router.post("", status_code=201)
def create_asset(data: CreateAsset, service: Service):
    return {"entry": service.create(data)}


@router.get("/summary")
def summary(service: Service):
    return service.summary()


@router.get("/rates")
def rates(service: Service):
    return service.rates()


@router.put("/rates/{asset_id}")
def set_rate(asset_id: UUID, data: SetAssetRate, service: Service):
    service.set_rate(asset_id, data)
    return service.rates()


@router.get("/current-summary")
def current_summary(service: Service):
    return service.current_summary()


@router.get("/report")
def report(start: date, end: date, service: Service):
    if not 0 <= (end - start).days < 366 or start.year < 2000 or end.year > 2100:
        raise HTTPException(status_code=422, detail="بازهٔ گزارش باید بین ۱ تا ۳۶۶ روز باشه.")
    return service.report(start, end)
