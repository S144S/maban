"""Family shopping projection for an authorized report."""

from sqlalchemy import and_, case, or_, select

from .models import ShoppingItem, ShoppingList


def analysis_items(db, family_id, start, end, limit):
    item, shopping_list = ShoppingItem, ShoppingList
    return (
        db.execute(
            select(
                shopping_list.name.label("shopping_list"),
                item.name,
                item.quantity,
                item.note,
                item.created_at,
                case((item.purchased_at < end, item.purchased_at)).label("purchased_at"),
            )
            .join(
                shopping_list,
                and_(item.list_id == shopping_list.id, item.family_id == shopping_list.family_id),
            )
            .where(
                item.family_id == family_id,
                item.deleted_at.is_(None),
                item.created_at < end,
                or_(item.created_at >= start, item.purchased_at.is_(None), item.purchased_at >= start),
            )
            .order_by(item.created_at, item.id)
            .limit(limit)
        )
        .mappings()
        .all()
    )


def analysis_lists(db, family_id, start, end, limit):
    row = ShoppingList
    return (
        db.execute(
            select(row.name, row.created_at)
            .where(
                row.family_id == family_id,
                row.created_at >= start,
                row.created_at < end,
            )
            .order_by(row.created_at, row.id)
            .limit(limit)
        )
        .mappings()
        .all()
    )
