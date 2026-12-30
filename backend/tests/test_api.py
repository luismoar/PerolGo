import os
import tempfile

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine

os.environ["PEROLGO_SEED"] = "0"

from app.database import get_session  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture()
def client():
    with tempfile.NamedTemporaryFile(suffix=".db") as tmp:
        test_engine = create_engine(f"sqlite:///{tmp.name}", connect_args={"check_same_thread": False})
        SQLModel.metadata.create_all(test_engine)

        def override_get_session():
            with Session(test_engine) as session:
                yield session

        app.dependency_overrides[get_session] = override_get_session
        with TestClient(app) as test_client:
            yield test_client
        app.dependency_overrides.clear()


def test_health(client: TestClient):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_full_event_list_and_settlement_flow(client: TestClient):
    # Create event with 7 participants
    create_res = client.post(
        "/api/events",
        json={
            "name": "Barbacoa del sábado",
            "description": "En casa de Juan",
            "participants": ["Juan", "Pilar", "Marta", "Carlos", "Lucía", "Diego", "Sofía"],
        },
    )
    assert create_res.status_code == 201
    event = create_res.json()
    event_id = event["id"]
    assert len(event["participants"]) == 7

    by_name = {p["name"]: p["id"] for p in event["participants"]}

    # Add purchased item (Juan - 100€)
    item1 = client.post(
        f"/api/events/{event_id}/items",
        json={
            "title": "Carne",
            "category": "Comida",
            "quantity": "4 kg",
            "assigned_to_id": by_name["Juan"],
            "purchased": True,
            "paid_by_id": by_name["Juan"],
            "amount_cents": 10000,
        },
    )
    assert item1.status_code == 201

    # Add pending item assigned to Pilar, then mark purchased with 50€
    item2 = client.post(
        f"/api/events/{event_id}/items",
        json={
            "title": "Refrescos",
            "category": "Bebida",
            "assigned_to_id": by_name["Pilar"],
        },
    )
    assert item2.status_code == 201
    item2_id = item2.json()["id"]

    patch_res = client.patch(
        f"/api/events/{event_id}/items/{item2_id}",
        json={"purchased": True, "amount_cents": 5000},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["paid_by_id"] == by_name["Pilar"]

    # Check settlement
    settlement_res = client.get(f"/api/events/{event_id}/settlement")
    assert settlement_res.status_code == 200
    settlement = settlement_res.json()
    assert settlement["total_cents"] == 15000
    assert settlement["participant_count"] == 7
    assert len(settlement["transfers"]) == 6

    # Lookup by share code
    code_res = client.get(f"/api/events/by-code/{event['share_code']}")
    assert code_res.status_code == 200
    assert code_res.json()["id"] == event_id

    # Duplicate participant rejected
    dup_res = client.post(
        f"/api/events/{event_id}/participants",
        json={"name": "juan"},
    )
    assert dup_res.status_code == 409

    # Remove item
    del_item = client.delete(f"/api/events/{event_id}/items/{item2_id}")
    assert del_item.status_code == 204

    # Check event lookup strictly filters by share code
    events_res = client.post("/api/events/lookup", json={"codes": [event["share_code"]]})
    assert events_res.status_code == 200
    assert events_res.json()[0]["total_cents"] == 10000

    # Empty or unknown codes return no events
    assert client.post("/api/events/lookup", json={"codes": []}).json() == []
    assert client.post("/api/events/lookup", json={"codes": ["NOEXISTE"]}).json() == []

    # Public listing endpoint is closed
    assert client.get("/api/events").status_code in (404, 405)

    # Delete event
    del_event = client.delete(f"/api/events/{event_id}")
    assert del_event.status_code == 204
    assert client.get(f"/api/events/{event_id}").status_code == 404


def test_bulk_purchase_splits_total_exactly(client: TestClient):
    create_res = client.post(
        "/api/events",
        json={"name": "Barbacoa", "participants": ["Juan", "Pilar", "Marta"]},
    )
    assert create_res.status_code == 201
    event = create_res.json()
    eid = event["id"]
    juan_id = event["participants"][0]["id"]

    ids = []
    for title in ["Secreto ibérico", "Chorizo", "Morcilla"]:
        res = client.post(f"/api/events/{eid}/items", json={"title": title, "category": "Comida"})
        assert res.status_code == 201
        ids.append(res.json()["id"])

    # Carnicería total = 57.00€ (5700 cents) across 3 items
    bulk_res = client.post(
        f"/api/events/{eid}/items/bulk-purchase",
        json={
            "item_ids": ids,
            "paid_by_id": juan_id,
            "amount_cents": 5700,
            "group_label": "Carnicería",
        },
    )
    assert bulk_res.status_code == 200
    updated = bulk_res.json()
    assert len(updated) == 3
    assert sum(item["amount_cents"] for item in updated) == 5700
    assert all(item["purchased"] is True for item in updated)
    assert all(item["paid_by_id"] == juan_id for item in updated)
    assert all(item["purchase_group_label"] == "Carnicería" for item in updated)
    assert len({item["purchase_group_id"] for item in updated}) == 1

    # Settlement matches exact 57€ total (19€ each)
    settlement = client.get(f"/api/events/{eid}/settlement").json()
    assert settlement["total_cents"] == 5700
    assert settlement["average_share_cents"] == 1900

    # Unchecking one item clears its group metadata
    uncheck = client.patch(f"/api/events/{eid}/items/{ids[0]}", json={"purchased": False})
    assert uncheck.status_code == 200
    assert uncheck.json()["purchase_group_id"] is None
    assert uncheck.json()["purchase_group_label"] is None


def test_item_partial_participant_split(client: TestClient):
    create_res = client.post(
        "/api/events",
        json={"name": "Picnic", "participants": ["Juan", "Pilar", "Marta", "Carlos"]},
    )
    assert create_res.status_code == 201
    event = create_res.json()
    eid = event["id"]
    by_name = {p["name"]: p["id"] for p in event["participants"]}

    # Beer 20€ paid by Juan, split only between Juan and Carlos
    beer = client.post(
        f"/api/events/{eid}/items",
        json={
            "title": "Cerveza",
            "category": "Bebida",
            "purchased": True,
            "paid_by_id": by_name["Juan"],
            "amount_cents": 2000,
            "split_between_ids": [by_name["Juan"], by_name["Carlos"]],
        },
    )
    assert beer.status_code == 201
    assert beer.json()["split_between_ids"] == sorted([by_name["Juan"], by_name["Carlos"]])

    settlement = client.get(f"/api/events/{eid}/settlement").json()
    bal = {b["name"]: b for b in settlement["balances"]}
    assert bal["Juan"]["share_cents"] == 1000
    assert bal["Carlos"]["share_cents"] == 1000
    assert bal["Pilar"]["share_cents"] == 0
    assert bal["Marta"]["share_cents"] == 0

    # Removing Carlos cleans him from split_between_ids
    client.delete(f"/api/events/{eid}/participants/{by_name['Carlos']}")
    detail = client.get(f"/api/events/{eid}").json()
    assert detail["items"][0]["split_between_ids"] == [by_name["Juan"]]


def test_settle_and_undo_payment(client: TestClient):
    create_res = client.post(
        "/api/events",
        json={"name": "Cena", "participants": ["Juan", "Pilar"]},
    )
    event = create_res.json()
    eid = event["id"]
    juan_id, pilar_id = event["participants"][0]["id"], event["participants"][1]["id"]

    # Juan paid 40€ -> Pilar owes Juan 20€
    client.post(
        f"/api/events/{eid}/items",
        json={
            "title": "Cena",
            "purchased": True,
            "paid_by_id": juan_id,
            "amount_cents": 4000,
        },
    )

    before = client.get(f"/api/events/{eid}/settlement").json()
    assert before["total_cents"] == 4000
    assert len(before["transfers"]) == 1
    assert before["transfers"][0]["amount_cents"] == 2000

    # Pilar settles her 20€ debt to Juan
    pay_res = client.post(
        f"/api/events/{eid}/settlement/payments",
        json={"from_id": pilar_id, "to_id": juan_id, "amount_cents": 2000},
    )
    assert pay_res.status_code == 201
    payment_id = pay_res.json()["id"]

    after = client.get(f"/api/events/{eid}/settlement").json()
    assert after["total_cents"] == 4000
    assert after["transfers"] == []
    assert all(b["net_cents"] == 0 for b in after["balances"])
    assert len(after["payments"]) == 1

    # Undo payment restores the transfer
    del_res = client.delete(f"/api/events/{eid}/settlement/payments/{payment_id}")
    assert del_res.status_code == 204
    reverted = client.get(f"/api/events/{eid}/settlement").json()
    assert len(reverted["transfers"]) == 1
    assert reverted["payments"] == []


def test_event_creation_anti_abuse_guards(client: TestClient):
    # Honeypot filled -> rejected
    hp = client.post(
        "/api/events",
        json={"name": "Spam", "participants": [], "website": "https://spam.example"},
    )
    assert hp.status_code == 400

    # Foreign browser origin -> rejected
    bad_origin = client.post(
        "/api/events",
        json={"name": "Cross origin", "participants": []},
        headers={"Origin": "https://evil.example"},
    )
    assert bad_origin.status_code == 403

    # Allowed origin works, and 6th event from same IP is rate limited
    headers = {"Origin": "https://perolgo.cloud.run", "X-Forwarded-For": "203.0.113.10"}
    for i in range(5):
        res = client.post("/api/events", json={"name": f"Evento {i}", "participants": []}, headers=headers)
        assert res.status_code == 201

    limited = client.post("/api/events", json={"name": "Evento 6", "participants": []}, headers=headers)
    assert limited.status_code == 429

    # Different IP is unaffected
    other = client.post(
        "/api/events",
        json={"name": "Otro usuario", "participants": []},
        headers={"Origin": "https://perolgo.cloud.run", "X-Forwarded-For": "203.0.113.99"},
    )
    assert other.status_code == 201


def test_bulk_purchase_partial_split_requires_per_item_amounts(client: TestClient):
    ev = client.post(
        "/api/events",
        json={"name": "Barbacoa", "participants": ["Luis", "Clara", "Pilar"]},
    ).json()
    eid = ev["id"]
    luis_id, clara_id = ev["participants"][0]["id"], ev["participants"][1]["id"]

    i1 = client.post(f"/api/events/{eid}/items", json={"title": "Cerveza"}).json()["id"]
    i2 = client.post(f"/api/events/{eid}/items", json={"title": "Vino"}).json()["id"]

    # Partial split without per-item prices -> 400
    rejected = client.post(
        f"/api/events/{eid}/items/bulk-purchase",
        json={
            "item_ids": [i1, i2],
            "paid_by_id": luis_id,
            "amount_cents": 2000,
            "group_label": "Mercadona",
            "split_between_ids": [luis_id, clara_id],
        },
    )
    assert rejected.status_code == 400

    # Partial split with per-item prices and different participants per item -> 200
    pilar_id = ev["participants"][2]["id"]
    ok = client.post(
        f"/api/events/{eid}/items/bulk-purchase",
        json={
            "item_ids": [i1, i2],
            "paid_by_id": luis_id,
            "amount_cents": 2000,
            "group_label": "Mercadona",
            "item_amounts_cents": {str(i1): 800, str(i2): 1200},
            "item_split_between_ids": {
                str(i1): [luis_id, clara_id],
                str(i2): [luis_id, pilar_id],
            },
        },
    )
    assert ok.status_code == 200
    by_id = {it["id"]: it for it in ok.json()}
    assert by_id[i1]["amount_cents"] == 800
    assert by_id[i2]["amount_cents"] == 1200
    assert by_id[i1]["purchase_group_id"] == by_id[i2]["purchase_group_id"]
    assert by_id[i1]["split_between_ids"] == [luis_id, clara_id]
    assert by_id[i2]["split_between_ids"] == [luis_id, pilar_id]


def test_bring_items_flow(client: TestClient):
    create_res = client.post(
        "/api/events",
        json={"name": "Picnic", "participants": ["Juan", "Marta"]},
        headers={"X-Forwarded-For": "203.0.113.55"},
    )
    assert create_res.status_code == 201
    ev = create_res.json()
    eid = ev["id"]
    juan_id = ev["participants"][0]["id"]

    # Default item_type is 'buy'
    buy_item = client.post(
        f"/api/events/{eid}/items",
        json={"title": "Pan", "assigned_to_id": juan_id},
    )
    assert buy_item.status_code == 201
    assert buy_item.json()["item_type"] == "buy"

    # Bring item strips any accidental money fields and never enters settlement
    bring_res = client.post(
        f"/api/events/{eid}/items",
        json={
            "title": "Tortilla de patatas casera",
            "item_type": "bring",
            "quantity": "2 grandes",
            "assigned_to_id": juan_id,
            "paid_by_id": juan_id,
            "amount_cents": 9999,
        },
    )
    assert bring_res.status_code == 201
    bring = bring_res.json()
    assert bring["item_type"] == "bring"
    assert bring["paid_by_id"] is None
    assert bring["amount_cents"] == 0
    assert bring["purchased"] is False

    # Marking bring item as done keeps paid_by_id None and amount_cents 0
    toggled = client.patch(
        f"/api/events/{eid}/items/{bring['id']}",
        json={"purchased": True},
    )
    assert toggled.status_code == 200
    assert toggled.json()["purchased"] is True
    assert toggled.json()["paid_by_id"] is None
    assert toggled.json()["amount_cents"] == 0

    # Bulk purchase rejects bring items
    bulk_rejected = client.post(
        f"/api/events/{eid}/items/bulk-purchase",
        json={
            "item_ids": [bring["id"]],
            "paid_by_id": juan_id,
            "amount_cents": 1000,
        },
    )
    assert bulk_rejected.status_code == 400

    # Settlement ignores bring items
    settlement = client.get(f"/api/events/{eid}/settlement").json()
    assert settlement["total_cents"] == 0
    assert settlement["transfers"] == []

    # Converting a purchased buy item to bring clears its price and payer
    bought = client.patch(
        f"/api/events/{eid}/items/{buy_item.json()['id']}",
        json={"purchased": True, "paid_by_id": juan_id, "amount_cents": 500},
    )
    assert bought.status_code == 200
    assert bought.json()["amount_cents"] == 500

    converted = client.patch(
        f"/api/events/{eid}/items/{buy_item.json()['id']}",
        json={"item_type": "bring"},
    )
    assert converted.status_code == 200
    assert converted.json()["item_type"] == "bring"
    assert converted.json()["paid_by_id"] is None
    assert converted.json()["amount_cents"] == 0
