import json
import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlmodel import Session, select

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
from .database import create_db_and_tables, engine, get_session
from .models import PARTICIPANT_PALETTE, Event, ListItem, Participant, SettlementPayment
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
from .seed import seed_demo_data
from .settlement import ParticipantInfo, compute_settlement


@asynccontextmanager
async def lifespan(_app: FastAPI):
    create_db_and_tables()
    if os.getenv("PEROLGO_SEED", "1") != "0":
        with Session(engine) as session:
            seed_demo_data(session)
    yield


app = FastAPI(
    title="PerolGo API",
    description="API para listas compartidas y cuadre mínimo de cuentas entre amigos.",
    version="1.0.0",
    lifespan=lifespan,
)

raw_origins = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173",
)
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


def _get_event_or_404(session: Session, event_id: int) -> Event:
    event = session.get(Event, event_id)
    if event is None:
        raise HTTPException(status_code=404, detail="Evento no encontrado.")
    return event


def _get_authorized_event_or_404(session: Session, event_id: int, request: Request) -> Event:
    provided_code = request.headers.get("x-event-code", "").strip().upper()
    if not provided_code:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Falta el código de acceso del evento.",
        )
    event = _get_event_or_404(session, event_id)
    expected_code = str(event.share_code or "").strip().upper()
    if not expected_code or not secrets.compare_digest(provided_code, expected_code):
        raise HTTPException(status_code=404, detail="Evento no encontrado.")
    return event


def _validate_participant_in_event(
    session: Session,
    event_id: int,
    participant_id: int | None,
) -> None:
    if participant_id is None:
        return
    participant = session.get(Participant, participant_id)
    if participant is None or participant.event_id != event_id:
        raise HTTPException(
            status_code=400,
            detail="El participante seleccionado no pertenece a este evento.",
        )


def _parse_split_ids(raw: str | None) -> list[int] | None:
    if not raw:
        return None
    try:
        data = json.loads(raw)
        if isinstance(data, list) and data:
            return [int(x) for x in data]
    except (ValueError, TypeError):
        pass
    return None


def _dump_split_ids(ids: list[int] | None) -> str | None:
    if not ids:
        return None
    unique = sorted({int(x) for x in ids})
    return json.dumps(unique) if unique else None


def _validate_split_ids(
    session: Session,
    event_id: int,
    split_between_ids: list[int] | None,
) -> str | None:
    if not split_between_ids:
        return None
    unique = sorted({int(x) for x in split_between_ids})
    valid = {
        p.id
        for p in session.exec(select(Participant).where(Participant.event_id == event_id)).all()
    }
    if not all(pid in valid for pid in unique):
        raise HTTPException(
            status_code=400,
            detail="Uno o más participantes del reparto no pertenecen a este evento.",
        )
    return json.dumps(unique)


def _item_to_read(item: ListItem) -> ListItemRead:
    return ListItemRead(
        id=item.id,
        event_id=item.event_id,
        title=item.title,
        item_type=item.item_type if item.item_type in ("buy", "bring") else "buy",
        category=item.category,
        quantity=item.quantity,
        notes=item.notes,
        assigned_to_id=item.assigned_to_id,
        purchased=item.purchased,
        paid_by_id=item.paid_by_id,
        amount_cents=item.amount_cents,
        purchase_group_id=item.purchase_group_id,
        purchase_group_label=item.purchase_group_label,
        split_between_ids=_parse_split_ids(item.split_between_json),
        created_at=item.created_at,
    )


def _build_event_detail(session: Session, event: Event) -> EventDetail:
    participants = session.exec(
        select(Participant).where(Participant.event_id == event.id).order_by(Participant.id)
    ).all()
    items = session.exec(
        select(ListItem).where(ListItem.event_id == event.id).order_by(ListItem.purchased, ListItem.id)
    ).all()
    return EventDetail(
        id=event.id,
        name=event.name,
        description=event.description,
        currency=event.currency,
        share_code=event.share_code,
        created_at=event.created_at,
        participants=[ParticipantRead.model_validate(p) for p in participants],
        items=[_item_to_read(item) for item in items],
    )


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "perolgo-api"}


