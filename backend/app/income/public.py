"""Family income projection for an authorized report."""

from sqlalchemy import select

from .models import IncomeEntry


def analysis_entries(db, family_id, start, end, limit):
    row = IncomeEntry
    return (
        db.execute(
            select(
                row.created_at.label("recorded_at"),
                row.amount_toman,
                row.source,
                row.location_name,
                row.description,
            )
            .where(
                row.family_id == family_id,
                row.deleted_at.is_(None),
                row.created_at >= start,
                row.created_at < end,
            )
            .order_by(row.created_at, row.id)
            .limit(limit)
        )
        .mappings()
        .all()
    )
