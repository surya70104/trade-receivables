"""Choosing customers for confirmation and recording what happens (stage 6, DEC-27).

Customers are the same ones the ageing and customer summary use: every customer code on the
current year's bills, listed or not. Nothing is sent from here, no address is stored, and no
amount or ageing figure is changed."""

from __future__ import annotations

import uuid
from collections import Counter
from collections.abc import Iterable
from datetime import date
from decimal import Decimal
from typing import cast

from sqlalchemy import select
from sqlalchemy.orm import Session

from oak_receivables.errors import Conflict, NotFound
from oak_receivables.limits import MAX_CONFIRMATION_ENTRIES
from oak_receivables.models import (
    Confirmation,
    ConfirmationEntry,
    ConfirmationSelection,
    Period,
)
from oak_receivables.schemas.confirmations import (
    ConfirmationAdd,
    ConfirmationOut,
    ConfirmationPage,
    ConfirmationSummary,
    CustomerConfirmation,
    EntryOut,
    EntrySave,
    SelectionOut,
    SelectionSave,
    Show,
)
from oak_receivables.services.confirmation_rules import Action, Step, evaluate
from oak_receivables.services.engagements import get_engagement, periods_of
from oak_receivables.services.party_summary import (
    ZERO,
    Amounts,
    load_customers,
    positive_net_total,
    share_of,
)

PAISA = Decimal("0.01")
# Steps that happen to a request after it was sent cannot be dated before it.
AFTER_SENDING = ("follow_up", "reply", "no_reply", "undelivered")


def _entries(
    session: Session, confirmation_ids: Iterable[uuid.UUID]
) -> dict[uuid.UUID, list[ConfirmationEntry]]:
    """Oldest first."""
    wanted = list(confirmation_ids)
    found: dict[uuid.UUID, list[ConfirmationEntry]] = {i: [] for i in wanted}
    if wanted:
        query = (
            select(ConfirmationEntry)
            .where(ConfirmationEntry.confirmation_id.in_(wanted))
            .order_by(ConfirmationEntry.id)
        )
        for row in session.scalars(query):
            found[row.confirmation_id].append(row)
    return found


def _selections(
    session: Session, confirmation_ids: Iterable[uuid.UUID]
) -> dict[uuid.UUID, ConfirmationSelection]:
    wanted = list(confirmation_ids)
    if not wanted:
        return {}
    query = select(ConfirmationSelection).where(ConfirmationSelection.confirmation_id.in_(wanted))
    return {row.confirmation_id: row for row in session.scalars(query)}


def _out(
    row: Confirmation,
    entries: list[ConfirmationEntry],
    selection: ConfirmationSelection | None,
) -> ConfirmationOut:
    book = row.book_amount.quantize(PAISA)
    state = evaluate(
        book,
        [
            Step(
                action=cast(Action, e.action),
                outcome=e.outcome,
                amount=None if e.amount is None else e.amount.quantize(PAISA),
                direct=e.direct,
                reply_necessary=e.reply_necessary,
                request_type=e.request_type,
            )
            for e in entries
        ],
    )
    return ConfirmationOut(
        id=row.id,
        selection=None
        if selection is None
        else SelectionOut(
            reason=selection.reason,
            method=selection.method,
            recorded_by=selection.recorded_by,
            recorded_at=selection.created_at,
        ),
        book_amount=book,
        status=state.status,
        needs_work=state.needs_work,
        request_type=state.request_type,
        reply_necessary=state.reply_necessary,
        replied_amount=state.replied_amount,
        difference=state.difference,
        alerts=list(state.alerts),
        unanswered=state.unanswered,
        necessary_reply_missing=state.necessary_reply_missing,
        allowed_actions=list(state.allowed),
        history=[
            EntryOut.model_validate(
                {
                    "action": e.action,
                    "happened_on": e.happened_on,
                    "note": e.note,
                    "outcome": e.outcome,
                    "amount": None if e.amount is None else e.amount.quantize(PAISA),
                    "direct": e.direct,
                    "reply_necessary": e.reply_necessary,
                    # A request saved without a type was positive: the only kind there was.
                    "request_type": (e.request_type or "positive") if e.action == "sent" else None,
                    "only_substantive": e.only_substantive,
                    "recorded_by": e.recorded_by,
                    "recorded_at": e.created_at,
                }
            )
            for e in reversed(entries)
        ],
    )


