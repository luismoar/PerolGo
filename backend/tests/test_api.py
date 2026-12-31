import os
import tempfile

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine

os.environ["PEROLGO_SEED"] = "0"

from app.anti_abuse import (  # noqa: E402
    code_guard,
    event_creation_guard,
    is_blocked_spa_path,
    lookup_guard,
    mutation_guard,
)
from app.database import get_session  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture()
def client():
    event_creation_guard.reset()
    mutation_guard.reset()
    lookup_guard.reset()
    code_guard.reset()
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


def _code_headers(event: dict) -> dict[str, str]:
    return {"X-Event-Code": event["share_code"]}


def test_health(client: TestClient):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"
    assert res.headers["x-content-type-options"] == "nosniff"
    assert res.headers["x-frame-options"] == "DENY"
    assert res.headers["referrer-policy"] == "strict-origin-when-cross-origin"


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
    hdrs = _code_headers(event)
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
        headers=hdrs,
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
        headers=hdrs,
    )
    assert item2.status_code == 201
    item2_id = item2.json()["id"]

    patch_res = client.patch(
        f"/api/events/{event_id}/items/{item2_id}",
        json={"purchased": True, "amount_cents": 5000},
        headers=hdrs,
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["paid_by_id"] == by_name["Pilar"]

    # Check settlement
    settlement_res = client.get(f"/api/events/{event_id}/settlement", headers=hdrs)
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
        headers=hdrs,
    )
    assert dup_res.status_code == 409

    # Remove item
    del_item = client.delete(f"/api/events/{event_id}/items/{item2_id}", headers=hdrs)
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
    del_event = client.delete(f"/api/events/{event_id}", headers=hdrs)
    assert del_event.status_code == 204
    assert client.get(f"/api/events/{event_id}", headers=hdrs).status_code == 404


def test_bulk_purchase_splits_total_exactly(client: TestClient):
    create_res = client.post(
        "/api/events",
        json={"name": "Barbacoa", "participants": ["Juan", "Pilar", "Marta"]},
    )
    assert create_res.status_code == 201
    event = create_res.json()
    eid = event["id"]
    hdrs = _code_headers(event)
    juan_id = event["participants"][0]["id"]

    ids = []
    for title in ["Secreto ibérico", "Chorizo", "Morcilla"]:
        res = client.post(
            f"/api/events/{eid}/items",
            json={"title": title, "category": "Comida"},
            headers=hdrs,
        )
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
        headers=hdrs,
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
    settlement = client.get(f"/api/events/{eid}/settlement", headers=hdrs).json()
    assert settlement["total_cents"] == 5700
    assert settlement["average_share_cents"] == 1900

    # Unchecking one item clears its group metadata
    uncheck = client.patch(
        f"/api/events/{eid}/items/{ids[0]}",
        json={"purchased": False},
        headers=hdrs,
    )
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
    hdrs = _code_headers(event)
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
        headers=hdrs,
    )
    assert beer.status_code == 201
    assert beer.json()["split_between_ids"] == sorted([by_name["Juan"], by_name["Carlos"]])

    settlement = client.get(f"/api/events/{eid}/settlement", headers=hdrs).json()
    bal = {b["name"]: b for b in settlement["balances"]}
    assert bal["Juan"]["share_cents"] == 1000
    assert bal["Carlos"]["share_cents"] == 1000
    assert bal["Pilar"]["share_cents"] == 0
    assert bal["Marta"]["share_cents"] == 0

    # Removing Carlos cleans him from split_between_ids
    client.delete(f"/api/events/{eid}/participants/{by_name['Carlos']}", headers=hdrs)
    detail = client.get(f"/api/events/{eid}", headers=hdrs).json()
    assert detail["items"][0]["split_between_ids"] == [by_name["Juan"]]