@app.post("/api/events/lookup", response_model=list[EventSummary])
def lookup_events(
    payload: EventLookupRequest,
    request: Request,
    session: Session = Depends(get_session),
) -> list[EventSummary]:
    validate_origin(request)
    lookup_guard.check(request, "Demasiadas consultas de eventos. Espera un momento.")
    normalized = {code.strip().upper() for code in payload.codes if code and code.strip()}
    if not normalized:
        return []
    events = session.exec(
        select(Event)
        .where(Event.share_code.in_(normalized))  # type: ignore[union-attr]
        .order_by(Event.created_at.desc(), Event.id.desc())
    ).all()
    summaries: list[EventSummary] = []
    for event in events:
        participants = session.exec(
            select(Participant).where(Participant.event_id == event.id)
        ).all()
        items = session.exec(
            select(ListItem).where(ListItem.event_id == event.id)
        ).all()
        purchased_items = [item for item in items if item.purchased]
        total_cents = sum(
            item.amount_cents
            for item in purchased_items
            if item.item_type != "bring" and item.paid_by_id is not None
        )
        summaries.append(
            EventSummary(
                id=event.id,
                name=event.name,
                description=event.description,
                currency=event.currency,
                share_code=event.share_code,
                created_at=event.created_at,
                participant_count=len(participants),
                item_count=len(items),
                purchased_count=len(purchased_items),
                total_cents=total_cents,
            )
        )
    return summaries


@app.post("/api/events", response_model=EventDetail, status_code=status.HTTP_201_CREATED)
def create_event(
    payload: EventCreate,
    request: Request,
    session: Session = Depends(get_session),
) -> EventDetail:
    event_creation_guard.check(request, payload.website)
    event = Event(
        name=payload.name,
        description=payload.description.strip(),
        currency=payload.currency.upper(),
    )
    session.add(event)
    session.commit()
    session.refresh(event)

    seen_names: set[str] = set()
    color_index = 0
    for raw_name in payload.participants:
        cleaned = raw_name.strip()
        if not cleaned or cleaned.lower() in seen_names:
            continue
        seen_names.add(cleaned.lower())
        session.add(
            Participant(
                event_id=event.id,
                name=cleaned,
                color=PARTICIPANT_PALETTE[color_index % len(PARTICIPANT_PALETTE)],
            )
        )
        color_index += 1

    if color_index > 0:
        session.commit()

    return _build_event_detail(session, event)


@app.get("/api/events/by-code/{share_code}", response_model=EventDetail)
def get_event_by_code(
    share_code: str,
    request: Request,
    session: Session = Depends(get_session),
) -> EventDetail:
    code_guard.check(request, "Demasiados intentos de código. Espera un momento.")
    event = session.exec(
        select(Event).where(Event.share_code == share_code.upper().strip())
    ).first()
    if event is None:
        raise HTTPException(status_code=404, detail="No existe ningún evento con ese código.")
    return _build_event_detail(session, event)


@app.get("/api/events/{event_id}", response_model=EventDetail)
def get_event(
    event_id: int,
    request: Request,
    session: Session = Depends(get_session),
) -> EventDetail:
    event = _get_authorized_event_or_404(session, event_id, request)
    return _build_event_detail(session, event)


@app.patch("/api/events/{event_id}", response_model=EventDetail)
def update_event(
    event_id: int,
    payload: EventUpdate,
    request: Request,
    session: Session = Depends(get_session),
) -> EventDetail:
    validate_origin(request)
    mutation_guard.check(request)
    event = _get_authorized_event_or_404(session, event_id, request)
    if payload.name is not None:
        event.name = payload.name
    if payload.description is not None:
        event.description = payload.description.strip()
    if payload.currency is not None:
        event.currency = payload.currency.upper()
    session.add(event)
    session.commit()
    session.refresh(event)
    return _build_event_detail(session, event)


@app.delete("/api/events/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_event(
    event_id: int,
    request: Request,
    session: Session = Depends(get_session),
) -> Response:
    validate_origin(request)
    mutation_guard.check(request)
    event = _get_authorized_event_or_404(session, event_id, request)
    session.delete(event)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post(
    "/api/events/{event_id}/participants",
    response_model=ParticipantRead,
    status_code=status.HTTP_201_CREATED,
)
def add_participant(
    event_id: int,
    payload: ParticipantCreate,
    request: Request,
    session: Session = Depends(get_session),
) -> ParticipantRead:
    validate_origin(request)
    mutation_guard.check(request)
    _get_authorized_event_or_404(session, event_id, request)
    existing = session.exec(
        select(Participant).where(Participant.event_id == event_id)
    ).all()
    if len(existing) >= MAX_PARTICIPANTS_PER_EVENT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Límite máximo de {MAX_PARTICIPANTS_PER_EVENT} participantes por evento.",
        )
    if any(p.name.lower() == payload.name.lower() for p in existing):
        raise HTTPException(
            status_code=409,
            detail="Ya existe un participante con ese nombre en este evento.",
        )
    color = payload.color or PARTICIPANT_PALETTE[len(existing) % len(PARTICIPANT_PALETTE)]
    participant = Participant(event_id=event_id, name=payload.name, color=color)
    session.add(participant)
    session.commit()
    session.refresh(participant)
    return ParticipantRead.model_validate(participant)


