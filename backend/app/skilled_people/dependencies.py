from collections.abc import Generator
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.families.public import require_family_manager
from app.skilled_people.service import Contacts
from app.users.public import CurrentUser


def contacts(request: Request, current: CurrentUser, family_id: UUID) -> Generator[Contacts]:
    with request.app.state.sessions.begin() as db:
        require_family_manager(db, family_id, current.id)
        yield Contacts(db, family_id)


Service = Annotated[Contacts, Depends(contacts, scope="function")]


def public_session(request: Request) -> Generator[Session]:
    with request.app.state.sessions() as db:
        yield db


PublicSession = Annotated[Session, Depends(public_session, scope="function")]
