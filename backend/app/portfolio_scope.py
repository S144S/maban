from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class PortfolioScope:
    user_id: UUID
    family_id: UUID

    def entries(self, model):
        return (model.family_id == self.family_id,)
