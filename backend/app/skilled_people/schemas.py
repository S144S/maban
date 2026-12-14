import re
from typing import Annotated
from uuid import UUID

from pydantic import UUID4, BaseModel, ConfigDict, Field, StringConstraints, field_validator

LOCAL_DIGITS = "۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩"
ASCII_DIGITS = "01234567890123456789"
DIGITS = str.maketrans(LOCAL_DIGITS, ASCII_DIGITS)
DIAL_FORMATTING = re.compile(r"[\s().\-]+")
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class ContactFields(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Name
    specialty: Name
    phone: Annotated[str, StringConstraints(max_length=40)]
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None

    @field_validator("phone")
    @classmethod
    def normalize_phone(cls, value: str) -> str:
        normalized = DIAL_FORMATTING.sub("", value.translate(DIGITS))
        if not re.fullmatch(r"\+?[0-9]{7,15}", normalized):
            raise ValueError("Invalid contact phone")
        return normalized


class CreateContact(ContactFields):
    request_id: UUID


class UpdateContact(ContactFields):
    version: Annotated[int, Field(strict=True, ge=1, le=2147483647)]


class SharedContactToken(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: UUID4
