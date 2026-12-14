from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import Numeric, case, cast, exists, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.assets.models import Asset, AssetSnapshot
from app.portfolio_scope import PortfolioScope
from app.valuation_history import capture, lock_history, report_history


class AssetError(Exception):
    def __init__(self, message: str):
        self.message = message


class Assets:
    def __init__(self, db: Session, scope: PortfolioScope):
        self.db = db
        self.scope = scope

    def assign_legacy_entries(self):
        unassigned = (Asset.user_id == self.scope.user_id, Asset.family_id.is_(None))
        if not self.db.scalar(select(exists().where(*unassigned))):
            return
        self.begin_history()
        self.db.execute(update(Asset).where(*unassigned).values(family_id=self.scope.family_id))
        self.snapshot()

    @staticmethod
    def view(row):
        result = {"id": str(row.id), "kind": row.kind, "title": row.title, "location": row.location,
                "area_sqm": str(row.area_sqm) if row.area_sqm is not None else None,
                "brand": row.brand, "model": row.model, "manufacture_year": row.manufacture_year,
                "year_calendar": row.year_calendar, "purchase_price_toman": row.purchase_price_toman,
                "price_per_sqm_toman": row.price_per_sqm_toman,
                "description": row.description, "created_at": row.created_at.isoformat()}
        if row.kind == "savings":
            result["savings_amount_toman"] = row.savings_amount_toman
        return result

    def create(self, data):
        self.begin_history()
        values = {
            **data.model_dump(),
            "user_id": self.scope.user_id,
            "family_id": self.scope.family_id,
            "description": data.description or None,
        }
        self.db.execute(insert(Asset).values(id=uuid4(), created_at=datetime.now(UTC), **values)
                        .on_conflict_do_nothing(constraint="asset_request"))
        row = self.db.scalar(select(Asset).where(
            Asset.user_id == self.scope.user_id, Asset.request_id == data.request_id))
        if any(getattr(row, key) != value for key, value in values.items()):
            raise AssetError("این درخواست قبلاً با اطلاعات دیگه ثبت شده؛ فرم رو دوباره باز کنین.")
        self.snapshot()
        return self.view(row)

    def list(self, offset):
        rows = self.db.scalars(select(Asset).where(*self.scope.entries(Asset))
                               .order_by(Asset.created_at.desc(), Asset.id.desc())
                               .offset(offset).limit(50)).all()
        count = self.db.scalar(select(func.count()).select_from(Asset).where(*self.scope.entries(Asset)))
        return {"entries": [self.view(row) for row in rows], "count": count, "offset": offset}


    def summary(self):
        value = case(
            (Asset.kind == "savings", cast(Asset.savings_amount_toman, Numeric)),
            (Asset.price_per_sqm_toman.is_not(None), Asset.area_sqm * cast(Asset.price_per_sqm_toman, Numeric)),
            else_=cast(Asset.purchase_price_toman, Numeric),
        )
        count, priced_count, total = self.db.execute(
            select(func.count(), func.count(value), func.coalesce(func.sum(value), 0))
            .select_from(Asset).where(*self.scope.entries(Asset))
        ).one()
        return {"total_toman": format(total, "f"), "count": count,
                "unpriced_count": count - priced_count, "valuation_basis": "recorded_purchase_prices"}


    def rates(self):
        rows = self.db.scalars(select(Asset).where(*self.scope.entries(Asset), Asset.kind != "savings")
                               .order_by(Asset.kind, Asset.created_at, Asset.id)).all()
        return {"entries": [{**self.view(row), "unit_price_toman": row.current_unit_price_toman}
                            for row in rows]}

    def set_rate(self, asset_id, data):
        self.begin_history()
        row = self.db.scalar(select(Asset).where(
            *self.scope.entries(Asset), Asset.id == asset_id, Asset.kind != "savings")
                             .with_for_update())
        if row is None:
            raise AssetError("این دارایی در این صندوق پیدا نشد.")
        row.current_unit_price_toman = data.unit_price_toman
        row.rate_updated_at = datetime.now(UTC) if data.unit_price_toman is not None else None
        self.db.flush()
        self.snapshot()

    def current_summary(self):
        value = case((Asset.kind == "savings", cast(Asset.savings_amount_toman, Numeric)),
                     (Asset.kind == "car", cast(Asset.current_unit_price_toman, Numeric)),
                     else_=Asset.area_sqm * cast(Asset.current_unit_price_toman, Numeric))
        count, priced_count, total = self.db.execute(
            select(func.count(), func.count(value), func.coalesce(func.sum(value), 0))
            .select_from(Asset).where(*self.scope.entries(Asset))
        ).one()
        return {"total_toman": format(total, "f"), "count": count,
                "unpriced_count": count - priced_count, "valuation_basis": "manual_unit_rates"}

    def history_holdings(self):
        rows = self.db.scalars(select(Asset).where(*self.scope.entries(Asset)).order_by(Asset.id)).all()
        holdings = []
        for row in rows:
            price = row.savings_amount_toman if row.kind == "savings" else row.current_unit_price_toman
            holdings.append({"id": str(row.id), "kind": row.kind, "label": row.model if row.kind == "car" else row.title,
                             "quantity": "1" if row.area_sqm is None else str(row.area_sqm),
                             "price": str(price) if price is not None else None})
        return holdings

    def begin_history(self):
        lock_history(self.db, "assets", self.scope)
        self.snapshot()

    def snapshot(self):
        capture(self.db, AssetSnapshot, self.scope, self.history_holdings())

    def report(self, start, end):
        return report_history(self.db, AssetSnapshot, self.scope, start, end)
