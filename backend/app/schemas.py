from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

ItemType = Literal["buy", "bring"]
MAX_AMOUNT_CENTS = 10_000_000  # 100.000,00 €


class ParticipantCreate(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    color: str | None = Field(default=None, max_length=16)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El nombre no puede estar vacío.")
        return cleaned


class ParticipantRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_id: int
    name: str
    color: str
    created_at: datetime


class ListItemCreate(BaseModel):
    title: str = Field(min_length=1, max_length=140)
    item_type: ItemType = "buy"
    category: str = Field(default="Comida", max_length=40)
    quantity: str = Field(default="", max_length=40)
    notes: str = Field(default="", max_length=300)
    assigned_to_id: int | None = None
    purchased: bool = False
    paid_by_id: int | None = None
    amount_cents: int = Field(default=0, ge=0, le=MAX_AMOUNT_CENTS)
    split_between_ids: list[int] | None = Field(default=None, max_length=50)

    @field_validator("title")
    @classmethod
    def strip_title(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El artículo no puede estar vacío.")
        return cleaned


class ListItemUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=140)
    item_type: ItemType | None = None
    category: str | None = Field(default=None, max_length=40)
    quantity: str | None = Field(default=None, max_length=40)
    notes: str | None = Field(default=None, max_length=300)
    assigned_to_id: int | None = None
    purchased: bool | None = None
    paid_by_id: int | None = None
    amount_cents: int | None = Field(default=None, ge=0, le=MAX_AMOUNT_CENTS)
    split_between_ids: list[int] | None = Field(default=None, max_length=50)

    @field_validator("title")
    @classmethod
    def strip_optional_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El artículo no puede estar vacío.")
        return cleaned


class ListItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_id: int
    title: str
    item_type: ItemType = "buy"
    category: str
    quantity: str
    notes: str
    assigned_to_id: int | None
    purchased: bool
    paid_by_id: int | None
    amount_cents: int
    purchase_group_id: str | None = None
    purchase_group_label: str | None = None
    split_between_ids: list[int] | None = None
    created_at: datetime


class BulkPurchaseCreate(BaseModel):
    item_ids: list[int] = Field(min_length=1, max_length=100)
    paid_by_id: int | None = None
    amount_cents: int = Field(ge=0, le=MAX_AMOUNT_CENTS)
    group_label: str = Field(default="", max_length=60)
    split_between_ids: list[int] | None = Field(default=None, max_length=50)
    item_amounts_cents: dict[int, int] | None = None
    item_split_between_ids: dict[int, list[int] | None] | None = None

    @field_validator("item_amounts_cents")
    @classmethod
    def validate_item_amounts(cls, value: dict[int, int] | None) -> dict[int, int] | None:
        if value is None:
            return None
        for amount in value.values():
            if amount < 0 or amount > MAX_AMOUNT_CENTS:
                raise ValueError("El importe de cada artículo debe estar entre 0 y 100.000,00 €.")
        return value


class EventCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=400)
    currency: str = Field(default="EUR", max_length=3)
    participants: list[str] = Field(default_factory=list, max_length=50)
    website: str = Field(default="", max_length=200)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El nombre del evento no puede estar vacío.")
        return cleaned


class EventUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=400)
    currency: str | None = Field(default=None, max_length=3)

    @field_validator("name")
    @classmethod
    def strip_optional_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El nombre del evento no puede estar vacío.")
        return cleaned


class EventLookupRequest(BaseModel):
    codes: list[str] = Field(default_factory=list, max_length=100)


class EventSummary(BaseModel):
    id: int
    name: str
    description: str
    currency: str
    share_code: str
    is_demo: bool = False
    created_at: datetime
    participant_count: int
    item_count: int
    purchased_count: int
    total_cents: int


class EventDetail(BaseModel):
    id: int
    name: str
    description: str
    currency: str
    share_code: str
    is_demo: bool = False
    created_at: datetime
    participants: list[ParticipantRead]
    items: list[ListItemRead]


class ShareBreakdownItem(BaseModel):
    label: str
    amount_cents: int
    group_label: str | None = None


class ParticipantBalance(BaseModel):
    participant_id: int
    name: str
    color: str
    paid_cents: int
    share_cents: int
    net_cents: int
    breakdown: list[ShareBreakdownItem] = Field(default_factory=list)


class TransferInstruction(BaseModel):
    from_id: int
    from_name: str
    from_color: str
    to_id: int
    to_name: str
    to_color: str
    amount_cents: int


class SettlementPaymentCreate(BaseModel):
    from_id: int
    to_id: int
    amount_cents: int = Field(ge=1, le=MAX_AMOUNT_CENTS)


class SettlementPaymentRead(BaseModel):
    id: int
    from_id: int
    from_name: str
    from_color: str
    to_id: int
    to_name: str
    to_color: str
    amount_cents: int
    created_at: datetime


class SettlementResponse(BaseModel):
    event_id: int
    currency: str
    total_cents: int
    participant_count: int
    average_share_cents: int
    unassigned_expense_cents: int
    algorithm: str
    balances: list[ParticipantBalance]
    transfers: list[TransferInstruction]
    payments: list[SettlementPaymentRead] = Field(default_factory=list)
