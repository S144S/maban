"""Family-scoped lookup contract; no ORM entities cross module boundaries."""
from typing import Annotated
from uuid import UUID

from fastapi import Depends
from sqlalchemy import select

from app.money_locations.dependencies import Service
from app.money_locations.models import MoneyLocation


class LocationDirectory:
    def __init__(self, service):
        self._service = service

    def require(self, family_id: UUID, user_id: UUID, location_id: UUID) -> str:
        return self._service.require(family_id, user_id, location_id)


def directory(service: Service) -> LocationDirectory:
    return LocationDirectory(service)


Directory = Annotated[LocationDirectory, Depends(directory)]


def analysis_locations(db, family_id, end, limit):
    row = MoneyLocation
    return db.execute(select(row.name, row.created_at).where(
        row.family_id == family_id, row.deleted_at.is_(None), row.created_at < end,
    ).order_by(row.name, row.id).limit(limit)).mappings().all()