def test_settle_and_undo_payment(client: TestClient):
    create_res = client.post(
        "/api/events",
        json={"name": "Cena", "participants": ["Juan", "Pilar"]},
    )
    event = create_res.json()
    eid = event["id"]
    hdrs = _code_headers(event)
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
        headers=hdrs,
    )

    before = client.get(f"/api/events/{eid}/settlement", headers=hdrs).json()
    assert before["total_cents"] == 4000
    assert len(before["transfers"]) == 1
    assert before["transfers"][0]["amount_cents"] == 2000

    # Pilar settles her 20€ debt to Juan
    pay_res = client.post(
        f"/api/events/{eid}/settlement/payments",
        json={"from_id": pilar_id, "to_id": juan_id, "amount_cents": 2000},
        headers=hdrs,
    )
    assert pay_res.status_code == 201
    payment_id = pay_res.json()["id"]

    after = client.get(f"/api/events/{eid}/settlement", headers=hdrs).json()
    assert after["total_cents"] == 4000
    assert after["transfers"] == []
    assert all(b["net_cents"] == 0 for b in after["balances"])
    assert len(after["payments"]) == 1

    # Undo payment restores the transfer
    del_res = client.delete(f"/api/events/{eid}/settlement/payments/{payment_id}", headers=hdrs)
    assert del_res.status_code == 204
    reverted = client.get(f"/api/events/{eid}/settlement", headers=hdrs).json()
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

    # Spoofing leftmost X-Forwarded-For entry cannot bypass the proxy IP limit
    spoofed = client.post(
        "/api/events",
        json={"name": "Evento spoof", "participants": []},
        headers={"Origin": "https://perolgo.cloud.run", "X-Forwarded-For": "198.51.100.1, 203.0.113.10"},
    )
    assert spoofed.status_code == 429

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
    hdrs = _code_headers(ev)
    luis_id, clara_id = ev["participants"][0]["id"], ev["participants"][1]["id"]

    i1 = client.post(f"/api/events/{eid}/items", json={"title": "Cerveza"}, headers=hdrs).json()["id"]
    i2 = client.post(f"/api/events/{eid}/items", json={"title": "Vino"}, headers=hdrs).json()["id"]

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
        headers=hdrs,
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
        headers=hdrs,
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
    hdrs = _code_headers(ev)
    juan_id = ev["participants"][0]["id"]

    # Default item_type is 'buy'
    buy_item = client.post(
        f"/api/events/{eid}/items",
        json={"title": "Pan", "assigned_to_id": juan_id},
        headers=hdrs,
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
        headers=hdrs,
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
        headers=hdrs,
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
        headers=hdrs,
    )
    assert bulk_rejected.status_code == 400

    # Settlement ignores bring items
    settlement = client.get(f"/api/events/{eid}/settlement", headers=hdrs).json()
    assert settlement["total_cents"] == 0
    assert settlement["transfers"] == []

    # Converting a purchased buy item to bring clears its price and payer
    bought = client.patch(
        f"/api/events/{eid}/items/{buy_item.json()['id']}",
        json={"purchased": True, "paid_by_id": juan_id, "amount_cents": 500},
        headers=hdrs,
    )
    assert bought.status_code == 200
    assert bought.json()["amount_cents"] == 500

    converted = client.patch(
        f"/api/events/{eid}/items/{buy_item.json()['id']}",
        json={"item_type": "bring"},
        headers=hdrs,
    )
    assert converted.status_code == 200
    assert converted.json()["item_type"] == "bring"
    assert converted.json()["paid_by_id"] is None
    assert converted.json()["amount_cents"] == 0


def test_event_requires_matching_share_code(client: TestClient):
    ev = client.post(
        "/api/events",
        json={"name": "Privado", "participants": ["Ana"]},
    ).json()
    eid = ev["id"]

    # Missing header -> 403
    assert client.get(f"/api/events/{eid}").status_code == 403
    assert client.patch(f"/api/events/{eid}", json={"name": "Hack"}).status_code == 403
    assert client.delete(f"/api/events/{eid}").status_code == 403
    assert client.get(f"/api/events/{eid}/settlement").status_code == 403

    # Wrong code -> 404 (does not leak existence)
    wrong = {"X-Event-Code": "WRONG123"}
    assert client.get(f"/api/events/{eid}", headers=wrong).status_code == 404
    assert client.delete(f"/api/events/{eid}", headers=wrong).status_code == 404

    # Case-insensitive matching code succeeds
    lower = {"X-Event-Code": ev["share_code"].lower()}
    assert client.get(f"/api/events/{eid}", headers=lower).status_code == 200


def test_amount_cents_upper_bound_and_blocked_spa_paths(client: TestClient):
    ev = client.post(
        "/api/events",
        json={"name": "Limites", "participants": ["Ana"]},
    ).json()
    eid = ev["id"]
    hdrs = _code_headers(ev)

    too_big = client.post(
        f"/api/events/{eid}/items",
        json={"title": "Yate", "amount_cents": 100_000_000},
        headers=hdrs,
    )
    assert too_big.status_code == 422

    assert is_blocked_spa_path(".env") is True
    assert is_blocked_spa_path("aws/.env") is True
    assert is_blocked_spa_path(".git/config") is True
    assert is_blocked_spa_path("wp-login.php") is True
    assert is_blocked_spa_path("") is False
    assert is_blocked_spa_path("manifest.webmanifest") is False

