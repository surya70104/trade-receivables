"""Engagements, their years, book balances and the bill list."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from oak_receivables.errors import Conflict, NotFound
from oak_receivables.models import (
    Bill,
    BookBalance,
    Engagement,
    PaperSignature,
    Party,
    Period,
    Upload,
)
from oak_receivables.schemas.engagements import (
    BillOut,
    BillPage,
    EngagementCreate,
    EngagementOut,
    PeriodKind,
    PeriodOut,
)
from oak_receivables.services.history import record_balance

LOCKED = (
    "This paper is approved and locked, so nothing can be changed. Unlock it on the working "
    "paper screen (with a name and a reason) to change anything."
)
# The newest signature, if it is one of these, locks the engagement.
LOCKING_ACTIONS = ("approved", "quality_approved")


def uploaded_file_name(session: Session, engagement_id: uuid.UUID) -> str | None:
    """The name of the saved bills file, or None when nothing has been uploaded."""
    return session.scalar(
        select(Upload.file_name).where(Upload.engagement_id == engagement_id).limit(1)
    )


def is_locked(session: Session, engagement_id: uuid.UUID) -> bool:
    """Read-only once the reviewer (or the quality reviewer) has approved. A later unlock,
    or a return, ends it. Only the newest signature counts."""
    newest = session.scalar(
        select(PaperSignature.action)
        .where(PaperSignature.engagement_id == engagement_id)
        .order_by(PaperSignature.id.desc())
        .limit(1)
    )
    return newest in LOCKING_ACTIONS


def get_engagement(
    session: Session,
    engagement_id: uuid.UUID,
    *,
    lock: bool = False,
    hold: bool = False,
    signing: bool = False,
) -> Engagement:
    """``lock``: for saving; one at a time. ``hold``: for reading several things that must
    belong to one moment; readers share it and saving waits. Both last until the database
    transaction ends. ``signing``: for the signature steps, which are allowed on a locked
    paper; every other change is refused while it is locked."""
    query = select(Engagement).where(Engagement.id == engagement_id)
    if lock:
        query = query.with_for_update()
    elif hold:
        query = query.with_for_update(read=True)
    engagement = session.scalars(query).one_or_none()
    if engagement is None:
        raise NotFound("There is no engagement with that id.")
    if lock and not signing and is_locked(session, engagement_id):
        raise Conflict(LOCKED)
    return engagement


def periods_of(session: Session, engagement_id: uuid.UUID) -> dict[str, Period]:
    query = select(Period).where(Period.engagement_id == engagement_id)
    return {period.kind: period for period in session.scalars(query)}


def describe(session: Session, engagement: Engagement) -> EngagementOut:
    periods = periods_of(session, engagement.id)
    balances = {
        balance.period_id: balance.amount
        for balance in session.scalars(
            select(BookBalance).where(BookBalance.period_id.in_([p.id for p in periods.values()]))
        )
    }
    return EngagementOut(
        id=engagement.id,
        reference=engagement.reference,
        client_name=engagement.client_name,
        client_address=engagement.client_address,
        audit_type=engagement.audit_type,
        periods=[
            PeriodOut(
                kind=kind,
                reporting_date=periods[kind].reporting_date,
                book_balance=_money(balances.get(periods[kind].id)),
            )
            for kind in ("current", "prior")
            if kind in periods
        ],
    )


def _money(amount: Decimal | None) -> Decimal | None:
    return None if amount is None else amount.quantize(Decimal("0.01"))


def create_engagement(session: Session, data: EngagementCreate) -> Engagement:
    if session.scalar(select(Engagement.id).where(Engagement.reference == data.reference)):
        raise Conflict("An engagement with this reference already exists.")
    engagement = Engagement(
        reference=data.reference,
        client_name=data.client_name,
        client_address=data.client_address,
        audit_type=data.audit_type,
    )
    session.add(engagement)
    session.flush()
    session.add(
        Period(
            engagement_id=engagement.id,
            kind="current",
            reporting_date=data.current_reporting_date,
        )
    )
    if data.prior_reporting_date is not None:
        session.add(
            Period(
                engagement_id=engagement.id,
                kind="prior",
                reporting_date=data.prior_reporting_date,
            )
        )
    session.flush()
    return engagement


def list_engagements(session: Session) -> Sequence[Engagement]:
    return session.scalars(select(Engagement).order_by(Engagement.reference)).all()


def set_book_balance(
    session: Session,
    engagement_id: uuid.UUID,
    kind: PeriodKind,
    amount: Decimal,
    recorded_by: str,
) -> Engagement:
    engagement = get_engagement(session, engagement_id, lock=True)
    period = periods_of(session, engagement_id).get(kind)
    if period is None:
        raise NotFound(f"This engagement has no {kind} year.")
    balance = session.scalars(
        select(BookBalance).where(BookBalance.period_id == period.id)
    ).one_or_none()
    record_balance(
        session, period.id, None if balance is None else balance.amount, amount, recorded_by
    )
    if balance is None:
        session.add(BookBalance(period_id=period.id, amount=amount))
    else:
        balance.amount = amount
    session.flush()
    return engagement


def list_bills(
    session: Session,
    engagement_id: uuid.UUID,
    kind: PeriodKind,
    limit: int,
    offset: int,
    party_code: str | None = None,
) -> BillPage:
    get_engagement(session, engagement_id)
    period = periods_of(session, engagement_id).get(kind)
    if period is None:
        raise NotFound(f"This engagement has no {kind} year.")
    wanted = [Bill.period_id == period.id]
    if party_code is not None:
        wanted.append(Bill.party_code == party_code)
    total = session.scalar(select(func.count()).select_from(Bill).where(*wanted))
    rows = session.execute(
        select(Bill, Party.name)
        .outerjoin(Party, Party.id == Bill.party_id)
        .where(*wanted)
        .order_by(Bill.party_code, Bill.bill_date.nulls_last(), Bill.bill_number, Bill.id)
        .limit(limit)
        .offset(offset)
    ).all()
    return BillPage(
        total=total or 0,
        limit=limit,
        offset=offset,
        bills=[
            BillOut(
                id=bill.id,
                party_code=bill.party_code,
                party_name=name,
                in_customer_list=bill.party_id is not None,
                ledger=bill.ledger,
                bill_number=bill.bill_number,
                bill_date=bill.bill_date,
                amount=bill.amount.quantize(Decimal("0.01")),
                due_date=bill.due_date,
                no_due_date_agreed=bill.no_due_date_agreed,
                transaction_date=bill.transaction_date,
                current_status=bill.current_status,
                unbilled=bill.unbilled,
                disputed=bill.disputed,
                credit_quality=bill.credit_quality,
                secured=bill.secured,
                nature=bill.nature,
                description=bill.description,
            )
            for bill, name in rows
        ],
    )
