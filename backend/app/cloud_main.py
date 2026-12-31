import json
import os
import secrets
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .anti_abuse import (
    MAX_ITEMS_PER_EVENT,
    MAX_PARTICIPANTS_PER_EVENT,
    MAX_PAYMENTS_PER_EVENT,
    SECURITY_HEADERS,
    code_guard,
    event_creation_guard,
    is_blocked_spa_path,
    lookup_guard,
    mutation_guard,
    validate_origin,
)
from .demo_event import DEMO_EVENT_ID, DEMO_SHARE_CODE, ensure_not_demo, get_demo_event_doc
from .firestore_store import FirestoreRestStore
from .schemas import (
    BulkPurchaseCreate,
    EventCreate,
    EventDetail,
    EventLookupRequest,
    EventSummary,
    EventUpdate,
    ListItemCreate,
    ListItemRead,
    ListItemUpdate,
    ParticipantBalance,
    ParticipantCreate,
    ParticipantRead,
    SettlementPaymentCreate,
    SettlementPaymentRead,
    SettlementResponse,
    ShareBreakdownItem,
    TransferInstruction,
)
from .settlement import ParticipantInfo, compute_settlement

PARTICIPANT_PALETTE = [
    "#3B6E4C",
    "#C8643B",
    "#3D6B8E",
    "#B8860B",
    "#7A4E7A",
    "#2F7F7F",
    "#A64B5E",
    "#6B705C",
]

STORE_PATH = Path(os.getenv("PEROLGO_STORE_PATH", "/tmp/perolgo.json"))
GCP_PROJECT_ID = os.getenv("GCP_PROJECT_ID", "")
FIRESTORE_DATABASE_ID = os.getenv("FIRESTORE_DATABASE_ID", "")

_firestore: FirestoreRestStore | None = (
    FirestoreRestStore(GCP_PROJECT_ID, FIRESTORE_DATABASE_ID)
    if GCP_PROJECT_ID and FIRESTORE_DATABASE_ID
    else None
)
_lock = threading.RLock()


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _share_code() -> str:
    return secrets.token_urlsafe(6).replace("-", "").replace("_", "")[:8].upper()


def _seed_event() -> dict[str, Any]:
    now = _utc_iso()
    names = ["Juan", "Pilar", "Marta", "Carlos", "Lucía", "Diego", "Sofía"]
    participants = [
        {
            "id": i + 1,
            "event_id": 1,
            "name": name,
            "color": PARTICIPANT_PALETTE[i % len(PARTICIPANT_PALETTE)],
            "created_at": now,
        }
        for i, name in enumerate(names)
    ]
    items = [
        {
            "id": 1,
            "event_id": 1,
            "title": "Carne para la barbacoa",
            "category": "Comida",
            "quantity": "4 kg",
            "notes": "Secreto, chorizo y pollo marinado",
            "assigned_to_id": 1,
            "purchased": True,
            "paid_by_id": 1,
            "amount_cents": 10000,
            "created_at": now,
        },
        {
            "id": 2,
            "event_id": 1,
            "title": "Refrescos y hielo",
            "category": "Bebida",
            "quantity": "3 packs + 2 bolsas",
            "notes": "Sin azúcar y agua con gas",
            "assigned_to_id": 2,
            "purchased": True,
            "paid_by_id": 2,
            "amount_cents": 5000,
            "created_at": now,
        },
        {
            "id": 3,
            "event_id": 1,
            "title": "Pan de pueblo y patatas",
            "category": "Comida",
            "quantity": "4 barras",
            "notes": "Pasar por la panadería antes de salir",
            "assigned_to_id": 3,
            "purchased": False,
            "paid_by_id": None,
            "amount_cents": 0,
            "created_at": now,
        },
        {
            "id": 4,
            "event_id": 1,
            "title": "Platos, vasos y servilletas",
            "category": "Menaje",
            "quantity": "1 pack grande",
            "notes": "Preferiblemente compostables",
            "assigned_to_id": 4,
            "purchased": False,
            "paid_by_id": None,
            "amount_cents": 0,
            "created_at": now,
        },
        {
            "id": 5,
            "event_id": 1,
            "title": "Fruta fresca y postre",
            "category": "Comida",
            "quantity": "2 piezas",
            "notes": "Sandía y melón",
            "assigned_to_id": None,
            "purchased": False,
            "paid_by_id": None,
            "amount_cents": 0,
            "created_at": now,
        },
    ]
    return {
        "id": 1,
        "name": "Picnic en el Parque",
        "description": "Lista compartida y gastos del domingo con el grupo.",
        "currency": "EUR",
        "share_code": _share_code(),
        "created_at": now,
        "participants": participants,
        "items": items,
    }


