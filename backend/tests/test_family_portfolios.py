from datetime import datetime
from decimal import Decimal
from uuid import uuid4
from zoneinfo import ZoneInfo

from alembic import command
from alembic.config import Config
from sqlalchemy import text
from test_families import accept, account, create, invite
from test_users import register


def register_portfolio(client):
    register(client)
    family = create(client)
    client.params = {"family_id": family}
    return family


def portfolio_account(app, phone):
    client, user = account(app, phone)
    client.params = {"family_id": create(client)}
    return client, user


def seed_legacy_portfolio(app, user_id, *, savings=True, amount=300, rate=100):
    with app.state.sessions.begin() as db:
        asset = {"id": uuid4(), "user": user_id, "request": uuid4(), "amount": amount}
        if savings:
            db.execute(text("""
                INSERT INTO assets.entries (id, user_id, request_id, created_at, kind, title, savings_amount_toman)
                VALUES (:id, :user, :request, now(), 'savings', 'پس‌انداز', :amount)
            """), asset)
        else:
            db.execute(text("""
                INSERT INTO assets.entries (id, user_id, request_id, created_at, kind, title, location,
                                            area_sqm, current_unit_price_toman)
                VALUES (:id, :user, :request, now(), 'land', 'زمین', 'تهران', 100.25, 200)
            """), asset)
        db.execute(text("""
            INSERT INTO investments.entries (id, user_id, request_id, created_at, kind, grams)
            VALUES (:id, :user, :request, now(), 'gold', 2.125)
        """), {**asset, "id": uuid4(), "request": uuid4()})
        db.execute(text("""
            INSERT INTO investments.rates (user_id, kind, symbol, unit_price_toman, updated_at)
            VALUES (:user, 'gold', '', :rate, now())
        """), {"user": user_id, "rate": rate})


def save(client, module, family, **fields):
    payload = {}
    if module == "investments":
        payload = {"kind": "gold", "grams": "2"}
    elif fields.get("kind", "savings") == "savings":
        payload = {"kind": "savings", "title": "پس‌انداز", "savings_amount_toman": 300}
    params = {"family_id": family}
    response = client.post(f"/api/{module}", params=params, json={
        **payload, "request_id": str(uuid4()), **fields,
    })
    assert response.status_code == 201, response.text
    return response.json()["entry"]["id"]


def test_family_portfolio_access_and_valuation(client, app):
    register(client)
    family = create(client)
    with (
        account(app, "09123456780")[0] as spouse,
        account(app, "09123456781")[0] as friend,
        account(app, "09123456782")[0] as outsider,
    ):
        assert accept(spouse, invite(client, family, "spouse")["token"]).status_code == 200
        assert accept(friend, invite(client, family, "friend")["token"]).status_code == 200
        params = {"family_id": family}
        for kind in ("assets", "investments"):
            assert client.get(f"/api/{kind}").status_code == 422
        shared_asset = save(spouse, "assets", family, kind="land", title="زمین", location="تهران", area_sqm="10")
        shared_savings = save(client, "assets", family)
        shared_gold = save(client, "investments", family)
        assert client.put(f"/api/assets/rates/{shared_asset}", params=params,
                          json={"unit_price_toman": 100}).status_code == 200
        assert spouse.put("/api/investments/rates", params=params,
                          json={"kind": "gold", "unit_price_toman": 200}).status_code == 200
        today = datetime.now(ZoneInfo("Asia/Tehran")).date().isoformat()
        for kind, ids, total in (("assets", {shared_asset, shared_savings}, 1300),
                                 ("investments", {shared_gold}, 400)):
            path = f"/api/{kind}"
            for manager in (client, spouse):
                result = manager.get(path, params=params).json()
                assert {entry["id"] for entry in result["entries"]} == ids
                assert Decimal(manager.get(path + "/current-summary", params=params).json()["total_toman"]) == total
                report = manager.get(path + "/report", params={**params, "start": today, "end": today})
                assert Decimal(report.json()["total_toman"]) == total
            for suffix in ("", "/summary", "/rates", "/current-summary", "/report"):
                query = {**params, "start": today, "end": today}
                assert friend.get(path + suffix, params=query).status_code == 403
                assert outsider.get(path + suffix, params=query).status_code == 404
        assert friend.post("/api/assets", params=params, json={
            "kind": "savings", "title": "ثبت", "savings_amount_toman": 10, "request_id": str(uuid4()),
        }).status_code == 403
        other_family = create(outsider)
        outside_asset = save(outsider, "assets", other_family, kind="land", title="زمین", location="تهران", area_sqm="10")
        assert spouse.put(f"/api/assets/rates/{outside_asset}", params=params,
                          json={"unit_price_toman": 20}).status_code == 409
        assert client.post(f"/api/families/{family}/archive").status_code == 204
        assert spouse.get("/api/investments", params=params).status_code == 404


def test_migration_uses_first_membership_and_assigns_unjoined_accounts_later(client, app):
    first_owner = register(client)
    first = create(client)
    with (
        account(app, "09123456780")[0] as spouse,
        account(app, "09123456781")[0] as friend,
        account(app, "09123456782")[0] as other_owner,
        account(app, "09123456783")[0] as pending,
    ):
        assert accept(friend, invite(client, first, "friend")["token"]).status_code == 200
        assert accept(spouse, invite(client, first, "spouse")["token"]).status_code == 200
        later_owned = create(friend)
        other = create(other_owner)
        assert accept(spouse, invite(other_owner, other, "spouse")["token"]).status_code == 200

        config = Config("alembic.ini")
        command.downgrade(config, "91d267bc45e0")
        seed_legacy_portfolio(app, first_owner["id"], amount=100, rate=100)
        for member, amount, rate in ((spouse, 200, 200), (friend, 400, 300), (pending, 800, 400)):
            user_id = member.get("/api/users/me").json()["user"]["id"]
            seed_legacy_portfolio(app, user_id, amount=amount, rate=rate)
        command.upgrade(config, "head")
        command.check(config)
        for member in (client, spouse):
            for kind, total in (("assets", 700), ("investments", "1912.5")):
                data = member.get(f"/api/{kind}/current-summary", params={"family_id": first}).json()
                assert Decimal(data["total_toman"]) == Decimal(total)
        assert other_owner.get("/api/assets", params={"family_id": other}).json()["count"] == 0
        assert friend.get("/api/assets", params={"family_id": later_owned}).json()["count"] == 0
        assert friend.get("/api/assets", params={"family_id": first}).status_code == 403
        assert pending.get("/api/assets").status_code == 422
        today = datetime.now(ZoneInfo("Asia/Tehran")).date().isoformat()
        report = spouse.get("/api/assets/report", params={"family_id": first, "start": today, "end": today})
        assert Decimal(report.json()["total_toman"]) == 700

        assert accept(pending, invite(other_owner, other)["token"]).status_code == 200
        for kind, total in (("assets", 800), ("investments", 850)):
            result = other_owner.get(f"/api/{kind}/current-summary", params={"family_id": other})
            assert Decimal(result.json()["total_toman"]) == total
