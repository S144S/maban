"""Read-only authorization contract; no ORM entities leave this module."""

from typing import Annotated
from uuid import UUID

from fastapi import Depends

from app.families.dependencies import Service
from app.families.service import Families, active_family_exists, find_member_family


class FamilyAccess:
    def __init__(self, service):
        self._service = service

    def authorize(self, family_id: UUID, user_id: UUID) -> None:
        self._service.require_member(family_id, user_id)

    def require_manager(self, family_id: UUID, user_id: UUID) -> None:
        self._service.require_manager(family_id, user_id)

    def require_member(self, family_id: UUID, member_id: UUID) -> None:
        self._service.require_member(family_id, member_id)


def access(service: Service) -> FamilyAccess:
    return FamilyAccess(service)


Access = Annotated[FamilyAccess, Depends(access)]


def is_member(db, family_id: UUID, user_id: UUID) -> bool:
    """Check active membership in the caller transaction."""
    return find_member_family(db, family_id, user_id) is not None


def is_active_family(db, family_id: UUID) -> bool:
    return active_family_exists(db, family_id)


def require_family_manager(db, family_id: UUID, user_id: UUID) -> None:
    """Authorize a management action within the caller's transaction."""
    Families(db).require_manager(family_id, user_id)