def _default_meta() -> dict[str, Any]:
    return {
        "next_event_id": 2,
        "next_participant_id": 8,
        "next_item_id": 6,
        "seeded": True,
    }


def _load_json_state() -> dict[str, Any]:
    if STORE_PATH.is_file():
        try:
            return json.loads(STORE_PATH.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            pass
    if os.getenv("PEROLGO_SEED", "1") != "0":
        state = {"meta": _default_meta(), "events": [_seed_event()]}
    else:
        state = {
            "meta": {"next_event_id": 1, "next_participant_id": 1, "next_item_id": 1, "seeded": True},
            "events": [],
        }
    _save_json_state(state)
    return state


def _save_json_state(state: dict[str, Any]) -> None:
    STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = STORE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    tmp.replace(STORE_PATH)


def _ensure_firestore_seeded() -> dict[str, Any]:
    assert _firestore is not None
    meta = _firestore.get_meta()
    if meta is not None:
        return meta
    if os.getenv("PEROLGO_SEED", "1") != "0":
        event = _seed_event()
        _firestore.save_event(event)
        meta = _default_meta()
    else:
        meta = {"next_event_id": 1, "next_participant_id": 1, "next_item_id": 1, "seeded": True}
    _firestore.save_meta(meta)
    return meta


def _get_meta_and_events() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    if _firestore is not None:
        meta = _ensure_firestore_seeded()
        return meta, _firestore.list_events()
    state = _load_json_state()
    return state["meta"], state["events"]


def _get_event_doc(event_id: int) -> dict[str, Any]:
    if event_id == DEMO_EVENT_ID:
        return get_demo_event_doc()
    if _firestore is not None:
        _ensure_firestore_seeded()
        doc = _firestore.get_event(event_id)
        if doc is None:
            raise HTTPException(status_code=404, detail="Evento no encontrado.")
        return doc
    state = _load_json_state()
    for ev in state["events"]:
        if ev["id"] == event_id:
            return ev
    raise HTTPException(status_code=404, detail="Evento no encontrado.")


def _save_event_doc(event_doc: dict[str, Any], meta: dict[str, Any] | None = None) -> None:
    ensure_not_demo(event_doc["id"])
    if _firestore is not None:
        _firestore.save_event(event_doc)
        if meta is not None:
            _firestore.save_meta(meta)
        return
    state = _load_json_state()
    replaced = False
    for idx, ev in enumerate(state["events"]):
        if ev["id"] == event_doc["id"]:
            state["events"][idx] = event_doc
            replaced = True
            break
    if not replaced:
        state["events"].append(event_doc)
    if meta is not None:
        state["meta"] = meta
    _save_json_state(state)


def _delete_event_doc(event_id: int) -> None:
    ensure_not_demo(event_id)
    if _firestore is not None:
        if _firestore.get_event(event_id) is None:
            raise HTTPException(status_code=404, detail="Evento no encontrado.")
        _firestore.delete_event(event_id)
        return
    state = _load_json_state()
    if not any(ev["id"] == event_id for ev in state["events"]):
        raise HTTPException(status_code=404, detail="Evento no encontrado.")
    state["events"] = [ev for ev in state["events"] if ev["id"] != event_id]
    _save_json_state(state)


def _extract_event_code(request: Request) -> str:
    code = request.headers.get("x-event-code", "").strip().upper()
    if not code:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Falta el código de acceso del evento.",
        )
    return code