@app.delete(
    "/api/events/{event_id}/participants/{participant_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_participant(
    event_id: int,
    participant_id: int,
    request: Request,
    session: Session = Depends(get_session),
) -> Response:
    validate_origin(request)
    mutation_guard.check(request)
    _get_authorized_event_or_404(session, event_id, request)
    participant = session.get(Participant, participant_id)
    if participant is None or participant.event_id != event_id:
        raise HTTPException(status_code=404, detail="Participante no encontrado.")

    items = session.exec(select(ListItem).where(ListItem.event_id == event_id)).all()
    for item in items:
        changed = False
        if item.assigned_to_id == participant_id:
            item.assigned_to_id = None
            changed = True
        if item.paid_by_id == participant_id:
            item.paid_by_id = None
            changed = True
        split_ids = _parse_split_ids(item.split_between_json)
        if split_ids and participant_id in split_ids:
            remaining = [pid for pid in split_ids if pid != participant_id]
            item.split_between_json = _dump_split_ids(remaining)
            changed = True
        if changed:
            session.add(item)

    raw_payments = session.exec(
        select(SettlementPayment).where(SettlementPayment.event_id == event_id)
    ).all()
    for pmt in raw_payments:
        if pmt.from_id == participant_id or pmt.to_id == participant_id:
            session.delete(pmt)

    session.delete(participant)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post(
    "/api/events/{event_id}/items",
    response_model=ListItemRead,
    status_code=status.HTTP_201_CREATED,
)
def add_item(
    event_id: int,
    payload: ListItemCreate,
    request: Request,
    session: Session = Depends(get_session),
) -> ListItemRead:
    validate_origin(request)
    mutation_guard.check(request)
    _get_authorized_event_or_404(session, event_id, request)
    existing_items = session.exec(
        select(ListItem).where(ListItem.event_id == event_id)
    ).all()
    if len(existing_items) >= MAX_ITEMS_PER_EVENT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Límite máximo de {MAX_ITEMS_PER_EVENT} artículos por evento.",
        )
    _validate_participant_in_event(session, event_id, payload.assigned_to_id)
    _validate_participant_in_event(session, event_id, payload.paid_by_id)
    split_json = _validate_split_ids(session, event_id, payload.split_between_ids)

    is_bring = payload.item_type == "bring"
    paid_by_id = None if is_bring else payload.paid_by_id
    amount_cents = 0 if is_bring else payload.amount_cents
    if is_bring:
        split_json = None
    elif payload.purchased and paid_by_id is None:
        paid_by_id = payload.assigned_to_id

    item = ListItem(
        event_id=event_id,
        title=payload.title,
        item_type=payload.item_type,
        category=payload.category.strip() or "Varios",
        quantity=payload.quantity.strip(),
        notes=payload.notes.strip(),
        assigned_to_id=payload.assigned_to_id,
        purchased=payload.purchased,
        paid_by_id=paid_by_id,
        amount_cents=amount_cents,
        split_between_json=split_json,
    )
    session.add(item)
    session.commit()
    session.refresh(item)
    return _item_to_read(item)


