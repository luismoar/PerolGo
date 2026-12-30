"""Read-only public demo event ("perol de ejemplo") shared across entrypoints."""

from copy import deepcopy
from typing import Any

from fastapi import HTTPException, status

DEMO_EVENT_ID = 0
DEMO_SHARE_CODE = "EJEMPLO"
DEMO_CREATED_AT = "2026-01-15T10:00:00+00:00"
DEMO_READONLY_DETAIL = (
    "Este es un perol de ejemplo en modo solo lectura. "
    "Crea tu propio evento para añadir o modificar datos."
)

_DEMO_EVENT_TEMPLATE: dict[str, Any] = {
    "id": DEMO_EVENT_ID,
    "name": "Barbacoa en el Parque",
    "description": "Perol de ejemplo con datos ficticios para ver cómo funciona PerolGo.",
    "currency": "EUR",
    "share_code": DEMO_SHARE_CODE,
    "is_demo": True,
    "created_at": DEMO_CREATED_AT,
    "participants": [
        {"id": 1001, "event_id": DEMO_EVENT_ID, "name": "Marta", "color": "#3B6E4C", "created_at": DEMO_CREATED_AT},
        {"id": 1002, "event_id": DEMO_EVENT_ID, "name": "Juan", "color": "#C8643B", "created_at": DEMO_CREATED_AT},
        {"id": 1003, "event_id": DEMO_EVENT_ID, "name": "Pilar", "color": "#3D6B8E", "created_at": DEMO_CREATED_AT},
        {"id": 1004, "event_id": DEMO_EVENT_ID, "name": "Carlos", "color": "#B8860B", "created_at": DEMO_CREATED_AT},
        {"id": 1005, "event_id": DEMO_EVENT_ID, "name": "Lucía", "color": "#7A4E7A", "created_at": DEMO_CREATED_AT},
        {"id": 1006, "event_id": DEMO_EVENT_ID, "name": "Diego", "color": "#2F7F7F", "created_at": DEMO_CREATED_AT},
    ],
    "items": [
        {
            "id": 2001,
            "event_id": DEMO_EVENT_ID,
            "title": "Secreto y chorizo",
            "item_type": "buy",
            "category": "Comida",
            "quantity": "2,5 kg",
            "notes": "Encargado en la carnicería del barrio",
            "assigned_to_id": 1002,
            "purchased": True,
            "paid_by_id": 1002,
            "amount_cents": 3850,
            "purchase_group_id": "demo-carniceria",
            "purchase_group_label": "Carnicería",
            "split_between_ids": None,
            "created_at": DEMO_CREATED_AT,
        },
        {
            "id": 2002,
            "event_id": DEMO_EVENT_ID,
            "title": "Alitas marinadas",
            "item_type": "buy",
            "category": "Comida",
            "quantity": "1,5 kg",
            "notes": "Mismo ticket que el secreto",
            "assigned_to_id": 1002,
            "purchased": True,
            "paid_by_id": 1002,
            "amount_cents": 1950,
            "purchase_group_id": "demo-carniceria",
            "purchase_group_label": "Carnicería",
            "split_between_ids": None,
            "created_at": DEMO_CREATED_AT,
        },
        {
            "id": 2003,
            "event_id": DEMO_EVENT_ID,
            "title": "Cervezas artesanales",
            "item_type": "buy",
            "category": "Bebida",
            "quantity": "12 latas",
            "notes": "Reparto solo entre quienes beben cerveza",
            "assigned_to_id": 1001,
            "purchased": True,
            "paid_by_id": 1001,
            "amount_cents": 2400,
            "purchase_group_id": None,
            "purchase_group_label": None,
            "split_between_ids": [1001, 1002, 1004, 1006],
            "created_at": DEMO_CREATED_AT,
        },
        {
            "id": 2004,
            "event_id": DEMO_EVENT_ID,
            "title": "Refrescos y agua con gas",
            "item_type": "buy",
            "category": "Bebida",
            "quantity": "3 packs",
            "notes": "Limón, cola zero y agua",
            "assigned_to_id": 1003,
            "purchased": True,
            "paid_by_id": 1003,
            "amount_cents": 1440,
            "purchase_group_id": None,
            "purchase_group_label": None,
            "split_between_ids": None,
            "created_at": DEMO_CREATED_AT,
        },
        {
            "id": 2005,
            "event_id": DEMO_EVENT_ID,
            "title": "Hielo",
            "item_type": "buy",
            "category": "Hielo",
            "quantity": "4 bolsas",
            "notes": "En la gasolinera de camino",
            "assigned_to_id": 1004,
            "purchased": True,
            "paid_by_id": 1004,
            "amount_cents": 600,
            "purchase_group_id": None,
            "purchase_group_label": None,
            "split_between_ids": None,
            "created_at": DEMO_CREATED_AT,
        },
        {
            "id": 2006,
            "event_id": DEMO_EVENT_ID,
            "title": "Nevera portátil",
            "item_type": "bring",
            "category": "Menaje",
            "quantity": "1 grande",
            "notes": "La llevo en el maletero",
            "assigned_to_id": 1005,
            "purchased": True,
            "paid_by_id": None,
            "amount_cents": 0,
            "purchase_group_id": None,
            "purchase_group_label": None,
            "split_between_ids": None,
            "created_at": DEMO_CREATED_AT,
        },
        {
            "id": 2007,
            "event_id": DEMO_EVENT_ID,
            "title": "Altavoz Bluetooth",
            "item_type": "bring",
            "category": "Varios",
            "quantity": "1",
            "notes": "Recordar cargarlo antes de salir",
            "assigned_to_id": 1006,
            "purchased": False,
            "paid_by_id": None,
            "amount_cents": 0,
            "purchase_group_id": None,
            "purchase_group_label": None,
            "split_between_ids": None,
            "created_at": DEMO_CREATED_AT,
        },
        {
            "id": 2008,
            "event_id": DEMO_EVENT_ID,
            "title": "Pan de pueblo",
            "item_type": "buy",
            "category": "Comida",
            "quantity": "3 barras",
            "notes": "Mejor cortado en rebanadas",
            "assigned_to_id": 1001,
            "purchased": False,
            "paid_by_id": None,
            "amount_cents": 0,
            "purchase_group_id": None,
            "purchase_group_label": None,
            "split_between_ids": None,
            "created_at": DEMO_CREATED_AT,
        },
        {
            "id": 2009,
            "event_id": DEMO_EVENT_ID,
            "title": "Fruta y postre",
            "item_type": "buy",
            "category": "Comida",
            "quantity": "2 piezas",
            "notes": "Sandía y melón",
            "assigned_to_id": None,
            "purchased": False,
            "paid_by_id": None,
            "amount_cents": 0,
            "purchase_group_id": None,
            "purchase_group_label": None,
            "split_between_ids": None,
            "created_at": DEMO_CREATED_AT,
        },
    ],
    "payments": [
        {
            "id": 3001,
            "event_id": DEMO_EVENT_ID,
            "from_id": 1005,
            "to_id": 1002,
            "amount_cents": 1000,
            "created_at": DEMO_CREATED_AT,
        }
    ],
}


def get_demo_event_doc() -> dict[str, Any]:
    """Return a fresh copy of the read-only demo event document."""
    return deepcopy(_DEMO_EVENT_TEMPLATE)


def ensure_not_demo(event_id: int) -> None:
    """Reject mutations targeting the public read-only demo event."""
    if event_id == DEMO_EVENT_ID:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=DEMO_READONLY_DETAIL,
        )