def _get_authorized_event_doc(event_id: int, request: Request) -> dict[str, Any]:
    provided_code = _extract_event_code(request)
    ev = _get_event_doc(event_id)
    expected_code = str(ev.get("share_code", "")).strip().upper()
    if not expected_code or not secrets.compare_digest(provided_code, expected_code):
        raise HTTPException(status_code=404, detail="Evento no encontrado.")
    return ev


def _validate_participant(event_doc: dict[str, Any], participant_id: int | None) -> None:
    if participant_id is None:
        return
    if not any(p["id"] == participant_id for p in event_doc["participants"]):
        raise HTTPException(
            status_code=400,
            detail="El participante seleccionado no pertenece a este evento.",
        )


def _validate_split_ids(
    event_doc: dict[str, Any],
    split_between_ids: list[int] | None,
) -> list[int] | None:
    if not split_between_ids:
        return None
    unique = sorted({int(x) for x in split_between_ids})
    valid = {p["id"] for p in event_doc["participants"]}
    if not all(pid in valid for pid in unique):
        raise HTTPException(
            status_code=400,
            detail="Uno o más participantes del reparto no pertenecen a este evento.",
        )
    return unique


def _to_event_detail(event_doc: dict[str, Any]) -> EventDetail:
    participants = sorted(event_doc["participants"], key=lambda p: p["id"])
    items = sorted(event_doc["items"], key=lambda i: (i["purchased"], i["id"]))
    return EventDetail(
        id=event_doc["id"],
        name=event_doc["name"],
        description=event_doc["description"],
        currency=event_doc["currency"],
        share_code=event_doc["share_code"],
        is_demo=bool(event_doc.get("is_demo", False)),
        created_at=event_doc["created_at"],
        participants=[ParticipantRead.model_validate(p) for p in participants],
        items=[ListItemRead.model_validate(i) for i in items],
    )


app = FastAPI(
    title="PerolGo API",
    description="API para listas compartidas y cuadre mínimo de cuentas entre amigos.",
    version="1.0.0",
)

DEFAULT_CORS_ORIGINS = (
    "https://perolgo.com,"
    "https://www.perolgo.com,"
    "https://perolgo.cloud.run,"
    "http://localhost:5173,"
    "http://127.0.0.1:5173"
)
raw_origins = os.getenv("CORS_ORIGINS", DEFAULT_CORS_ORIGINS)
allowed_origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-Event-Code"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    for header, value in SECURITY_HEADERS.items():
        response.headers.setdefault(header, value)
    return response


@app.get("/api/health")
def health() -> dict[str, str]:
    storage = "firestore" if _firestore is not None else "json"
    return {"status": "ok", "service": "perolgo-api", "storage": storage}


@app.post("/api/events/lookup", response_model=list[EventSummary])
def lookup_events(payload: EventLookupRequest, request: Request) -> list[EventSummary]:
    validate_origin(request)
    lookup_guard.check(request, "Demasiadas consultas de eventos. Espera un momento.")
    normalized = {code.strip().upper() for code in payload.codes if code and code.strip()}
    if not normalized:
        return []
    matched: list[dict[str, Any]] = []
    if DEMO_SHARE_CODE in normalized:
        matched.append(get_demo_event_doc())
    non_demo_codes = normalized - {DEMO_SHARE_CODE}
    if non_demo_codes:
        with _lock:
            _, events = _get_meta_and_events()
            matched.extend(ev for ev in events if ev["share_code"].upper() in non_demo_codes)
    events_sorted = sorted(matched, key=lambda e: (e["created_at"], e["id"]), reverse=True)
    summaries: list[EventSummary] = []
    for ev in events_sorted:
        items = ev.get("items", [])
        purchased = [i for i in items if i["purchased"]]
        total_cents = sum(
            i["amount_cents"]
            for i in purchased
            if i.get("item_type", "buy") != "bring" and i["paid_by_id"] is not None
        )
        summaries.append(
            EventSummary(
                id=ev["id"],
                name=ev["name"],
                description=ev["description"],
                currency=ev["currency"],
                share_code=ev["share_code"],
                is_demo=bool(ev.get("is_demo", False)),
                created_at=ev["created_at"],
                participant_count=len(ev.get("participants", [])),
                item_count=len(items),
                purchased_count=len(purchased),
                total_cents=total_cents,
            )
        )
    return summaries


