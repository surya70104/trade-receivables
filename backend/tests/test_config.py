from __future__ import annotations

import traceback

import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import ValidationError

from oak_receivables.config import APP_DATABASE, TEST_DATABASE, Settings, check_database_url

BASE = "postgresql+psycopg://oak_receivables_app:s3cretvalue@localhost:5432/"
ALLOWED = frozenset({APP_DATABASE, TEST_DATABASE})


@pytest.mark.parametrize("database", [APP_DATABASE, TEST_DATABASE])
def test_own_databases_are_accepted(database: str) -> None:
    assert Settings(database_url=BASE + database).database_url == BASE + database


@pytest.mark.parametrize("database", ["oak_binder", "oak_spine", "postgres", ""])
def test_other_databases_are_refused(database: str) -> None:
    with pytest.raises(ValidationError):
        Settings(database_url=BASE + database)


@given(st.from_regex(r"[a-z_]{1,30}", fullmatch=True).filter(lambda n: n not in ALLOWED))
def test_any_other_database_name_is_refused(database: str) -> None:
    with pytest.raises(ValueError, match="never connects"):
        check_database_url(BASE + database, allowed=ALLOWED, name="OAK_DATABASE_URL")


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://user:s3cretvalue@localhost:5432/oak_receivables",
        "postgresql+psycopg://user:s3cretvalue@localhost/oak_receivables",
        "postgresql+psycopg://user:s3cretvalue@localhost:notaport/oak_receivables",
        "s3cretvalue is not a url",
        BASE + "oak_binder",
    ],
)
def test_a_refused_url_never_leaks_the_password(url: str) -> None:
    with pytest.raises(ValidationError) as caught:
        Settings(database_url=url)

    shown = "".join(traceback.format_exception(caught.value))
    assert "s3cretvalue" not in shown


def test_repr_never_shows_the_password() -> None:
    settings = Settings(
        database_url=BASE + APP_DATABASE, migration_database_url=BASE + APP_DATABASE
    )
    assert "s3cretvalue" not in repr(settings)
    assert "s3cretvalue" not in str(settings)


@pytest.mark.parametrize("field", ["test_database_url", "test_app_database_url"])
def test_test_settings_can_only_name_the_test_database(field: str) -> None:
    Settings.model_validate({field: BASE + TEST_DATABASE})
    with pytest.raises(ValidationError, match="never connects"):
        Settings.model_validate({field: BASE + APP_DATABASE})


def test_blank_url_means_not_configured() -> None:
    assert Settings(database_url="  ").database_url is None


@pytest.mark.parametrize("url", [None, BASE + TEST_DATABASE])
def test_production_needs_the_real_database(url: str | None) -> None:
    with pytest.raises(ValidationError, match="OAK_DATABASE_URL"):
        Settings(env="production", database_url=url)


def test_settings_come_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OAK_DATABASE_URL", BASE + APP_DATABASE)

    assert Settings().database_url == BASE + APP_DATABASE


def test_the_app_refuses_any_account_but_the_limited_one() -> None:
    owner = BASE.replace("oak_receivables_app", "oak_receivables_owner") + APP_DATABASE

    with pytest.raises(ValidationError, match="must use the oak_receivables_app account"):
        Settings(database_url=owner)
    # Migrations need the owner.
    assert Settings(migration_database_url=owner).migration_database_url == owner
