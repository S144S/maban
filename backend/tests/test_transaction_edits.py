from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from conftest import HEADERS
from fastapi.testclient import TestClient
from test_expenses import payload as expense_payload
from test_families import accept, account, create, invite
from test_income import payload as income_payload
from test_users import register


@pytest.mark.parametrize(("kind", "payload"), [("income", income_payload), ("expenses", expense_payload)])
def test_transaction_permissions_totals_and_retries(client, app, kind, payload):
    register(client)
    family = create(client)
    base = f"/api/families/{family}/{kind}"
    today = datetime.now(ZoneInfo("Asia/Tehran")).date()
    with (
        account(app, "09123456780")[0] as member,
        account(app, "09123456781")[0] as other,
        account(app, "09123456782")[0] as spouse,
    ):
        assert accept(member, invite(client, family)["token"]).status_code == 200
        assert accept(other, invite(client, family)["token"]).status_code == 200
        assert accept(spouse, invite(client, family, "spouse")["token"]).status_code == 200
        creator = member.get("/api/users/me").json()["user"]
        original = payload(creator, amount_toman=500)
        response = member.post(base, json=original)
        assert response.status_code == 201
        entry = response.json()["entry"]
        report_url = f"{base}/report?start={today - timedelta(days=1)}&end={today}"
        assert member.get(report_url).json()["entries"][0]["created_by"] == creator["id"]
        path = f"{base}/{entry['id']}"
        edit = {key: value for key, value in original.items() if key != "request_id"}
        edit.update(amount_toman=750, description="اصلاح", version=1)
        assert other.put(path, json=edit).status_code == 403
        assert other.delete(path + "?version=1").status_code == 403
        assert member.put(path, json=edit).status_code == 200
        assert client.put(path, json=edit).status_code == 409
        assert client.delete(path + "?version=1").status_code == 409
        assert member.post(base, json=original).status_code == 409
        report = client.get(report_url).json()
        assert report["total_toman"] == "750"
        assert report["groups"][0]["total_toman"] == "750"
        assert report["daily"][0]["total_toman"] == "750"
        assert report["entries"][0]["version"] == 2
        assert spouse.put(path, json={**edit, "version": 2}).status_code == 200
        assert spouse.delete(path + "?version=3").status_code == 204
        assert client.delete(path + "?version=3").status_code == 204
        assert member.post(base, json=original).status_code == 409
        result = client.get(base).json()
        assert result["total_toman"] == "0" and result["count"] == 0 and result["entries"] == []
        report = client.get(report_url).json()
        assert report["total_toman"] == "0" and report["daily"] == report["groups"] == report["entries"] == []


def test_expense_edits_use_version_and_move_between_report_dates(client, app):
    user = register(client)
    family = create(client)
    base = f"/api/families/{family}/expenses"
    original = expense_payload(user, occurred_at="2026-10-02T12:00:00+03:30")
    entry_id = client.post(base, json=original).json()["entry"]["id"]
    data = {key: value for key, value in original.items() if key != "request_id"}
    data.update(occurred_at="2026-10-03T12:00:00+03:30", version=1)
    cookies = dict(client.cookies)

    def edit(amount):
        with TestClient(app, headers=HEADERS, cookies=cookies) as editor:
            return editor.put(f"{base}/{entry_id}", json={**data, "amount_toman": amount}).status_code

    with ThreadPoolExecutor(max_workers=2) as workers:
        assert sorted(workers.map(edit, [600, 700])) == [200, 409]
    assert client.get(f"{base}/report?start=2026-10-02&end=2026-10-02").json()["count"] == 0
    assert client.get(f"{base}/report?start=2026-10-03&end=2026-10-03").json()["count"] == 1


def test_deleted_shopping_expense_keeps_checkout_link(client):
    register(client)
    family = create(client)
    shopping = f"/api/families/{family}/shopping"
    expenses = f"/api/families/{family}/expenses"
    item = client.post(shopping, json={"name": "نان", "request_id": str(uuid4())}).json()["item"]
    path = f"{shopping}/{item['id']}/status"
    cost = {"purchased": True, "version": 1, "amount_toman": 150000}
    receipt = client.put(path, json=cost).json()["item"]["expense_id"]
    assert client.delete(f"{expenses}/{receipt}?version=1").status_code == 204
    assert client.put(path, json={"purchased": False, "version": 2}).status_code == 200
    assert client.put(path, json={**cost, "version": 3}).status_code == 409
    purchased = client.put(path, json={"purchased": True, "version": 3}).json()["item"]
    assert purchased["expense_id"] == receipt
    assert client.get(expenses).json()["total_toman"] == "0"