@app.post("/api/events", response_model=EventDetail, status_code=status.HTTP_201_CREATED)
def create_event(payload: EventCreate, request: Request) -> EventDetail:
    event_creation_guard.check(request, payload.website)
    with _lock:
        meta, _ = _get_meta_and_events()
        event_id = meta["next_event_id"]
        meta["next_event_id"] += 1
        now = _utc_iso()

        participants: list[dict[str, Any]] = []
        seen: set[str] = set()
        color_idx = 0
        for raw_name in payload.participants:
            cleaned = raw_name.strip()
            if not cleaned or cleaned.lower() in seen:
                continue
            seen.add(cleaned.lower())
            pid = meta["next_participant_id"]
            meta["next_participant_id"] += 1
            participants.append(
                {
                    "id": pid,
                    "event_id": event_id,
                    "name": cleaned,
                    "color": PARTICIPANT_PALETTE[color_idx % len(PARTICIPANT_PALETTE)],
                    "created_at": now,
                }
            )
            color_idx += 1

        event_doc = {
            "id": event_id,
            "name": payload.name,
            "description": payload.description.strip(),
            "currency": payload.currency.upper(),
            "share_code": _share_code(),
            "created_at": now,
            "participants": participants,
            "items": [],
        }
        _save_event_doc(event_doc, meta)
        return _to_event_detail(event_doc)


@app.get("/api/events/demo", response_model=EventDetail)
def get_demo_event() -> EventDetail:
    return _to_event_detail(get_demo_event_doc())


@app.get("/api/events/by-code/{share_code}", response_model=EventDetail)
def get_event_by_code(share_code: str, request: Request) -> EventDetail:
    code_guard.check(request, "Demasiados intentos de código. Espera un momento.")
    code = share_code.upper().strip()
    if code == DEMO_SHARE_CODE:
        return _to_event_detail(get_demo_event_doc())
    with _lock:
        _, events = _get_meta_and_events()
        for ev in events:
            if ev["share_code"] == code:
                return _to_event_detail(ev)
        raise HTTPException(status_code=404, detail="No existe ningún evento con ese código.")


@app.get("/api/events/{event_id}", response_model=EventDetail)
def get_event(event_id: int, request: Request) -> EventDetail:
    with _lock:
        return _to_event_detail(_get_authorized_event_doc(event_id, request))


@app.patch("/api/events/{event_id}", response_model=EventDetail)
def update_event(event_id: int, payload: EventUpdate, request: Request) -> EventDetail:
    validate_origin(request)
    mutation_guard.check(request)
    with _lock:
        ev = _get_authorized_event_doc(event_id, request)
        if payload.name is not None:
            ev["name"] = payload.name
        if payload.description is not None:
            ev["description"] = payload.description.strip()
        if payload.currency is not None:
            ev["currency"] = payload.currency.upper()
        _save_event_doc(ev)
        return _to_event_detail(ev)


