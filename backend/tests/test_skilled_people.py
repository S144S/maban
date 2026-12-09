from uuid import uuid4

from test_families import accept, account, create, invite
from test_users import register


def payload(**changes):
    return {
        "name": "علي كريمي", "specialty": "لوله‌کش", "phone": "۰۲۱-۲۲۳۳ ۴۴۵۵",
        "note": " تعمیر نشتی آشپزخونه ", "request_id": str(uuid4()), **changes,
    }


def test_family_managers_share_contacts_and_other_members_cannot_access(client, app):
    register(client)
    family = create(client)
    path = f"/api/families/{family}/skilled-people"
    with (
        account(app, "09123456780")[0] as spouse,
        account(app, "09123456781")[0] as friend,
        account(app, "09123456782")[0] as other,
    ):
        assert accept(spouse, invite(client, family, "spouse")["token"]).status_code == 200
        assert accept(friend, invite(client, family)["token"]).status_code == 200
        other_family = create(other)
        other_path = f"/api/families/{other_family}/skilled-people"
        data = payload()
        response = client.post(path, json=data)
        assert response.status_code == 201, response.text
        contact = response.json()["contact"]
        assert contact["phone"] == "02122334455"
        assert contact["note"] == "تعمیر نشتی آشپزخونه"
        assert client.post(path, json=data).json()["contact"] == contact
        assert client.post(path, json={**data, "specialty": "نجار"}).status_code == 409
        for query in ("علی کریمی", "لوله‌کش", "۰۲۱-۲۲۳۳", "آشپزخونه"):
            assert spouse.get(path, params={"q": query}).json()["contacts"] == [contact]
        assert spouse.get(path, params={"q": "%"}).json()["contacts"] == []
        assert friend.get(path).status_code == 403
        assert friend.post(path, json=payload()).status_code == 403
        assert other.get(path).status_code == 404
        assert other.get(other_path).json()["contacts"] == []

        edit = {key: value for key, value in data.items() if key != "request_id"}
        edit.update(phone="+۹۸ ۹۱۲ ۳۴۵ ۶۷۸۹", version=1)
        contact_path = f"{path}/{contact['id']}"
        assert friend.put(contact_path, json=edit).status_code == 403
        assert other.put(f"{other_path}/{contact['id']}", json=edit).status_code == 404
        updated = spouse.put(contact_path, json=edit)
        assert updated.status_code == 200, updated.text
        assert updated.json()["contact"]["phone"] == "+989123456789"
        assert client.delete(contact_path, params={"version": 1}).status_code == 409
        assert spouse.put(contact_path, json=edit).status_code == 409
        assert client.delete(contact_path, params={"version": 2}).status_code == 204
        assert client.delete(contact_path, params={"version": 2}).status_code == 204
        assert spouse.get(path).json()["contacts"] == []
        assert client.post(f"/api/families/{family}/archive").status_code == 204
        assert spouse.get(path).status_code == 404


def test_contact_input_validation_and_pagination(client):
    register(client)
    path = f"/api/families/{create(client)}/skilled-people"
    for patch in ({"phone": "abcd"}, {"phone": "021"}, {"name": "  "}, {"specialty": ""}, {"note": "x" * 501}):
        assert client.post(path, json=payload(**patch)).status_code == 422
    for index in range(26):
        response = client.post(path, json=payload(name=f"آدم {index:02}", note=None))
        assert response.status_code == 201
    first = client.get(path).json()
    assert len(first["contacts"]) == 25
    assert first["previous_offset"] is None
    second = client.get(path, params={"offset": first["next_offset"]}).json()
    assert [row["name"] for row in second["contacts"]] == ["آدم 25"]
    assert second["next_offset"] is None
    assert second["previous_offset"] == 0
