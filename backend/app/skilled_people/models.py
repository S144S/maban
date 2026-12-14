from uuid import UUID, uuid4

from sqlalchemy import Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

SCHEMA = "skilled_people"


class Contact(Base):
    __tablename__ = "contacts"
    __table_args__ = (
        UniqueConstraint("family_id", "request_id", name="skilled_contact_request"),
        UniqueConstraint("share_token", name="skilled_contact_share_token"),
        {"schema": SCHEMA},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    family_id: Mapped[UUID] = mapped_column()
    request_id: Mapped[UUID] = mapped_column()
    name: Mapped[str] = mapped_column(String(80))
    specialty: Mapped[str] = mapped_column(String(80))
    phone: Mapped[str] = mapped_column(String(16))
    note: Mapped[str | None] = mapped_column(String(500))
    version: Mapped[int] = mapped_column(Integer, server_default="1")
    share_token: Mapped[UUID | None] = mapped_column()