@app.delete("/api/events/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_event(event_id: int, request: Request) -> Response:
    validate_origin(request)
    mutation_guard.check(request)
    with _lock:
        _get_authorized_event_doc(event_id, request)
        _delete_event_doc(event_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post(
    "/api/events/{event_id}/participants",
    response_model=ParticipantRead,
    status_code=status.HTTP_201_CREATED,
)
def add_participant(event_id: int, payload: ParticipantCreate, request: Request) -> ParticipantRead:
    validate_origin(request)
    mutation_guard.check(request)
    with _lock:
        meta, _ = _get_meta_and_events()
        ev = _get_authorized_event_doc(event_id, request)
        existing = ev["participants"]
        if len(existing) >= MAX_PARTICIPANTS_PER_EVENT:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Límite máximo de {MAX_PARTICIPANTS_PER_EVENT} participantes por evento.",
            )
        if any(p["name"].lower() == payload.name.lower() for p in existing):
            raise HTTPException(
                status_code=409,
                detail="Ya existe un participante con ese nombre en este evento.",
            )
        pid = meta["next_participant_id"]
        meta["next_participant_id"] += 1
        participant = {
            "id": pid,
            "event_id": event_id,
            "name": payload.name,
            "color": payload.color or PARTICIPANT_PALETTE[len(existing) % len(PARTICIPANT_PALETTE)],
            "created_at": _utc_iso(),
        }
        ev["participants"].append(participant)
        _save_event_doc(ev, meta)
        return ParticipantRead.model_validate(participant)


@app.delete(
    "/api/events/{event_id}/participants/{participant_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_participant(event_id: int, participant_id: int, request: Request) -> Response:
    validate_origin(request)
    mutation_guard.check(request)
    with _lock:
        ev = _get_authorized_event_doc(event_id, request)
        if not any(p["id"] == participant_id for p in ev["participants"]):
            raise HTTPException(status_code=404, detail="Participante no encontrado.")
        ev["participants"] = [p for p in ev["participants"] if p["id"] != participant_id]
        for item in ev["items"]:
            if item["assigned_to_id"] == participant_id:
                item["assigned_to_id"] = None
            if item["paid_by_id"] == participant_id:
                item["paid_by_id"] = None
            split_ids = item.get("split_between_ids")
            if isinstance(split_ids, list) and participant_id in split_ids:
                remaining = [pid for pid in split_ids if pid != participant_id]
                item["split_between_ids"] = remaining or None
        if "payments" in ev:
            ev["payments"] = [
                pmt
                for pmt in ev["payments"]
                if pmt["from_id"] != participant_id and pmt["to_id"] != participant_id
            ]
        _save_event_doc(ev)
        return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post(
    "/api/events/{event_id}/items",
    response_model=ListItemRead,
    status_code=status.HTTP_201_CREATED,
)
def add_item(event_id: int, payload: ListItemCreate, request: Request) -> ListItemRead:
    validate_origin(request)
    mutation_guard.check(request)
    with _lock:
        meta, _ = _get_meta_and_events()
        ev = _get_authorized_event_doc(event_id, request)
        if len(ev["items"]) >= MAX_ITEMS_PER_EVENT:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Límite máximo de {MAX_ITEMS_PER_EVENT} artículos por evento.",
            )
        _validate_participant(ev, payload.assigned_to_id)
        _validate_participant(ev, payload.paid_by_id)
        split_ids = _validate_split_ids(ev, payload.split_between_ids)
        is_bring = payload.item_type == "bring"
        paid_by_id = None if is_bring else payload.paid_by_id
        amount_cents = 0 if is_bring else payload.amount_cents
        if is_bring:
            split_ids = None
        elif payload.purchased and paid_by_id is None:
            paid_by_id = payload.assigned_to_id
        iid = meta["next_item_id"]
        meta["next_item_id"] += 1
        item = {
            "id": iid,
            "event_id": event_id,
            "title": payload.title,
            "item_type": payload.item_type,
            "category": payload.category.strip() or "Varios",
            "quantity": payload.quantity.strip(),
            "notes": payload.notes.strip(),
            "assigned_to_id": payload.assigned_to_id,
            "purchased": payload.purchased,
            "paid_by_id": paid_by_id,
            "amount_cents": amount_cents,
            "split_between_ids": split_ids,
            "created_at": _utc_iso(),
        }
        ev["items"].append(item)
        _save_event_doc(ev, meta)
        return ListItemRead.model_validate(item)


@app.patch("/api/events/{event_id}/items/{item_id}", response_model=ListItemRead)
def update_item(event_id: int, item_id: int, payload: ListItemUpdate, request: Request) -> ListItemRead:
    validate_origin(request)
    mutation_guard.check(request)
    with _lock:
        ev = _get_authorized_event_doc(event_id, request)
        item = next((i for i in ev["items"] if i["id"] == item_id), None)
        if item is None:
            raise HTTPException(status_code=404, detail="Artículo no encontrado.")
        data = payload.model_dump(exclude_unset=True)
        if "item_type" in data and data["item_type"] is not None:
            item["item_type"] = data["item_type"]
        if "assigned_to_id" in data:
            _validate_participant(ev, data["assigned_to_id"])
            item["assigned_to_id"] = data["assigned_to_id"]
        if "paid_by_id" in data:
            _validate_participant(ev, data["paid_by_id"])
            item["paid_by_id"] = data["paid_by_id"]
        if "split_between_ids" in data:
            item["split_between_ids"] = _validate_split_ids(ev, data["split_between_ids"])
        if "title" in data and data["title"] is not None:
            item["title"] = data["title"]
        if "category" in data and data["category"] is not None:
            item["category"] = data["category"].strip() or "Varios"
        if "quantity" in data and data["quantity"] is not None:
            item["quantity"] = data["quantity"].strip()
        if "notes" in data and data["notes"] is not None:
            item["notes"] = data["notes"].strip()
        if "amount_cents" in data and data["amount_cents"] is not None:
            item["amount_cents"] = data["amount_cents"]
        if "purchased" in data and data["purchased"] is not None:
            item["purchased"] = data["purchased"]
            if (
                item.get("item_type", "buy") != "bring"
                and item["purchased"]
                and item["paid_by_id"] is None
                and item["assigned_to_id"] is not None
            ):
                item["paid_by_id"] = item["assigned_to_id"]
            if not item["purchased"]:
                item["purchase_group_id"] = None
                item["purchase_group_label"] = None
        if item.get("item_type", "buy") == "bring":
            item["paid_by_id"] = None
            item["amount_cents"] = 0
            item["purchase_group_id"] = None
            item["purchase_group_label"] = None
            item["split_between_ids"] = None
        _save_event_doc(ev)
        return ListItemRead.model_validate(item)


@app.post("/api/events/{event_id}/items/bulk-purchase", response_model=list[ListItemRead])
def bulk_purchase_items(event_id: int, payload: BulkPurchaseCreate, request: Request) -> list[ListItemRead]:
    validate_origin(request)
    mutation_guard.check(request)
    with _lock:
        ev = _get_authorized_event_doc(event_id, request)
        _validate_participant(ev, payload.paid_by_id)
        split_ids = _validate_split_ids(ev, payload.split_between_ids)

        unique_ids = list(dict.fromkeys(payload.item_ids))
        matched = [i for i in ev["items"] if i["id"] in unique_ids]
        if len(matched) != len(unique_ids):
            raise HTTPException(
                status_code=400,
                detail="Uno o más artículos seleccionados no pertenecen a este evento.",
            )
        if any(i.get("item_type", "buy") == "bring" for i in matched):
            raise HTTPException(
                status_code=400,
                detail="Solo se pueden registrar compras conjuntas en artículos de la lista de compra.",
            )

        matched.sort(key=lambda i: i["id"])
        count = len(matched)
        group_id = secrets.token_hex(4).upper()
        label = payload.group_label.strip() or None

        per_item = payload.item_amounts_cents
        per_item_splits = payload.item_split_between_ids
        validated_splits: dict[int, list[int] | None] = {}
        has_any_partial_split = split_ids is not None

        if per_item_splits is not None:
            for item in matched:
                iid = item["id"]
                validated = _validate_split_ids(ev, per_item_splits.get(iid))
                validated_splits[iid] = validated
                if validated is not None:
                    has_any_partial_split = True

        if has_any_partial_split and count > 1 and not per_item:
            raise HTTPException(
                status_code=400,
                detail="Cuando solo participan algunas personas, debes indicar el precio de cada artículo por separado.",
            )

        if per_item is not None:
            for item in matched:
                if per_item.get(item["id"], 0) <= 0:
                    raise HTTPException(
                        status_code=400,
                        detail="Introduce un precio válido para cada artículo del ticket.",
                    )

        base_cents = payload.amount_cents // count
        remainder = payload.amount_cents % count

        for idx, item in enumerate(matched):
            iid = item["id"]
            item["purchased"] = True
            item["paid_by_id"] = payload.paid_by_id
            if per_item is not None:
                item["amount_cents"] = per_item[iid]
            else:
                item["amount_cents"] = base_cents + (1 if idx < remainder else 0)
            item["purchase_group_id"] = group_id
            item["purchase_group_label"] = label
            item["split_between_ids"] = (
                validated_splits[iid] if per_item_splits is not None else split_ids
            )

        _save_event_doc(ev)
        return [ListItemRead.model_validate(i) for i in matched]


@app.delete(
    "/api/events/{event_id}/items/{item_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_item(event_id: int, item_id: int, request: Request) -> Response:
    validate_origin(request)
    mutation_guard.check(request)
    with _lock:
        ev = _get_authorized_event_doc(event_id, request)
        if not any(i["id"] == item_id for i in ev["items"]):
            raise HTTPException(status_code=404, detail="Artículo no encontrado.")
        ev["items"] = [i for i in ev["items"] if i["id"] != item_id]
        _save_event_doc(ev)
        return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.get("/api/events/{event_id}/settlement", response_model=SettlementResponse)
def get_settlement(event_id: int, request: Request) -> SettlementResponse:
    with _lock:
        ev = _get_authorized_event_doc(event_id, request)
        participants = sorted(ev["participants"], key=lambda p: p["id"])
        items = [
            i
            for i in ev["items"]
            if i["purchased"] and i.get("item_type", "buy") != "bring"
        ]
        payments = sorted(
            ev.get("payments", []),
            key=lambda p: (p["created_at"], p["id"]),
            reverse=True,
        )

    p_map = {p["id"]: p for p in participants}

    result = compute_settlement(
        participants=[ParticipantInfo(id=p["id"], name=p["name"], color=p["color"]) for p in participants],
        expenses=[
            (item["paid_by_id"], item["amount_cents"], item.get("split_between_ids"))
            for item in items
        ],
        payments=[(pmt["from_id"], pmt["to_id"], pmt["amount_cents"]) for pmt in payments],
        expense_labels=[(item["title"], item.get("purchase_group_label")) for item in items],
    )
    return SettlementResponse(
        event_id=ev["id"],
        currency=ev["currency"],
        total_cents=result.total_cents,
        participant_count=result.participant_count,
        average_share_cents=result.average_share_cents,
        unassigned_expense_cents=result.unassigned_expense_cents,
        algorithm=result.algorithm,
        balances=[
            ParticipantBalance(
                participant_id=b.participant_id,
                name=b.name,
                color=b.color,
                paid_cents=b.paid_cents,
                share_cents=b.share_cents,
                net_cents=b.net_cents,
                breakdown=[
                    ShareBreakdownItem(
                        label=entry.label,
                        amount_cents=entry.amount_cents,
                        group_label=entry.group_label,
                    )
                    for entry in b.breakdown
                ],
            )
            for b in result.balances
        ],
        transfers=[
            TransferInstruction(
                from_id=t.from_id,
                from_name=t.from_name,
                from_color=t.from_color,
                to_id=t.to_id,
                to_name=t.to_name,
                to_color=t.to_color,
                amount_cents=t.amount_cents,
            )
            for t in result.transfers
        ],
        payments=[
            SettlementPaymentRead(
                id=pmt["id"],
                from_id=pmt["from_id"],
                from_name=p_map[pmt["from_id"]]["name"],
                from_color=p_map[pmt["from_id"]]["color"],
                to_id=pmt["to_id"],
                to_name=p_map[pmt["to_id"]]["name"],
                to_color=p_map[pmt["to_id"]]["color"],
                amount_cents=pmt["amount_cents"],
                created_at=pmt["created_at"],
            )
            for pmt in payments
            if pmt["from_id"] in p_map and pmt["to_id"] in p_map
        ],
    )


@app.post(
    "/api/events/{event_id}/settlement/payments",
    response_model=SettlementPaymentRead,
    status_code=status.HTTP_201_CREATED,
)
def record_settlement_payment(
    event_id: int,
    payload: SettlementPaymentCreate,
    request: Request,
) -> SettlementPaymentRead:
    validate_origin(request)
    mutation_guard.check(request)
    with _lock:
        meta, _ = _get_meta_and_events()
        ev = _get_authorized_event_doc(event_id, request)
        if len(ev.get("payments", [])) >= MAX_PAYMENTS_PER_EVENT:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Límite máximo de {MAX_PAYMENTS_PER_EVENT} pagos por evento.",
            )
        _validate_participant(ev, payload.from_id)
        _validate_participant(ev, payload.to_id)
        if payload.from_id == payload.to_id:
            raise HTTPException(status_code=400, detail="El pagador y el receptor deben ser distintos.")

        next_pid = int(meta.get("next_payment_id", 1))
        meta["next_payment_id"] = next_pid + 1
        pmt = {
            "id": next_pid,
            "from_id": payload.from_id,
            "to_id": payload.to_id,
            "amount_cents": payload.amount_cents,
            "created_at": _utc_iso(),
        }
        ev.setdefault("payments", []).append(pmt)
        _save_event_doc(ev, meta)
        p_map = {p["id"]: p for p in ev["participants"]}
        return SettlementPaymentRead(
            id=pmt["id"],
            from_id=pmt["from_id"],
            from_name=p_map[pmt["from_id"]]["name"],
            from_color=p_map[pmt["from_id"]]["color"],
            to_id=pmt["to_id"],
            to_name=p_map[pmt["to_id"]]["name"],
            to_color=p_map[pmt["to_id"]]["color"],
            amount_cents=pmt["amount_cents"],
            created_at=pmt["created_at"],
        )


@app.delete(
    "/api/events/{event_id}/settlement/payments/{payment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_settlement_payment(event_id: int, payment_id: int, request: Request) -> Response:
    validate_origin(request)
    mutation_guard.check(request)
    with _lock:
        ev = _get_authorized_event_doc(event_id, request)
        existing = ev.get("payments", [])
        if not any(p["id"] == payment_id for p in existing):
            raise HTTPException(status_code=404, detail="Pago no encontrado.")
        ev["payments"] = [p for p in existing if p["id"] != payment_id]
        _save_event_doc(ev)
        return Response(status_code=status.HTTP_204_NO_CONTENT)


STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
NO_CACHE_FILES = {"index.html", "sw.js", "version.json"}
NO_CACHE_HEADERS = {
    "Cache-Control": "no-cache, no-store, must-revalidate",
    "Pragma": "no-cache",
    "Expires": "0",
}

if STATIC_DIR.is_dir():
    assets_dir = STATIC_DIR / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Ruta no encontrada.")
        candidate = (STATIC_DIR / full_path).resolve()
        if full_path and candidate.is_file() and str(candidate).startswith(str(STATIC_DIR.resolve())):
            headers = NO_CACHE_HEADERS if candidate.name in NO_CACHE_FILES else None
            return FileResponse(candidate, headers=headers)
        if is_blocked_spa_path(full_path):
            raise HTTPException(status_code=404, detail="Ruta no encontrada.")
        return FileResponse(STATIC_DIR / "index.html", headers=NO_CACHE_HEADERS)
