"""The paper reads the bills once while it is built. That must never show old figures or
change what the paper says."""

from __future__ import annotations

import contextlib
import uuid
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection
from sqlalchemy.orm import Session

from oak_receivables.services import paper as paper_service
from oak_receivables.services import register
from tests.test_api_paper import engagement_with_bills, paper
from tests.test_api_upload import client  # noqa: F401  (client is a fixture)
from tests.test_pass_a1_reconciliation import balance


def test_the_paper_is_the_same_with_and_without_reading_once(
    client: TestClient,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engagement = engagement_with_bills(client)
    once = paper(client, engagement)

    @contextlib.contextmanager
    def every_time(session: Session) -> Iterator[None]:
        yield

    monkeypatch.setattr(paper_service, "bills_read_once", every_time)

    again = paper(client, engagement)

    assert again["content"] == once["content"]
    assert again["content_hash"] == once["content_hash"]


def test_the_bills_are_forgotten_when_the_report_ends(
    client: TestClient,  # noqa: F811
    app_connection: Connection,
) -> None:
    engagement = uuid.UUID(engagement_with_bills(client))
    with Session(app_connection, join_transaction_mode="create_savepoint") as session:
        with register.bills_read_once(session):
            first = register.load_years(session, engagement)
            second = register.load_years(session, engagement)
            assert first == second and first is not second
            assert engagement in session.info[register.REMEMBERED]
        assert register.REMEMBERED not in session.info


def test_the_bills_are_forgotten_even_if_the_report_fails(
    client: TestClient,  # noqa: F811
    app_connection: Connection,
) -> None:
    with Session(app_connection, join_transaction_mode="create_savepoint") as session:
        with pytest.raises(RuntimeError), register.bills_read_once(session):
            raise RuntimeError("made-up failure")
        assert register.REMEMBERED not in session.info


def test_a_later_change_shows_in_the_next_paper(client: TestClient) -> None:  # noqa: F811
    engagement = engagement_with_bills(client)
    before = paper(client, engagement)

    balance(client, engagement, "123.00")
    after = paper(client, engagement)

    assert before["content_hash"] != after["content_hash"]
    assert after["content"]["header"]["periods"][0]["book_balance"] == "123.00"
