from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from app.skilled_people.dependencies import PublicSession, Service
from app.skilled_people.schemas import CreateContact, SharedContactToken, UpdateContact
from app.skilled_people.service import read_shared_contact

router = APIRouter(prefix="/api/families/{family_id}/skilled-people", tags=["skilled-people"])
public_router = APIRouter(prefix="/api/shared-contact", tags=["skilled-people"])


@router.get("")
def list_contacts(service: Service, q: Annotated[str, Query(max_length=80)] = "",
                  offset: Annotated[int, Query(ge=0, le=1000000)] = 0):
    return service.list(q, offset)


@router.post("", status_code=201)
def create_contact(data: CreateContact, service: Service):
    return {"contact": service.create(data)}


@router.put("/{contact_id}")
def update_contact(contact_id: UUID, data: UpdateContact, service: Service):
    return {"contact": service.update(contact_id, data)}


@router.delete("/{contact_id}", status_code=204)
def delete_contact(contact_id: UUID, version: Annotated[int, Query(ge=1, le=2147483647)], service: Service):
    service.delete(contact_id, version)


@router.get("/{contact_id}/share")
def get_share_link(contact_id: UUID, service: Service):
    return service.share_link(contact_id)


@router.put("/{contact_id}/share")
def enable_share_link(contact_id: UUID, service: Service):
    return service.share_link(contact_id, enabled=True)


@router.delete("/{contact_id}/share", status_code=204)
def disable_share_link(contact_id: UUID, service: Service):
    service.share_link(contact_id, enabled=False)


@public_router.post("")
def shared_contact(data: SharedContactToken, session: PublicSession):
    return {"contact": read_shared_contact(session, data.token)}
