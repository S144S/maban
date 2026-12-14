import hashlib
import secrets
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.families.models import Family, Invitation, Membership


class FamilyError(Exception):
    def __init__(self, message: str, status: int = 400):
        self.message, self.status = message, status


def now():
    return datetime.now(UTC)


def lock(db: Session, key: str):
    number = int.from_bytes(hashlib.sha256(("families:" + key).encode()).digest()[:8], signed=True)
    db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": number})


def token_digest(token: str):
    return hashlib.sha256(token.encode()).hexdigest()


def active_family_exists(db: Session, family_id: UUID) -> bool:
    return db.scalar(select(Family.id).where(Family.id == family_id, Family.archived_at.is_(None))) is not None


def find_member_family(db, family_id, user_id, *, include_archived=False):
    query = select(Family).join(Membership).where(Family.id == family_id, Membership.user_id == user_id)
    if not include_archived:
        query = query.where(Family.archived_at.is_(None))
    # Let work authorized for an active family finish before archiving it.
    return db.scalar(query.with_for_update(read=not include_archived, of=Family))


class Families:
    def __init__(self, db: Session, *,
                 on_member_joined: Callable[[Session, UUID, UUID], None] | None = None):
        self.db = db
        self.on_member_joined = on_member_joined

    def create(self, user_id: UUID, name: str):
        lock(self.db, "member:" + str(user_id))
        if self.db.scalar(select(Family.id).where(Family.owner_id == user_id, Family.archived_at.is_(None))):
            raise FamilyError("شما قبلاً خانواده ساختین؛ همون خانواده رو مدیریت کنین.", 409)
        self.check_membership_limit(user_id)
        family = Family(owner_id=user_id, name=name, created_at=now())
        self.db.add(family)
        self.db.flush()
        self.db.add(
            Membership(
                family_id=family.id, user_id=user_id, relationship=None, joined_at=now()
            )
        )
        self.db.flush()
        if self.on_member_joined:
            self.on_member_joined(self.db, user_id, family.id)
        return self.summary(family)

    def check_membership_limit(self, user_id):
        count = self.db.scalar(
            select(func.count()).select_from(Membership).join(Family)
            .where(Membership.user_id == user_id, Family.archived_at.is_(None))
        )
        if count >= 20:
            raise FamilyError("به سقف عضویت در خانواده‌ها رسیدین.", 409)

    def summary(self, family):
        return {
            "id": str(family.id),
            "name": family.name,
            "owner_id": str(family.owner_id),
            "created_at": family.created_at.isoformat(),
        }

    def list(self, user_id):
        rows = self.db.scalars(
            select(Family)
            .join(Membership)
            .where(Membership.user_id == user_id, Family.archived_at.is_(None))
            .order_by(Family.created_at, Family.id)
        )
        return [self.summary(row) for row in rows]

    def require_member(self, family_id, user_id, *, include_archived=False):
        family = find_member_family(self.db, family_id, user_id, include_archived=include_archived)
        if family is None:
            raise FamilyError("خانواده پیدا نشد یا بهش دسترسی ندارین.", 404)
        return family

    def require_manager(self, family_id, user_id, *, include_archived=False):
        family = self.require_member(family_id, user_id, include_archived=include_archived)
        if family.owner_id != user_id:
            relationship = self.db.scalar(select(Membership.relationship).where(
                Membership.family_id == family_id, Membership.user_id == user_id,
            ))
            if relationship != "spouse":
                raise FamilyError("مدیریت خانواده برای سازنده و همسره.", 403)
        return family

    def archive(self, family_id, user_id):
        lock(self.db, "family:" + str(family_id))
        family = self.require_manager(family_id, user_id, include_archived=True)
        if family.archived_at is None:
            family.archived_at = now()

    def detail(self, family_id, user_id):
        family = self.require_member(family_id, user_id)
        members = self.db.scalars(
            select(Membership)
            .where(Membership.family_id == family_id)
            .order_by(Membership.joined_at, Membership.id)
        ).all()
        return self.summary(family), [
            {
                "user_id": str(m.user_id),
                "relationship": m.relationship,
                "joined_at": m.joined_at.isoformat(),
            }
            for m in members
        ]

    def invitation_view(self, invite):
        status = (
            "accepted"
            if invite.accepted_at
            else "revoked"
            if invite.revoked_at or self.needs_spouse_reissue(invite)
            else "expired"
            if invite.expires_at <= now()
            else "pending"
        )
        return {
            "id": str(invite.id),
            "relationship": invite.relationship,
            "status": status,
            "expires_at": invite.expires_at.isoformat(),
        }

    @staticmethod
    def needs_spouse_reissue(invite):
        return invite.relationship == "spouse" and invite.accepted_at is None and not invite.manager_authorized

    def invite(self, family_id, user_id, relationship):
        lock(self.db, "family:" + str(family_id))
        if relationship == "spouse":
            self.require_manager(family_id, user_id)
        else:
            self.require_member(family_id, user_id)
        recent = self.db.scalar(
            select(func.count())
            .select_from(Invitation)
            .where(Invitation.family_id == family_id, Invitation.created_at > now() - timedelta(hours=1))
        )
        if recent >= 20:
            raise FamilyError("تعداد دعوت‌ها زیاده؛ یک ساعت بعد دوباره امتحان کنین.", 429)
        count = self.db.scalar(
            select(func.count()).select_from(Membership).where(Membership.family_id == family_id)
        )
        if count >= 100:
            raise FamilyError("ظرفیت این خانواده تکمیل شده.", 409)
        token = secrets.token_urlsafe(32)
        invite = Invitation(
            family_id=family_id,
            token_hash=token_digest(token),
            relationship=relationship,
            manager_authorized=relationship == "spouse",
            created_at=now(),
            expires_at=now() + timedelta(days=7),
        )
        self.db.add(invite)
        self.db.flush()
        return {"invitation": self.invitation_view(invite), "token": token}

    def invitations(self, family_id, user_id):
        self.require_member(family_id, user_id)
        rows = self.db.scalars(
            select(Invitation)
            .where(Invitation.family_id == family_id)
            .order_by(Invitation.created_at.desc())
            .limit(100)
        )
        return [self.invitation_view(row) for row in rows]

    def revoke(self, family_id, invite_id, user_id):
        lock(self.db, "family:" + str(family_id))
        self.require_member(family_id, user_id)
        invite = self.db.get(Invitation, invite_id)
        if not invite or invite.family_id != family_id:
            raise FamilyError("دعوت پیدا نشد.", 404)
        if invite.accepted_at:
            raise FamilyError("این دعوت قبلاً پذیرفته شده.", 409)
        invite.revoked_at = now()

    def resolve(self, token):
        invite = self.db.scalar(select(Invitation).where(Invitation.token_hash == token_digest(token)))
        if not invite:
            raise FamilyError("لینک دعوت معتبر نیست.", 404)
        lock(self.db, "family:" + str(invite.family_id))
        self.db.refresh(invite)
        if self.db.get(Family, invite.family_id).archived_at is not None:
            raise FamilyError("این خانواده بایگانی شده و لینک دعوت دیگه قابل استفاده نیست.", 410)
        if self.needs_spouse_reissue(invite):
            raise FamilyError("این لینک دعوت همسر معتبر نیست. از سازنده یا همسر لینک تازه بگیرین.", 410)
        if invite.revoked_at or invite.expires_at <= now():
            raise FamilyError("این دعوت لغو شده یا اعتبارش تموم شده؛ از سازنده لینک تازه بگیرین.", 410)
        return invite

    def preview(self, token, user_id):
        invite = self.resolve(token)
        if invite.accepted_at and invite.accepted_by != user_id:
            raise FamilyError("این دعوت قبلاً استفاده شده.", 409)
        family = self.db.get(Family, invite.family_id)
        return {
            "family": self.summary(family),
            "relationship": invite.relationship,
            "expires_at": invite.expires_at.isoformat(),
            "accepted": invite.accepted_by == user_id,
        }

    def accept(self, token, user_id):
        # Always lock member before family, also used by creation.
        lock(self.db, "member:" + str(user_id))
        invite = self.resolve(token)
        if invite.accepted_at:
            if invite.accepted_by == user_id:
                return {"family_id": str(invite.family_id)}
            raise FamilyError("این دعوت قبلاً استفاده شده.", 409)
        if self.db.scalar(
            select(Membership.id).where(
                Membership.family_id == invite.family_id, Membership.user_id == user_id
            )
        ):
            raise FamilyError("شما از قبل عضو این خانواده هستین.", 409)
        self.check_membership_limit(user_id)
        count = self.db.scalar(
            select(func.count()).select_from(Membership).where(Membership.family_id == invite.family_id)
        )
        if count >= 100:
            raise FamilyError("ظرفیت این خانواده تکمیل شده.", 409)
        self.db.add(
            Membership(
                family_id=invite.family_id,
                user_id=user_id,
                relationship=invite.relationship,
                joined_at=now(),
            )
        )
        invite.accepted_at, invite.accepted_by = now(), user_id
        self.db.flush()
        if self.on_member_joined:
            self.on_member_joined(self.db, user_id, invite.family_id)
        return {"family_id": str(invite.family_id)}
