"""Requests and responses for SA 505 confirmations. Money travels as text."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    StrictBool,
    StrictStr,
    StringConstraints,
    field_validator,
    model_validator,
)

from oak_receivables.schemas.checks import Note
from oak_receivables.schemas.engagements import Label
from oak_receivables.services.confirmation_rules import (
    ASKS_NECESSARY,
    OUTCOMES,
    SENDING,
    Action,
    Status,
)
from oak_receivables.services.values import read_amount

CONFIRMATION_STATUS_NOTE = (
    "provisional: the statuses and steps are not confirmed by a CA. The app records "
    "requests and replies; it does not send them."
)
Show = Literal["all", "selected", "needs_work"]


Method = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class SelectionSave(BaseModel):
    """Why the customer is confirmed and how it was picked. Both are the auditor's own
    words: no list of methods is assumed."""

    model_config = ConfigDict(extra="forbid")

    selection_reason: Note
    selection_method: Method

    @field_validator("selection_reason", "selection_method")
    @classmethod
    def _text_storable(cls, value: str) -> str:
        if "\x00" in value:
            raise ValueError("contains a character that cannot be stored")
        return value


class ConfirmationAdd(SelectionSave):
    party_code: Label


class SelectionOut(BaseModel):
    reason: str
    method: str
    recorded_at: datetime


class EntrySave(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Action
    happened_on: date
    note: Note
    outcome: str | None = None
    # The balance as the customer gives it. Text only, so paise cannot be lost.
    amount: StrictStr | None = None
    # Did the reply come in writing straight to the auditor?
    direct: StrictBool | None = None
    reply_necessary: StrictBool | None = None
    control_confirmed: StrictBool | None = None

    @field_validator("note")
    @classmethod
    def _storable(cls, value: str) -> str:
        if "\x00" in value:
            raise ValueError("contains a character that cannot be stored")
        return value

    @field_validator("amount")
    @classmethod
    def _exact(cls, value: str | None) -> str | None:
        if value is not None:
            read_amount(value)
        return value

    @model_validator(mode="after")
    def _fields_fit_the_action(self) -> EntrySave:
        outcomes = OUTCOMES.get(self.action)
        if outcomes is None and self.outcome is not None:
            raise ValueError("this step takes no result")
        if outcomes is not None and self.outcome not in outcomes:
            raise ValueError(f"choose a result: {' or '.join(outcomes)}")
        wanted = {
            "the balance the customer gave": (self.amount, self.action == "reply"),
            "whether the reply came in writing straight to you": (
                self.direct,
                self.action == "reply",
            ),
            "whether a positive reply is necessary": (
                self.reply_necessary,
                self.action in ASKS_NECESSARY,
            ),
            "your confirmation that you control the request": (
                self.control_confirmed,
                self.action in SENDING,
            ),
        }
        for name, (value, applies) in wanted.items():
            if applies and value is None:
                raise ValueError(f"give {name}")
            if not applies and value is not None:
                raise ValueError(f"this step does not take {name}")
        if self.control_confirmed is False:
            raise ValueError(
                "a request can be recorded only when you control it: you chose what is asked "
                "and whom, checked the address, send it yourself, and the reply comes "
                "directly to you (SA 505 paragraph 7)"
            )
        return self

    def decimal(self) -> Decimal | None:
        return None if self.amount is None else read_amount(self.amount)


class EntryOut(BaseModel):
    action: Action
    happened_on: date
    note: str
    outcome: str | None
    amount: Decimal | None
    direct: bool | None
    reply_necessary: bool | None
    recorded_at: datetime


class ConfirmationOut(BaseModel):
    id: uuid.UUID
    # None only for a choice made before reasons were recorded.
    selection: SelectionOut | None = None
    # The customer's net total of saved bills when chosen.
    book_amount: Decimal
    status: Status
    needs_work: bool
    reply_necessary: bool | None
    replied_amount: Decimal | None
    # The customer's figure minus the books.
    difference: Decimal | None
    alerts: list[str]
    allowed_actions: list[Action]
    # Newest first.
    history: list[EntryOut]


class CustomerConfirmation(BaseModel):
    party_code: str
    party_name: str | None
    in_customer_list: bool
    bills: int
    positive: Decimal
    credit: Decimal
    net: Decimal
    # None when the customer has not been chosen.
    confirmation: ConfirmationOut | None


class ConfirmationSummary(BaseModel):
    # All cover every current-year customer, whatever the page or filter shows.
    customers: int
    chosen: int
    needs_work: int
    by_status: dict[str, int]
    # How much of the positive customer net totals the chosen customers make up.
    # Being chosen is not the same as being confirmed.
    chosen_positive_net: Decimal
    positive_net_total: Decimal
    chosen_percent: Decimal | None


class ConfirmationPage(BaseModel):
    status: str = CONFIRMATION_STATUS_NOTE
    reporting_date: date
    summary: ConfirmationSummary
    total: int
    limit: int
    offset: int
    customers: list[CustomerConfirmation]
