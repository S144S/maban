from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


class IncomeFields(BaseModel):
    model_config = ConfigDict(extra="forbid")
    amount_toman: Annotated[int, Field(strict=True, gt=0, le=1000000000000)]
    source: Literal["salary", "subsidy", "voucher", "gift", "other", "borrowing", "loan"]
    from_member_id: UUID
    location_id: UUID | None = None
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None


class CreateIncome(IncomeFields):
    request_id: UUID


class UpdateIncome(IncomeFields):
    version: Annotated[int, Field(strict=True, ge=1, le=2147483647)]
