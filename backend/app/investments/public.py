from uuid import UUID

from sqlalchemy.orm import Session

from app.investments.service import Investments
from app.portfolio_scope import PortfolioScope


def assign_legacy_investments(db: Session, user_id: UUID, family_id: UUID) -> None:
    Investments(db, PortfolioScope(user_id, family_id)).assign_legacy_entries()