@app.patch("/api/events/{event_id}/items/{item_id}", response_model=ListItemRead)
def update_item(
    event_id: int,
    item_id: int,
    payload: ListItemUpdate,
    request: Request,
    session: Session = Depends(get_session),
) -> ListItemRead:
    validate_origin(request)
    mutation_guard.check(request)
    _get_authorized_event_or_404(session, event_id, request)
    item = session.get(ListItem, item_id)
    if item is None or item.event_id != event_id:
        raise HTTPException(status_code=404, detail="Artículo no encontrado.")

    data = payload.model_dump(exclude_unset=True)
    if "item_type" in data and data["item_type"] is not None:
        item.item_type = data["item_type"]
    if "assigned_to_id" in data:
        _validate_participant_in_event(session, event_id, data["assigned_to_id"])
        item.assigned_to_id = data["assigned_to_id"]
    if "paid_by_id" in data:
        _validate_participant_in_event(session, event_id, data["paid_by_id"])
        item.paid_by_id = data["paid_by_id"]
    if "split_between_ids" in data:
        item.split_between_json = _validate_split_ids(session, event_id, data["split_between_ids"])
    if "title" in data and data["title"] is not None:
        item.title = data["title"]
    if "category" in data and data["category"] is not None:
        item.category = data["category"].strip() or "Varios"
    if "quantity" in data and data["quantity"] is not None:
        item.quantity = data["quantity"].strip()
    if "notes" in data and data["notes"] is not None:
        item.notes = data["notes"].strip()
    if "amount_cents" in data and data["amount_cents"] is not None:
        item.amount_cents = data["amount_cents"]
    if "purchased" in data and data["purchased"] is not None:
        item.purchased = data["purchased"]
        if item.item_type != "bring" and item.purchased and item.paid_by_id is None and item.assigned_to_id is not None:
            item.paid_by_id = item.assigned_to_id
        if not item.purchased:
            item.purchase_group_id = None
            item.purchase_group_label = None

    if item.item_type == "bring":
        item.paid_by_id = None
        item.amount_cents = 0
        item.purchase_group_id = None
        item.purchase_group_label = None
        item.split_between_json = None

    session.add(item)
    session.commit()
    session.refresh(item)
    return _item_to_read(item)


@app.post("/api/events/{event_id}/items/bulk-purchase", response_model=list[ListItemRead])
def bulk_purchase_items(
    event_id: int,
    payload: BulkPurchaseCreate,
    request: Request,
    session: Session = Depends(get_session),
) -> list[ListItemRead]:
    validate_origin(request)
    mutation_guard.check(request)
    _get_authorized_event_or_404(session, event_id, request)
    _validate_participant_in_event(session, event_id, payload.paid_by_id)
    split_json = _validate_split_ids(session, event_id, payload.split_between_ids)

    unique_ids = list(dict.fromkeys(payload.item_ids))
    items = session.exec(
        select(ListItem).where(ListItem.event_id == event_id, ListItem.id.in_(unique_ids))  # type: ignore[union-attr]
    ).all()
    if len(items) != len(unique_ids):
        raise HTTPException(
            status_code=400,
            detail="Uno o más artículos seleccionados no pertenecen a este evento.",
        )
    if any(item.item_type == "bring" for item in items):
        raise HTTPException(
            status_code=400,
            detail="Solo se pueden registrar compras conjuntas en artículos de la lista de compra.",
        )

    items.sort(key=lambda i: i.id or 0)
    count = len(items)
    group_id = secrets.token_hex(4).upper()
    label = payload.group_label.strip() or None

    per_item = payload.item_amounts_cents
    per_item_splits = payload.item_split_between_ids
    validated_splits: dict[int, str | None] = {}
    has_any_partial_split = split_json is not None

    if per_item_splits is not None:
        for item in items:
            iid = item.id or 0
            raw_split = per_item_splits.get(iid)
            validated_json = _validate_split_ids(session, event_id, raw_split)
            validated_splits[iid] = validated_json
            if validated_json is not None:
                has_any_partial_split = True

    if has_any_partial_split and count > 1 and not per_item:
        raise HTTPException(
            status_code=400,
            detail="Cuando solo participan algunas personas, debes indicar el precio de cada artículo por separado.",
        )

    if per_item is not None:
        for item in items:
            item_amount = per_item.get(item.id or 0, 0)
            if item_amount <= 0:
                raise HTTPException(
                    status_code=400,
                    detail="Introduce un precio válido para cada artículo del ticket.",
                )

    base_cents = payload.amount_cents // count
    remainder = payload.amount_cents % count

    for idx, item in enumerate(items):
        iid = item.id or 0
        item.purchased = True
        item.paid_by_id = payload.paid_by_id
        if per_item is not None:
            item.amount_cents = per_item[iid]
        else:
            item.amount_cents = base_cents + (1 if idx < remainder else 0)
        item.purchase_group_id = group_id
        item.purchase_group_label = label
        item.split_between_json = validated_splits[iid] if per_item_splits is not None else split_json
        session.add(item)

    session.commit()
    for item in items:
        session.refresh(item)
    return [_item_to_read(item) for item in items]


