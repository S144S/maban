from uuid import UUID

from sqlalchemy.orm import Session

from app.assets.service import Assets
from app.portfolio_scope import PortfolioScope


def assign_legacy_assets(db: Session, user_id: UUID, family_id: UUID) -> None:
    Assets(db, PortfolioScope(user_id, family_id)).assign_legacy_entries()