def _current_period(session: Session, engagement_id: uuid.UUID) -> Period:
    return periods_of(session, engagement_id)["current"]


def current_confirmations(
    session: Session, engagement_id: uuid.UUID
) -> list[tuple[str, ConfirmationOut]]:
    """(customer code, where it stands) for the current year, by customer code."""
    period = _current_period(session, engagement_id)
    rows = list(
        session.scalars(
            select(Confirmation)
            .where(Confirmation.period_id == period.id)
            .order_by(Confirmation.party_code)
        )
    )
    entries = _entries(session, [row.id for row in rows])
    chosen = _selections(session, [row.id for row in rows])
    return [(row.party_code, _out(row, entries[row.id], chosen.get(row.id))) for row in rows]


def confirmation_page(
    session: Session, engagement_id: uuid.UUID, show: Show, limit: int, offset: int
) -> ConfirmationPage:
    get_engagement(session, engagement_id)
    period = _current_period(session, engagement_id)
    customers = {
        code: (customer, customer.years[period.id])
        for code, customer in load_customers(session, engagement_id).items()
        if period.id in customer.years
    }
    rows = {
        row.party_code: row
        for row in session.scalars(select(Confirmation).where(Confirmation.period_id == period.id))
    }
    entries = _entries(session, [row.id for row in rows.values()])
    selections = _selections(session, [row.id for row in rows.values()])
    made = {code: _out(row, entries[row.id], selections.get(row.id)) for code, row in rows.items()}

    chosen = {code: c for code, c in made.items() if c.status != "withdrawn"}
    positive_total = positive_net_total(a.net for _, a in customers.values())
    nets: list[Amounts] = [customers[code][1] for code in chosen if code in customers]
    chosen_positive = positive_net_total(a.net for a in nets)

    def shown(code: str) -> bool:
        if show == "all":
            return True
        return code in chosen and (show == "selected" or chosen[code].needs_work)

    # The same order as the customer summary: largest net total first, then code.
    ordered = sorted(
        (code for code in customers if shown(code)),
        key=lambda code: (-customers[code][1].net, code),
    )
    return ConfirmationPage(
        reporting_date=period.reporting_date,
        summary=ConfirmationSummary(
            customers=len(customers),
            chosen=len(chosen),
            needs_work=sum(c.needs_work for c in chosen.values()),
            by_status=dict(Counter(c.status for c in made.values())),
            chosen_positive_net=chosen_positive,
            positive_net_total=positive_total,
            chosen_percent=share_of(chosen_positive, positive_total)
            if chosen_positive > ZERO
            else None,
        ),
        total=len(ordered),
        limit=limit,
        offset=offset,
        customers=[
            CustomerConfirmation(
                party_code=code,
                party_name=customers[code][0].name,
                in_customer_list=customers[code][0].in_list,
                bills=customers[code][1].bills,
                positive=customers[code][1].positive,
                credit=customers[code][1].credit,
                net=customers[code][1].net,
                confirmation=made.get(code),
            )
            for code in ordered[offset : offset + limit]
        ],
    )


def add_confirmation(
    session: Session, engagement_id: uuid.UUID, data: ConfirmationAdd
) -> ConfirmationOut:
    # The lock stops two requests from both passing the checks below.
    get_engagement(session, engagement_id, lock=True)
    period = _current_period(session, engagement_id)
    customer = load_customers(session, engagement_id).get(data.party_code)
    if customer is None or period.id not in customer.years:
        raise NotFound("No bill of the current year has this customer code.")
    if session.scalar(
        select(Confirmation.id).where(
            Confirmation.period_id == period.id, Confirmation.party_code == data.party_code
        )
    ):
        raise Conflict("This customer is already on the confirmation list.")
    row = Confirmation(
        engagement_id=engagement_id,
        period_id=period.id,
        party_code=data.party_code,
        book_amount=customer.years[period.id].net,
    )
    session.add(row)
    session.flush()
    selection = _add_selection(session, row.id, data)
    return _out(row, [], selection)