@app.delete(
    "/api/events/{event_id}/items/{item_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_item(
    event_id: int,
    item_id: int,
    request: Request,
    session: Session = Depends(get_session),
) -> Response:
    validate_origin(request)
    mutation_guard.check(request)
    _get_authorized_event_or_404(session, event_id, request)
    item = session.get(ListItem, item_id)
    if item is None or item.event_id != event_id:
        raise HTTPException(status_code=404, detail="Artículo no encontrado.")
    session.delete(item)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.get("/api/events/{event_id}/settlement", response_model=SettlementResponse)
def get_settlement(
    event_id: int,
    request: Request,
    session: Session = Depends(get_session),
) -> SettlementResponse:
    event = _get_authorized_event_or_404(session, event_id, request)
    participants = session.exec(
        select(Participant).where(Participant.event_id == event_id).order_by(Participant.id)
    ).all()
    items = session.exec(
        select(ListItem).where(
            ListItem.event_id == event_id,
            ListItem.purchased == True,  # noqa: E712
            ListItem.item_type != "bring",
        )
    ).all()
    payments = session.exec(
        select(SettlementPayment)
        .where(SettlementPayment.event_id == event_id)
        .order_by(SettlementPayment.created_at.desc(), SettlementPayment.id.desc())
    ).all()

    p_map = {p.id: p for p in participants}

    result = compute_settlement(
        participants=[ParticipantInfo(id=p.id, name=p.name, color=p.color) for p in participants],
        expenses=[
            (item.paid_by_id, item.amount_cents, _parse_split_ids(item.split_between_json))
            for item in items
        ],
        payments=[(pmt.from_id, pmt.to_id, pmt.amount_cents) for pmt in payments],
        expense_labels=[(item.title, item.purchase_group_label) for item in items],
    )

    return SettlementResponse(
        event_id=event.id,
        currency=event.currency,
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
                id=pmt.id,
                from_id=pmt.from_id,
                from_name=p_map[pmt.from_id].name,
                from_color=p_map[pmt.from_id].color,
                to_id=pmt.to_id,
                to_name=p_map[pmt.to_id].name,
                to_color=p_map[pmt.to_id].color,
                amount_cents=pmt.amount_cents,
                created_at=pmt.created_at,
            )
            for pmt in payments
            if pmt.from_id in p_map and pmt.to_id in p_map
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
    session: Session = Depends(get_session),
) -> SettlementPaymentRead:
    validate_origin(request)
    mutation_guard.check(request)
    _get_authorized_event_or_404(session, event_id, request)
    existing_payments = session.exec(
        select(SettlementPayment).where(SettlementPayment.event_id == event_id)
    ).all()
    if len(existing_payments) >= MAX_PAYMENTS_PER_EVENT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Límite máximo de {MAX_PAYMENTS_PER_EVENT} pagos por evento.",
        )
    _validate_participant_in_event(session, event_id, payload.from_id)
    _validate_participant_in_event(session, event_id, payload.to_id)
    if payload.from_id == payload.to_id:
        raise HTTPException(status_code=400, detail="El pagador y el receptor deben ser distintos.")

    pmt = SettlementPayment(
        event_id=event_id,
        from_id=payload.from_id,
        to_id=payload.to_id,
        amount_cents=payload.amount_cents,
    )
    session.add(pmt)
    session.commit()
    session.refresh(pmt)

    sender = session.get(Participant, pmt.from_id)
    receiver = session.get(Participant, pmt.to_id)
    return SettlementPaymentRead(
        id=pmt.id,
        from_id=pmt.from_id,
        from_name=sender.name if sender else "",
        from_color=sender.color if sender else "#3B6E4C",
        to_id=pmt.to_id,
        to_name=receiver.name if receiver else "",
        to_color=receiver.color if receiver else "#3B6E4C",
        amount_cents=pmt.amount_cents,
        created_at=pmt.created_at,
    )


@app.delete(
    "/api/events/{event_id}/settlement/payments/{payment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_settlement_payment(
    event_id: int,
    payment_id: int,
    request: Request,
    session: Session = Depends(get_session),
) -> Response:
    validate_origin(request)
    mutation_guard.check(request)
    _get_authorized_event_or_404(session, event_id, request)
    pmt = session.get(SettlementPayment, payment_id)
    if pmt is None or pmt.event_id != event_id:
        raise HTTPException(status_code=404, detail="Pago no encontrado.")
    session.delete(pmt)
    session.commit()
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

