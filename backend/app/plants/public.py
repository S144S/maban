"""Plants owns plant metadata and immutable care history.

HTTP interface: /api/families/{family_id}/plants. Reminder creation validates
plant references through the read-only application interface below.
"""

from typing import Annotated
from uuid import UUID

from fastapi import Depends
from sqlalchemy import select

from app.plants.dependencies import Service
from app.plants.models import CareEvent, Plant


class PlantAccess:
    def __init__(self, service):
        self._service = service

    def authorize(self, family_id: UUID, user_id: UUID, plant_id: UUID) -> None:
        self._service.detail(family_id, user_id, plant_id)


def access(service: Service) -> PlantAccess:
    return PlantAccess(service)


Access = Annotated[PlantAccess, Depends(access)]


def analysis_plants(db, family_id, end, limit):
    return db.execute(select(Plant.name, Plant.species, Plant.location, Plant.note, Plant.created_at).where(
        Plant.family_id == family_id, Plant.deleted_at.is_(None), Plant.created_at < end,
    ).order_by(Plant.created_at, Plant.id).limit(limit)).mappings().all()


def analysis_care(db, family_id, start, end, limit):
    return db.execute(select(
        Plant.name.label("plant"), Plant.species, CareEvent.action, CareEvent.note, CareEvent.performed_at,
    ).join(Plant, CareEvent.plant_id == Plant.id).where(
        CareEvent.family_id == family_id, Plant.family_id == family_id, Plant.deleted_at.is_(None),
        CareEvent.performed_at >= start, CareEvent.performed_at < end,
    ).order_by(CareEvent.performed_at, CareEvent.id).limit(limit)).mappings().all()
