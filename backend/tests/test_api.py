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

    # Check event summary reflects removal
    events_res = client.get("/api/events")
    assert events_res.status_code == 200
    assert events_res.json()[0]["total_cents"] == 10000

    # Delete event
    del_event = client.delete(f"/api/events/{event_id}")
    assert del_event.status_code == 204
    assert client.get(f"/api/events/{event_id}").status_code == 404
