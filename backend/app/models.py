import secrets
from datetime import datetime, timezone

from sqlmodel import Field, Relationship, SQLModel

PARTICIPANT_PALETTE = [
    "#3B6E4C",  # olive
    "#C8643B",  # terracotta
    "#3D6B8E",  # slate blue
    "#B8860B",  # ochre
    "#7A4E7A",  # plum
    "#2F7F7F",  # teal
    "#A64B5E",  # berry
    "#6B705C",  # sage
]


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def generate_share_code() -> str:
    return secrets.token_urlsafe(6).replace("-", "").replace("_", "")[:8].upper()


class Event(SQLModel, table=True):
    __tablename__ = "events"

    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(min_length=1, max_length=120, index=True)
    description: str = Field(default="", max_length=400)
    currency: str = Field(default="EUR", max_length=3)
    share_code: str = Field(default_factory=generate_share_code, unique=True, index=True, max_length=12)
    created_at: datetime = Field(default_factory=utc_now)

    participants: list["Participant"] = Relationship(
        back_populates="event",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )
    items: list["ListItem"] = Relationship(
        back_populates="event",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )
    payments: list["SettlementPayment"] = Relationship(
        back_populates="event",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )


class Participant(SQLModel, table=True):
    __tablename__ = "participants"

    id: int | None = Field(default=None, primary_key=True)
    event_id: int = Field(foreign_key="events.id", index=True)
    name: str = Field(min_length=1, max_length=60)
    color: str = Field(default="#3B6E4C", max_length=16)
    created_at: datetime = Field(default_factory=utc_now)

    event: Event | None = Relationship(back_populates="participants")


class ListItem(SQLModel, table=True):
    __tablename__ = "list_items"

    id: int | None = Field(default=None, primary_key=True)
    event_id: int = Field(foreign_key="events.id", index=True)
    title: str = Field(min_length=1, max_length=140)
    item_type: str = Field(default="buy", max_length=16)
    category: str = Field(default="Comida", max_length=40)
    quantity: str = Field(default="", max_length=40)
    notes: str = Field(default="", max_length=300)
    assigned_to_id: int | None = Field(default=None, foreign_key="participants.id")
    purchased: bool = Field(default=False)
    paid_by_id: int | None = Field(default=None, foreign_key="participants.id")
    amount_cents: int = Field(default=0, ge=0)
    purchase_group_id: str | None = Field(default=None, max_length=24)
    purchase_group_label: str | None = Field(default=None, max_length=60)
    split_between_json: str | None = Field(default=None, max_length=1000)
    created_at: datetime = Field(default_factory=utc_now)

    event: Event | None = Relationship(back_populates="items")


class SettlementPayment(SQLModel, table=True):
    __tablename__ = "settlement_payments"

    id: int | None = Field(default=None, primary_key=True)
    event_id: int = Field(foreign_key="events.id", index=True)
    from_id: int = Field(foreign_key="participants.id")
    to_id: int = Field(foreign_key="participants.id")
    amount_cents: int = Field(ge=1)
    created_at: datetime = Field(default_factory=utc_now)

    event: Event | None = Relationship(back_populates="payments")
