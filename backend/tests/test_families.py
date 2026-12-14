from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from uuid import UUID

import pytest
from conftest import HEADERS, seed_legacy_family
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from test_users import register

from app.families.models import Family, Invitation, Membership
from app.families.service import now


def account(app, phone):
    client = TestClient(app, headers=HEADERS)
    user = register(client, phone)
    return client, user


def create(client):
    result = client.post("/api/families", json={"name": "خانوادهٔ ما"})
    assert result.status_code == 201, result.text
    return result.json()["family"]["id"]


def invite(client, family_id, relationship="friend"):
    result = client.post(f"/api/families/{family_id}/invitations", json={"relationship": relationship})
    assert result.status_code == 201, result.text
    return result.json()


def accept(client, token):
    return client.post("/api/families/invitations/accept", json={"token": token})


def test_create_membership_and_one_owned_family(client, app):
    user = register(client)
    family_id = create(client)
    assert client.post("/api/families", json={"name": "دوم"}).status_code == 409
    data = client.get(f"/api/families/{family_id}").json()
    assert data["family"]["owner_id"] == user["id"]
    assert data["members"][0]["relationship"] is None
    assert data["members"][0]["name"] == "سعید"
    assert "phone" not in data["members"][0]
    updated = client.patch("/api/users/me", json={"first_name": "محمد رضا", "last_name": "آزمایشی"})
    assert updated.status_code == 200
    assert updated.json()["user"]["last_name"] == "آزمایشی"
    assert client.get(f"/api/families/{family_id}").json()["members"][0]["name"] == "محمد رضا"
    assert len(client.get("/api/families").json()["families"]) == 1
    with app.state.sessions() as db:
        assert db.scalar(select(Family)).owner_id == UUID(user["id"])
        assert db.scalar(select(Membership)).family_id == UUID(family_id)


@pytest.mark.parametrize("relationship", ["spouse", "child", "friend"])
def test_invite_join_and_replay(client, app, relationship):
    register(client)
    family_id = create(client)
    invitation = invite(client, family_id, relationship)
    with account(app, "09123456780")[0] as member, account(app, "09123456781")[0] as stranger:
        preview = member.post("/api/families/invitations/preview", json={"token": invitation["token"]})
        assert preview.json()["relationship"] == relationship
        assert member.get(f"/api/families/{family_id}").status_code == 404
        assert accept(member, invitation["token"]).status_code == 200
        assert accept(member, invitation["token"]).status_code == 200
        assert accept(stranger, invitation["token"]).status_code == 409
        detail = member.get(f"/api/families/{family_id}").json()
        assert len(detail["members"]) == 2
        assert detail["members"][1]["relationship"] == relationship
        assert (
            member.post(f"/api/families/{family_id}/invitations", json={"relationship": "friend"}).status_code
            == 201
        )
        assert member.get(f"/api/families/{family_id}/invitations").status_code == 200
        # An invited member can still create their own family.
        create(member)
        assert len(member.get("/api/families").json()["families"]) == 2
    with app.state.sessions() as db:
        row = db.scalar(select(Invitation))
        assert invitation["token"] != row.token_hash
        assert row.accepted_at is not None
    listing = client.get(f"/api/families/{family_id}/invitations").json()
    assert "token" not in listing["invitations"][0]
    assert "token_hash" not in listing["invitations"][0]


def test_ownership_revocation_expiry_and_validation(client, app):
    register(client)
    family_id = create(client)
    invitation = invite(client, family_id)
    with account(app, "09123456780")[0] as stranger:
        other_id = create(stranger)
        assert stranger.get(f"/api/families/{family_id}").status_code == 404
        assert (
            stranger.delete(
                f"/api/families/{family_id}/invitations/{invitation['invitation']['id']}"
            ).status_code
            == 404
        )
        assert (
            stranger.delete(
                f"/api/families/{other_id}/invitations/{invitation['invitation']['id']}"
            ).status_code
            == 404
        )
        assert (
            client.delete(
                f"/api/families/{family_id}/invitations/{invitation['invitation']['id']}"
            ).status_code
            == 200
        )
        assert accept(stranger, invitation["token"]).status_code == 410
        expired = invite(client, family_id)
        with app.state.sessions.begin() as db:
            db.execute(update(Invitation).values(expires_at=now() - timedelta(seconds=1)))
        assert accept(stranger, expired["token"]).status_code == 410
        assert accept(stranger, "a" * 43).status_code == 404
        assert accept(stranger, "short").status_code == 422
    for role in ("owner", "admin", "", "spouse OR 1=1"):
        assert (
            client.post(f"/api/families/{family_id}/invitations", json={"relationship": role}).status_code
            == 422
        )
    assert client.post("/api/families", json={"name": "   "}).status_code == 422
    assert client.post("/api/families", json={"name": "x", "owner_id": "x"}).status_code == 422


