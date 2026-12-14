from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from app.investments.dependencies import Service
from app.investments.schemas import CreateInvestment, SetInvestmentRate

router = APIRouter(prefix="/api/investments", tags=["investments"])


@router.get("")
def list_investments(service: Service,
                     offset: Annotated[int, Query(ge=0, le=1000000)] = 0):
    return service.list(offset)


@router.post("", status_code=201)
def create_investment(data: CreateInvestment, service: Service):
    return {"entry": service.create(data)}


@router.get("/summary")
def summary(service: Service):
    return service.summary()


@router.get("/rates")
def rates(service: Service):
    return service.rates()


@router.put("/rates")
def set_rate(data: SetInvestmentRate, service: Service):
    service.set_rate(data)
    return service.rates()


@router.get("/current-summary")
def current_summary(service: Service):
    return service.rates()["summary"]


@router.get("/report")
def report(start: date, end: date, service: Service):
    if not 0 <= (end - start).days < 366 or start.year < 2000 or end.year > 2100:
        raise HTTPException(status_code=422, detail="بازهٔ گزارش باید بین ۱ تا ۳۶۶ روز باشه.")
    return service.report(start, end)
