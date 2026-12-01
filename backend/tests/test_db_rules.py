"""The rules the database itself enforces. Needs the test database."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import Connection, Table, delete, insert, inspect, select, text, update
from sqlalchemy.exc import IntegrityError, ProgrammingError

from oak_receivables.db import Base
from oak_receivables.models import Bill, BookBalance, Engagement, Party, Period, Upload
from tests.conftest import ALEMBIC_INI

TABLES = {
    "engagement",
    "period",
    "party",
    "upload",
    "bill",
    "book_balance",
    "engagement_setting",
    "exception_response",
    "confirmation",
    "confirmation_entry",
    "procedure_card",
    "procedure_version",
    "evidence_file",
    "paper_text",
    "paper_signature",
    "reconciliation_reason",
    "confirmation_selection",
    "book_balance_change",
    "setting_change",
}


def add(connection: Connection, model: type[Base], **values: Any) -> uuid.UUID:
    table = model.__table__
    assert isinstance(table, Table)
    row_id = connection.execute(insert(table).values(**values).returning(table.c.id)).scalar_one()
    assert isinstance(row_id, uuid.UUID)
    return row_id


def make_engagement(connection: Connection) -> dict[str, uuid.UUID]:
    engagement = add(
        connection, Engagement, reference=f"TEST-{uuid.uuid4()}", client_name="Made-up Client"
    )
    return {
        "engagement": engagement,
        "period": add(
            connection,
            Period,
            engagement_id=engagement,
            kind="current",
            reporting_date=date(2026, 3, 31),
        ),
        "party": add(connection, Party, engagement_id=engagement, code="C001", name="Customer"),
        "upload": add(connection, Upload, engagement_id=engagement, file_name="made-up.xlsx"),
    }


def bill_values(ids: dict[str, uuid.UUID], **changes: Any) -> dict[str, Any]:
    values: dict[str, Any] = {
        "engagement_id": ids["engagement"],
        "period_id": ids["period"],
        "upload_id": ids["upload"],
        "party_id": ids["party"],
        "party_code": "C001",
        "ledger": "Sundry Debtors",
        "bill_number": "INV-1",
        "bill_date": date(2025, 4, 15),
        "amount": Decimal("1234.56"),
    }
    return {**values, **changes}


def refused(connection: Connection, rule: str, model: type[Base], **values: Any) -> None:
    """The insert fails, and fails because of the named rule."""
    savepoint = connection.begin_nested()
    with pytest.raises(IntegrityError) as caught:
        add(connection, model, **values)
    savepoint.rollback()
    assert rule in str(caught.value.orig)


def test_a_bill_is_saved_with_its_exact_amount(owner_connection: Connection) -> None:
    ids = make_engagement(owner_connection)
    bill = add(owner_connection, Bill, **bill_values(ids, amount=Decimal("9999999999999999.99")))

    amount = owner_connection.execute(select(Bill.amount).where(Bill.id == bill)).scalar_one()

    assert amount == Decimal("9999999999999999.99")


@pytest.mark.parametrize("amount", ["-500.00", "0", "10.5"])
def test_credit_zero_and_short_amounts_are_kept(owner_connection: Connection, amount: str) -> None:
    ids = make_engagement(owner_connection)

    add(owner_connection, Bill, **bill_values(ids, amount=Decimal(amount)))


@pytest.mark.parametrize("amount", ["1.005", "10000000000000000", "NaN", "Infinity"])
def test_inexact_or_impossible_amounts_are_refused(
    owner_connection: Connection, amount: str
) -> None:
    ids = make_engagement(owner_connection)

    refused(
        owner_connection, "amount_exact_money", Bill, **bill_values(ids, amount=Decimal(amount))
    )
    refused(
        owner_connection,
        "amount_exact_money",
        BookBalance,
        period_id=ids["period"],
        amount=Decimal(amount),
    )


def test_undated_unmatched_and_duplicate_bills_are_saved(owner_connection: Connection) -> None:
    ids = make_engagement(owner_connection)

    add(owner_connection, Bill, **bill_values(ids, bill_date=None, ledger=None, bill_number=None))
    add(owner_connection, Bill, **bill_values(ids, party_id=None, party_code="NOT-IN-MASTER"))
    add(owner_connection, Bill, **bill_values(ids))
    add(owner_connection, Bill, **bill_values(ids))


def test_a_linked_customer_must_exist_and_match(owner_connection: Connection) -> None:
    ids = make_engagement(owner_connection)

    refused(owner_connection, "fk_bill_party", Bill, **bill_values(ids, party_id=uuid.uuid4()))
    refused(owner_connection, "fk_bill_party", Bill, **bill_values(ids, party_code="C999"))


@pytest.mark.parametrize(
    ("part", "rule"),
    [("period", "fk_bill_period"), ("party", "fk_bill_party"), ("upload", "fk_bill_upload")],
)
def test_a_bill_cannot_use_another_engagements_records(
    owner_connection: Connection, part: str, rule: str
) -> None:
    ours, theirs = make_engagement(owner_connection), make_engagement(owner_connection)

    refused(owner_connection, rule, Bill, **bill_values(ours, **{f"{part}_id": theirs[part]}))


def test_one_current_and_one_prior_period(owner_connection: Connection) -> None:
    ids = make_engagement(owner_connection)
    base = {"engagement_id": ids["engagement"], "reporting_date": date(2025, 3, 31)}

    add(owner_connection, Period, kind="prior", **base)
    refused(owner_connection, "uq_period_engagement_id_kind", Period, kind="current", **base)
    refused(owner_connection, "uq_period_engagement_id_kind", Period, kind="prior", **base)
    refused(owner_connection, "ck_period_kind_valid", Period, kind="other", **base)


def test_customer_codes_are_unique_within_an_engagement(owner_connection: Connection) -> None:
    first = make_engagement(owner_connection)
    make_engagement(owner_connection)  # the same code in another engagement is allowed

    refused(
        owner_connection,
        "uq_party_engagement_id_code",
        Party,
        engagement_id=first["engagement"],
        code="C001",
        name="Again",
    )


def test_one_book_balance_per_period(owner_connection: Connection) -> None:
    ids = make_engagement(owner_connection)
    add(owner_connection, BookBalance, period_id=ids["period"], amount=Decimal("100"))

    refused(
        owner_connection,
        "uq_book_balance_period_id",
        BookBalance,
        period_id=ids["period"],
        amount=Decimal("200"),
    )


def test_required_text_cannot_be_blank(owner_connection: Connection) -> None:
    ids = make_engagement(owner_connection)

    refused(owner_connection, "reference_not_blank", Engagement, reference=" ", client_name="X")
    refused(
        owner_connection,
        "name_not_blank",
        Party,
        engagement_id=ids["engagement"],
        code="C002",
        name="  ",
    )
    refused(
        owner_connection,
        "party_code_not_blank",
        Bill,
        **bill_values(ids, party_code=" ", party_id=None),
    )


def test_records_in_use_cannot_be_deleted(owner_connection: Connection) -> None:
    ids = make_engagement(owner_connection)
    add(owner_connection, Bill, **bill_values(ids))

    for model, key in ((Party, "party"), (Period, "period"), (Engagement, "engagement")):
        savepoint = owner_connection.begin_nested()
        with pytest.raises(IntegrityError):
            owner_connection.execute(delete(model).where(model.id == ids[key]))
        savepoint.rollback()


def test_the_app_role_can_read_add_and_change(app_connection: Connection) -> None:
    ids = make_engagement(app_connection)
    add(app_connection, Bill, **bill_values(ids))
    balance = add(app_connection, BookBalance, period_id=ids["period"], amount=Decimal("100"))

    # A book balance is the one record of these that the app corrects.
    app_connection.execute(
        update(BookBalance).where(BookBalance.id == balance).values(amount=Decimal("200"))
    )

    amount = app_connection.execute(
        select(BookBalance.amount).where(BookBalance.id == balance)
    ).scalar_one()
    assert amount == Decimal("200")


@pytest.mark.parametrize(
    "statement",
    [
        "DELETE FROM bill",
        "TRUNCATE bill",
        "DROP TABLE bill",
        "ALTER TABLE bill ADD COLUMN extra text",
        "CREATE TABLE extra (id int)",
    ],
)
def test_the_app_role_cannot_delete_or_change_structure(
    app_connection: Connection, statement: str
) -> None:
    with pytest.raises(ProgrammingError) as caught:
        app_connection.execute(text(statement))

    assert getattr(caught.value.orig, "sqlstate", None) == "42501"  # insufficient privilege


def test_the_migration_matches_the_models(owner_connection: Connection) -> None:
    context = MigrationContext.configure(owner_connection, opts={"compare_type": True})

    assert compare_metadata(context, Base.metadata) == []


def test_the_migration_can_be_undone_and_redone(owner_connection: Connection) -> None:
    # Runs inside the test's transaction, which is rolled back: nothing is really dropped.
    config = Config(str(ALEMBIC_INI))
    config.attributes["skip_logging_config"] = True
    config.attributes["connection"] = owner_connection

    command.downgrade(config, "base")
    assert not TABLES & set(inspect(owner_connection).get_table_names())

    command.upgrade(config, "head")
    assert TABLES <= set(inspect(owner_connection).get_table_names())
