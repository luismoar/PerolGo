from sqlmodel import Session, select

from .models import PARTICIPANT_PALETTE, Event, ListItem, Participant


def seed_demo_data(session: Session) -> None:
    existing = session.exec(select(Event)).first()
    if existing is not None:
        return

    event = Event(
        name="Picnic en el Parque",
        description="Lista compartida y gastos del domingo con el grupo.",
        currency="EUR",
    )
    session.add(event)
    session.commit()
    session.refresh(event)

    names = ["Juan", "Pilar", "Marta", "Carlos", "Lucía", "Diego", "Sofía"]
    participants: dict[str, Participant] = {}
    for index, name in enumerate(names):
        participant = Participant(
            event_id=event.id,
            name=name,
            color=PARTICIPANT_PALETTE[index % len(PARTICIPANT_PALETTE)],
        )
        session.add(participant)
        session.flush()
        participants[name] = participant

    demo_items = [
        ListItem(
            event_id=event.id,
            title="Carne para la barbacoa",
            category="Comida",
            quantity="4 kg",
            notes="Secreto, chorizo y pollo marinado",
            assigned_to_id=participants["Juan"].id,
            purchased=True,
            paid_by_id=participants["Juan"].id,
            amount_cents=10000,
        ),
        ListItem(
            event_id=event.id,
            title="Refrescos y hielo",
            category="Bebida",
            quantity="3 packs + 2 bolsas",
            notes="Sin azúcar y agua con gas",
            assigned_to_id=participants["Pilar"].id,
            purchased=True,
            paid_by_id=participants["Pilar"].id,
            amount_cents=5000,
        ),
        ListItem(
            event_id=event.id,
            title="Pan de pueblo y patatas",
            category="Comida",
            quantity="4 barras",
            notes="Pasar por la panadería antes de salir",
            assigned_to_id=participants["Marta"].id,
            purchased=False,
            paid_by_id=None,
            amount_cents=0,
        ),
        ListItem(
            event_id=event.id,
            title="Platos, vasos y servilletas",
            category="Menaje",
            quantity="1 pack grande",
            notes="Preferiblemente compostables",
            assigned_to_id=participants["Carlos"].id,
            purchased=False,
            paid_by_id=None,
            amount_cents=0,
        ),
        ListItem(
            event_id=event.id,
            title="Fruta fresca y postre",
            category="Comida",
            quantity="2 piezas",
            notes="Sandía y melón",
            assigned_to_id=None,
            purchased=False,
            paid_by_id=None,
            amount_cents=0,
        ),
    ]
    session.add_all(demo_items)
    session.commit()
