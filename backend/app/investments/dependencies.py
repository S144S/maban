from collections.abc import Generator
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request

from app.families.public import require_family_manager
from app.investments.service import Investments
from app.portfolio_scope import PortfolioScope
from app.users.public import CurrentUser


def investments(request: Request, current: CurrentUser, family_id: UUID) -> Generator[Investments]:
    with request.app.state.sessions.begin() as db:
        require_family_manager(db, family_id, current.id)
        yield Investments(db, PortfolioScope(current.id, family_id))


Service = Annotated[Investments, Depends(investments, scope="function")]