def _add_selection(
    session: Session, confirmation_id: uuid.UUID, data: SelectionSave
) -> ConfirmationSelection:
    selection = ConfirmationSelection(
        confirmation_id=confirmation_id,
        reason=data.selection_reason,
        method=data.selection_method,
        recorded_by=data.recorded_by,
    )
    session.add(selection)
    session.flush()
    return selection


def _confirmation_of(
    session: Session, engagement_id: uuid.UUID, confirmation_id: uuid.UUID
) -> Confirmation:
    row = session.scalars(
        select(Confirmation).where(
            Confirmation.id == confirmation_id, Confirmation.engagement_id == engagement_id
        )
    ).one_or_none()
    if row is None:
        raise NotFound("There is no such confirmation in this engagement.")
    return row


def add_selection(
    session: Session,
    engagement_id: uuid.UUID,
    confirmation_id: uuid.UUID,
    data: SelectionSave,
) -> ConfirmationOut:
    """For a choice made before reasons were recorded. Recorded once only."""
    get_engagement(session, engagement_id, lock=True)
    row = _confirmation_of(session, engagement_id, confirmation_id)
    if row.id in _selections(session, [row.id]):
        raise Conflict("Why and how this customer was chosen is already recorded.")
    selection = _add_selection(session, row.id, data)
    return _out(row, _entries(session, [row.id])[row.id], selection)


def add_entry(
    session: Session,
    engagement_id: uuid.UUID,
    confirmation_id: uuid.UUID,
    data: EntrySave,
    today: date,
) -> ConfirmationOut:
    # The same lock: the step is checked against entries that cannot change underneath it.
    get_engagement(session, engagement_id, lock=True)
    row = session.scalars(
        select(Confirmation).where(
            Confirmation.id == confirmation_id, Confirmation.engagement_id == engagement_id
        )
    ).one_or_none()
    if row is None:
        raise NotFound("There is no such confirmation in this engagement.")
    selection = _selections(session, [row.id]).get(row.id)
    entries = _entries(session, [row.id])[row.id]
    if len(entries) >= MAX_CONFIRMATION_ENTRIES:
        raise Conflict(f"This confirmation has reached {MAX_CONFIRMATION_ENTRIES} entries.")
    if data.action not in _out(row, entries, selection).allowed_actions:
        raise Conflict(
            "This step does not fit where the confirmation stands now. Reload and try again."
        )
    if data.happened_on > today:
        raise Conflict("The date cannot be in the future.")
    sent = [e.happened_on for e in entries if e.action == "sent"]
    if data.action in AFTER_SENDING and sent and data.happened_on < sent[-1]:
        raise Conflict("The date cannot be before the request was sent.")
    session.add(
        ConfirmationEntry(
            confirmation_id=row.id,
            action=data.action,
            happened_on=data.happened_on,
            note=data.note,
            outcome=data.outcome,
            amount=data.decimal(),
            direct=data.direct,
            # Paragraph 13 concerns positive replies, so a negative request needs none.
            reply_necessary=False if data.request_type == "negative" else data.reply_necessary,
            control_confirmed=data.control_confirmed,
            request_type=data.request_type,
            only_substantive=data.only_substantive,
            low_risk_and_controls=data.low_risk_and_controls,
            many_small_similar=data.many_small_similar,
            low_exception_rate=data.low_exception_rate,
            no_reason_to_disregard=data.no_reason_to_disregard,
            recorded_by=data.recorded_by,
        )
    )
    session.flush()
    return _out(row, _entries(session, [row.id])[row.id], selection)
