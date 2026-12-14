from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query

from app.expenses.dependencies import Service
from app.expenses.schemas import (
    CreateCategory,
    CreateExpense,
    SetCategoryMonthlyLimit,
    UpdateCategory,
    UpdateExpense,
)
from app.users.public import CurrentUser

router = APIRouter(prefix="/api/families/{family_id}/expenses", tags=["expenses"])


@router.get("")
def list_expenses(
    family_id: UUID,
    current: CurrentUser,
    service: Service,
    offset: Annotated[int, Query(ge=0, le=1000000)] = 0,
):
    return service.list(family_id, current.id, offset)


@router.post("", status_code=201)
def create_expense(family_id: UUID, data: CreateExpense, current: CurrentUser, service: Service):
    return {"entry": service.create(family_id, current.id, data)}


@router.get("/categories")
def list_categories(family_id: UUID, current: CurrentUser, service: Service):
    return service.categories(family_id, current.id)


@router.post("/categories", status_code=201)
def create_category(family_id: UUID, data: CreateCategory, current: CurrentUser, service: Service):
    return {"category": service.create_category(family_id, current.id, data)}


@router.patch("/categories/{category_id}")
def update_category(family_id: UUID, category_id: UUID, data: UpdateCategory,
                    current: CurrentUser, service: Service):
    return {"category": service.update_category(family_id, current.id, category_id, data)}


@router.delete("/categories/{category_id}", status_code=204)
def delete_category(family_id: UUID, category_id: UUID, current: CurrentUser, service: Service):
    service.delete_category(family_id, current.id, category_id)


@router.put("/categories/{category_id}/monthly-limit")
def set_category_monthly_limit(family_id: UUID, category_id: UUID, data: SetCategoryMonthlyLimit,
                               current: CurrentUser, service: Service):
    return {"category": service.set_category_monthly_limit(family_id, current.id, category_id, data)}


@router.get("/report")
def report(family_id: UUID, start: date, end: date, current: CurrentUser, service: Service,
           offset: Annotated[int, Query(ge=0, le=1000000)] = 0,
           group_key: Annotated[str | None, Query(min_length=1, max_length=36)] = None,
           group_name: Annotated[str | None, Query(min_length=1, max_length=80)] = None):
    if not 0 <= (end - start).days < 366 or start.year < 2000 or end.year > 2100:
        raise HTTPException(status_code=422, detail="بازهٔ گزارش باید بین ۱ تا ۳۶۶ روز باشه.")
    if group_name is not None and group_key is None:
        raise HTTPException(status_code=422, detail="برای فیلتر نام دسته، شناسهٔ دسته رو هم بفرستین.")
    return service.report(family_id, current.id, start, end, offset, group_key=group_key, group_name=group_name)


@router.put("/{entry_id}")
def update_expense(family_id: UUID, entry_id: UUID, data: UpdateExpense,
                  current: CurrentUser, service: Service):
    return {"entry": service.update(family_id, current.id, entry_id, data)}


@router.delete("/{entry_id}", status_code=204)
def delete_expense(family_id: UUID, entry_id: UUID, current: CurrentUser, service: Service,
                  version: Annotated[int, Query(ge=1, le=2147483647)]):
    service.delete(family_id, current.id, entry_id, version)
