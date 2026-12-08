"""Wallet contracts for application composition and workers; share callers' transactions."""

from sqlalchemy import select

from app.wallets.models import Entry
from app.wallets.pricing import message_price
from app.wallets.service import claim_signup_gift, register_signup_gift, reserve_sms, settle_sms, sms_reserved

__all__ = ["claim_signup_gift", "message_price", "register_signup_gift", "reserve_sms", "settle_sms", "sms_reserved"]


def analysis_ledger(db, family_id, start, end, limit):
    return db.execute(select(
        Entry.kind, Entry.amount_toman, Entry.balance_after.label("balance_after_toman"), Entry.created_at,
    ).where(
        Entry.family_id == family_id, Entry.created_at >= start, Entry.created_at < end,
    ).order_by(Entry.created_at, Entry.id).limit(limit)).mappings().all()


def analysis_balance(db, family_id, end):
    return db.scalar(select(Entry.balance_after).where(
        Entry.family_id == family_id, Entry.created_at < end,
    ).order_by(Entry.created_at.desc(), Entry.id.desc()).limit(1)) or 0
