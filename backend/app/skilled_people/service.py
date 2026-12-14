from uuid import UUID, uuid4

from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.families.public import is_active_family
from app.skilled_people.models import Contact
from app.skilled_people.schemas import ASCII_DIGITS, DIAL_FORMATTING, LOCAL_DIGITS

PAGE_SIZE = 25
SEARCH_FROM = "يىك" + LOCAL_DIGITS
SEARCH_TO = "ییک" + ASCII_DIGITS
SEARCH_TRANSLATION = str.maketrans(SEARCH_FROM, SEARCH_TO)


class ContactError(Exception):
    def __init__(self, message: str, status: int):
        self.message, self.status = message, status


def read_shared_contact(db: Session, token: UUID):
    row = db.scalar(select(Contact).where(Contact.share_token == token))
    if row is None or not is_active_family(db, row.family_id):
        raise ContactError("این لینک کارت ویزیت معتبر نیست.", 404)
    return {"name": row.name, "specialty": row.specialty, "phone": row.phone}


class Contacts:
    def __init__(self, db: Session, family_id: UUID):
        self.db = db
        self.family_id = family_id

    @staticmethod
    def view(row):
        return {
            "id": row.id, "name": row.name, "specialty": row.specialty, "phone": row.phone,
            "note": row.note, "version": row.version,
        }

    def list(self, query, offset):
        statement = select(Contact).where(Contact.family_id == self.family_id)
        if query := query.strip().translate(SEARCH_TRANSLATION):
            matches = [
                func.translate(column, SEARCH_FROM, SEARCH_TO).icontains(query, autoescape=True)
                for column in (Contact.name, Contact.specialty, Contact.note)
            ]
            dial = DIAL_FORMATTING.sub("", query)
            if dial.lstrip("+").isdigit():
                matches.append(Contact.phone.contains(dial, autoescape=True))
            statement = statement.where(or_(*matches))
        rows = self.db.scalars(statement.order_by(Contact.name, Contact.id)
                               .offset(offset).limit(PAGE_SIZE + 1)).all()
        return {
            "contacts": [self.view(row) for row in rows[:PAGE_SIZE]],
            "previous_offset": max(0, offset - PAGE_SIZE) if offset else None,
            "next_offset": offset + PAGE_SIZE if len(rows) > PAGE_SIZE else None,
        }

    def create(self, data):
        values = data.model_dump()
        values["note"] = data.note or None
        self.db.execute(insert(Contact).values(id=uuid4(), family_id=self.family_id, **values)
                        .on_conflict_do_nothing(constraint="skilled_contact_request"))
        row = self.db.scalar(select(Contact).where(
            Contact.family_id == self.family_id, Contact.request_id == data.request_id,
        ).with_for_update())
        if row is None or any(getattr(row, field) != value for field, value in values.items()):
            raise ContactError("این درخواست قبلاً ثبت شده. فرم رو دوباره باز کنین.", 409)
        return self.view(row)

    def get_for_write(self, contact_id, version):
        row = self.db.scalar(select(Contact).where(
            Contact.family_id == self.family_id, Contact.id == contact_id,
        ).with_for_update())
        if row is not None and row.version != version:
            raise ContactError("این ثبت تغییر کرده. فهرست رو به‌روز کنین و دوباره امتحان کنین.", 409)
        return row

    def update(self, contact_id, data):
        row = self.get_for_write(contact_id, data.version)
        if row is None:
            raise ContactError("این فرد در دفترچهٔ خانواده پیدا نشد.", 404)
        row.name, row.specialty, row.phone, row.note = data.name, data.specialty, data.phone, data.note or None
        row.version += 1
        return self.view(row)

    def delete(self, contact_id, version):
        row = self.get_for_write(contact_id, version)
        if row is not None:
            self.db.delete(row)

    def share_link(self, contact_id: UUID, *, enabled: bool | None = None):
        statement = select(Contact).where(Contact.family_id == self.family_id, Contact.id == contact_id)
        if enabled is not None:
            statement = statement.with_for_update()
        row = self.db.scalar(statement)
        if row is None:
            raise ContactError("این فرد در دفترچهٔ خانواده پیدا نشد.", 404)
        if enabled is True and row.share_token is None:
            row.share_token = uuid4()
        if enabled is False:
            row.share_token = None
        return {"token": row.share_token}