def test_owner_cannot_consume_own_invitation(client, app):
    register(client)
    family_id = create(client)
    invitation = invite(client, family_id)
    assert accept(client, invitation["token"]).status_code == 409
    with account(app, "09123456780")[0] as member:
        assert accept(member, invitation["token"]).status_code == 200


def test_concurrent_invitation_acceptance_has_one_winner(client, app):
    register(client)
    family_id = create(client)
    invitation = invite(client, family_id)
    with account(app, "09123456780")[0] as first, account(app, "09123456781")[0] as second:
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(lambda c: accept(c, invitation["token"]), [first, second]))
        assert sorted(r.status_code for r in responses) == [200, 409]
    assert len(client.get(f"/api/families/{family_id}").json()["members"]) == 2


def test_concurrent_family_creation_and_invite_throttle(client, app):
    register(client)
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(lambda _: client.post("/api/families", json={"name": "خانواده"}), range(2)))
    assert sorted(r.status_code for r in responses) == [201, 409]
    family_id = next(r.json()["family"]["id"] for r in responses if r.status_code == 201)
    for _ in range(20):
        invite(client, family_id)
    assert (
        client.post(f"/api/families/{family_id}/invitations", json={"relationship": "friend"}).status_code
        == 429
    )


def test_families_require_authentication_and_active_user(client, app):
    assert client.get("/api/families").status_code == 401
    assert client.post("/api/families", json={"name": "x"}).status_code == 401
    assert client.post("/api/families/invitations/preview", json={"token": "a" * 43}).status_code == 401
    register(client)
    family_id = create(client)
    client.post("/api/auth/logout")
    assert client.get(f"/api/families/{family_id}").status_code == 401


def test_family_schema_has_no_cross_module_foreign_keys():
    for model in (Family, Membership, Invitation):
        assert model.__table__.schema == "families"
        for fk in model.__table__.foreign_keys:
            assert fk.column.table.schema == "families"


def test_members_can_manage_invitations_without_access_tiers(client, app):
    register(client)
    family_id = create(client)
    assert "access" not in client.get(f"/api/families/{family_id}").json()["members"][0]
    invitation = invite(client, family_id)
    with account(app, "09123456780")[0] as member:
        preview = member.post("/api/families/invitations/preview", json={"token": invitation["token"]})
        assert "access" not in preview.json()
        assert accept(member, invitation["token"]).status_code == 200
        pending = invite(member, family_id)
        assert "access" not in pending["invitation"]
        path = f"/api/families/{family_id}/invitations/{pending['invitation']['id']}"
        assert member.get(f"/api/families/{family_id}/invitations").status_code == 200
        assert member.delete(path).status_code == 200
    for access in ("view", "full", "admin"):
        assert client.post(f"/api/families/{family_id}/invitations",
                           json={"relationship": "friend", "access": access}).status_code == 422


@pytest.mark.parametrize("by_spouse", [False, True])
def test_family_manager_archives_without_removing_records(client, app, by_spouse):
    from test_income import payload

    from app.families.public import is_member
    from app.income.models import IncomeEntry
    from app.wallets.models import SignupGift, Wallet

    owner = register(client)
    family_id = create(client)
    family = UUID(family_id)
    owner_id = UUID(owner["id"])
    path = f"/api/families/{family_id}"
    assert TestClient(app, headers=HEADERS).post(path + "/archive").status_code == 401
    assert client.post(path + "/income", json=payload(owner)).status_code == 201
    invitation = invite(client, family_id)
    pending = invite(client, family_id)

    with (
        account(app, "09123456780")[0] as member,
        account(app, "09123456781")[0] as stranger,
        account(app, "09123456782")[0] as spouse,
    ):
        assert accept(member, invitation["token"]).status_code == 200
        assert accept(spouse, invite(client, family_id, "spouse")["token"]).status_code == 200
        other_family = create(member)
        assert member.post(path + "/archive").status_code == 403
        assert stranger.post(path + "/archive").status_code == 404
        balance_before_archive = client.get(path + "/wallet").json()["balance_toman"]
        manager = spouse if by_spouse else client
        assert manager.post(path + "/archive").status_code == 204
        with app.state.sessions() as db:
            archived_at = db.get(Family, family).archived_at
            assert archived_at is not None

        assert client.post(path + "/archive").status_code == 204
        assert spouse.post(path + "/archive").status_code == 204
        assert spouse.get(path).status_code == 404
        assert client.get("/api/families").json()["families"] == []
        assert [row["id"] for row in member.get("/api/families").json()["families"]] == [other_family]
        for suffix in ("", "/invitations", "/income", "/wallet"):
            assert client.get(path + suffix).status_code == 404
            assert member.get(path + suffix).status_code == 404
        assert client.post(path + "/income", json=payload(owner)).status_code == 404
        assert stranger.post("/api/families/invitations/preview", json={"token": pending["token"]}).status_code == 410
        assert accept(stranger, pending["token"]).status_code == 410
        assert accept(member, invitation["token"]).status_code == 410

        replacement = create(client)
        assert replacement != family_id
        assert client.get(f"/api/families/{replacement}/wallet").json()["balance_toman"] == 0
        with app.state.sessions.begin() as db:
            assert db.get(Family, family).archived_at == archived_at
            assert db.scalar(select(IncomeEntry.family_id)) == family
            assert db.get(Wallet, family).balance_toman == balance_before_archive
            assert db.get(SignupGift, owner_id).family_id == family
            assert db.scalar(select(Membership.id).where(Membership.family_id == family,
                                                          Membership.user_id == owner_id))
            assert not is_member(db, family, owner_id)


