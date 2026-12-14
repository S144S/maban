from collections.abc import Generator
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request

from app.assets.service import Assets
from app.families.public import require_family_manager
from app.portfolio_scope import PortfolioScope
from app.users.public import CurrentUser


def assets(request: Request, current: CurrentUser, family_id: UUID) -> Generator[Assets]:
    with request.app.state.sessions.begin() as db:
        require_family_manager(db, family_id, current.id)
        yield Assets(db, PortfolioScope(current.id, family_id))


Service = Annotated[Assets, Depends(assets, scope="function")]
