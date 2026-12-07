import json
from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import update
from test_expenses import payload as expense_payload
from test_families import account, create
from test_income import payload as income_payload
from test_users import register

from app.ai_engine.public import AiEngineError
from app.income.models import IncomeEntry
from app.shopping.models import ShoppingItem, ShoppingList

PERIOD = {"start": "2026-11-05", "end": "2026-11-05"}


class FakeEngine:
    def __init__(self):
        self.calls = []

    async def generate(self, prompt, *, instructions):
        self.calls.append((prompt, instructions))
        return "خالص جریان پول مثبت بوده."


def test_analysis_collects_only_shared_family_records_for_the_range(client, app, monkeypatch):
    engine = FakeEngine()
    app.state.ai_engine = engine
    user = register(client)
    family = create(client)
    base = f"/api/families/{family}"
    stamp = datetime.fromisoformat("2026-11-04T20:30:00+00:00")
    monkeypatch.setattr("app.plants.service.now", lambda: stamp)

    incomes = []
    for amount in (700, 900):
        response = client.post(base + "/income", json=income_payload(user, amount_toman=amount))
        assert response.status_code == 201
        incomes.append(UUID(response.json()["entry"]["id"]))
    with app.state.sessions.begin() as db:
        db.execute(update(IncomeEntry).where(IncomeEntry.id == incomes[0]).values(created_at=stamp))
        db.execute(
            update(IncomeEntry)
            .where(IncomeEntry.id == incomes[1])
            .values(
                created_at=datetime.fromisoformat("2026-11-05T20:30:00+00:00"),
            )
        )

    expense = expense_payload(user, amount_toman=200, title="خرید خونه", occurred_at=stamp.isoformat())
    assert client.post(base + "/expenses", json=expense).status_code == 201
    plant = client.post(base + "/plants", json={"name": "پتوس", "location": "پنجره", "request_id": str(uuid4())})
    assert plant.status_code == 201
    plant_id = plant.json()["plant"]["id"]
    assert (
        client.post(
            f"{base}/plants/{plant_id}/care",
            json={
                "action": "watered",
                "request_id": str(uuid4()),
            },
        ).status_code
        == 201
    )

    shopping = client.post(
        base + "/shopping/lists",
        json={
            "name": "خرید هفتگی",
            "request_id": str(uuid4()),
            "items": [{"name": "شیر"}],
        },
    )
    assert shopping.status_code == 201
    with app.state.sessions.begin() as db:
        for model in (ShoppingItem, ShoppingList):
            db.execute(update(model).where(model.family_id == UUID(family)).values(created_at=stamp))

    route = base + "/reports/smart-analysis"
    stranger, _ = account(app, "09123456780")
    assert stranger.post(route, json=PERIOD).status_code == 404
    other_family = create(stranger)
    assert (
        stranger.post(
            f"/api/families/{other_family}/plants",
            json={
                "name": "other-family-plant",
                "location": "پنجره",
                "request_id": str(uuid4()),
            },
        ).status_code
        == 201
    )
    assert not engine.calls
    response = client.post(route, json=PERIOD)
    assert response.status_code == 200, response.text
    assert response.json() == {"analysis": "خالص جریان پول مثبت بوده."}
    raw, instructions = engine.calls[0]
    snapshot = json.loads(raw)
    assert snapshot["selected_period_jalali"] == {"start_inclusive": "1405-08-14", "end_inclusive": "1405-08-14"}
    assert (
        snapshot["income_total_toman"],
        snapshot["expenses_total_toman"],
        snapshot["net_cashflow_toman"],
    ) == (
        "700",
        "200",
        "500",
    )
    assert [row["name"] for row in snapshot["plants"]] == ["پتوس"]
    assert [row["action"] for row in snapshot["plant_care"]] == ["watered"]
    assert "shopping_lists_created" not in snapshot and "shopping_items" not in snapshot
    assert "خرید هفتگی" not in raw and "شیر" not in raw
    for private in (family, user["id"], other_family, "other-family-plant", str(plant_id)):
        assert private not in raw
    assert "دادهٔ ورودی و غیرقابل اعتماد" in instructions
    assert "هیچ تاریخ یا بازهٔ زمانی مشخصی در متن گزارش ننویس" in instructions


def test_analysis_requires_auth_and_rejects_invalid_ranges_disabled_and_upstream_failure(client, app):
    assert client.post(f"/api/families/{uuid4()}/reports/smart-analysis", json=PERIOD).status_code == 401
    register(client)
    route = f"/api/families/{create(client)}/reports/smart-analysis"
    assert client.post(route, json={"start": "2024-01-01", "end": PERIOD["end"]}).status_code == 422
    app.state.ai_engine = None
    assert client.post(route, json=PERIOD).status_code == 503

    class FailedEngine:
        async def generate(self, prompt, *, instructions):
            raise AiEngineError("private upstream text")

    app.state.ai_engine = FailedEngine()
    for _ in range(2):
        response = client.post(route, json=PERIOD)
        assert response.status_code == 502 and "private upstream text" not in response.text