@pytest.mark.parametrize("app", ["f2c710a9e631"], indirect=True)
def test_archive_migration_preserves_existing_families(client, app):
    from alembic import command
    from alembic.config import Config

    owner = register(client)
    family = seed_legacy_family(app, owner["id"])
    config = Config("alembic.ini")
    command.upgrade(config, "head")
    command.check(config)
    assert client.get(f"/api/families/{family}").status_code == 200
    assert client.post(f"/api/families/{family}/archive").status_code == 204
    with pytest.raises(RuntimeError, match="Resolve archived families"):
        command.downgrade(config, "f2c710a9e631")
    assert client.get("/api/families").json()["families"] == []


def test_access_migration_preserves_members_and_pending_invites(client, app):
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import text
    from test_income import payload
    from test_money_locations import location

    # This older migration predates registration gifts and financial balances.
    app.state.on_user_registered = None
    owner = register(client)
    family_id = create(client)
    first = invite(client, family_id)
    pending = invite(client, family_id)
    old_spouse = invite(client, family_id, "spouse")
    with account(app, "09123456780")[0] as member, account(app, "09123456781")[0] as newcomer:
        assert accept(member, first["token"]).status_code == 200
        config = Config("alembic.ini")
        command.downgrade(config, "45df20183290")
        with app.state.sessions.begin() as db:
            db.execute(text("UPDATE families.memberships SET access = 'view' WHERE user_id != :owner"), {"owner": UUID(owner["id"])})
            db.execute(text("UPDATE families.invitations SET access = 'view'"))
        command.upgrade(config, "head")
        command.check(config)
        assert len(member.get(f"/api/families/{family_id}").json()["members"]) == 2
        assert member.post(f"/api/families/{family_id}/income", json=payload(owner)).status_code == 201
        assert location(member, family_id).status_code == 403
        assert member.post(f"/api/families/{family_id}/invitations", json={"relationship": "spouse"}).status_code == 403
        assert accept(newcomer, old_spouse["token"]).status_code == 410
        assert accept(newcomer, pending["token"]).status_code == 200
        assert newcomer.post(f"/api/families/{family_id}/income", json=payload(owner)).status_code == 201
        assert location(newcomer, family_id).status_code == 403


def test_spouse_can_manage_accounts_categories_and_spouse_invitations(client, app):
    from test_expense_categories import category
    from test_money_locations import location

    register(client)
    family = create(client)
    with account(app, "09123456783")[0] as other, account(app, "09123456780")[0] as spouse:
        unrelated = create(other)
        assert accept(spouse, invite(client, family, "spouse")["token"]).status_code == 200
        assert invite(spouse, family, "spouse")["invitation"]["status"] == "pending"
        assert location(spouse, unrelated).status_code == 404
        account_response = location(spouse, family)
        assert account_response.status_code == 201
        path = f"/api/families/{family}/money-locations/{account_response.json()['location']['id']}"
        assert spouse.patch(path, json={"name": "پول نقد"}).status_code == 200
        assert spouse.delete(path).status_code == 204
        category_response = category(spouse, family)
        assert category_response.status_code == 201
        path = f"/api/families/{family}/expenses/categories/{category_response.json()['category']['id']}"
        assert spouse.patch(path, json={"name": "سفر", "icon": "plane"}).status_code == 200
        assert spouse.put(path + "/monthly-limit", json={"monthly_limit_toman": 2000}).status_code == 200
        assert spouse.delete(path).status_code == 204
