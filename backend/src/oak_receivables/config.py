"""Settings for the Trade Receivables backend.

Values come from the environment and from ``backend/.env`` (see ``.env.example``). Nothing in
this module opens a database connection.

Two safety rules live here:

* a database URL may only name this module's own databases (decision DEC-03), so a copied
  setting can never point the app at another module's data;
* error messages and ``repr`` never show a database URL, because it contains a password.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, ValidationInfo, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

APP_DATABASE = "oak_receivables"
TEST_DATABASE = "oak_receivables_test"
APP_ROLE = "oak_receivables_app"
DRIVER = "postgresql+psycopg"

# backend/.env, found from this file so it works from any working directory.
ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


def check_database_url(url: str, *, allowed: frozenset[str], name: str) -> str:
    """Return ``url`` if it uses the psycopg driver, gives host and port, and names an allowed
    database. Raise ``ValueError`` otherwise. The message never contains the URL."""
    try:
        parsed = make_url(url)
    except (ArgumentError, ValueError):
        # "from None" keeps the original error, which can quote the URL, out of tracebacks.
        raise ValueError(f"{name} is not a valid database URL") from None
    if parsed.drivername != DRIVER:
        raise ValueError(f"{name} must start with {DRIVER}://")
    if not parsed.host or parsed.port is None:
        raise ValueError(f"{name} must give the host and port explicitly")
    if parsed.database not in allowed:
        raise ValueError(
            f"{name} must name one of {sorted(allowed)}: "
            "this module never connects to any other database"
        )
    return url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="OAK_",
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    env: Literal["development", "test", "production"] = "development"
    # Optional: without it the app runs and reports "not configured".
    database_url: str | None = Field(default=None, repr=False)
    migration_database_url: str | None = Field(default=None, repr=False)
    # Who writes the AI draft: the model on this computer (DEC-37), or Claude with a key.
    ai_provider: Literal["local", "claude"] = "local"
    # Needed only for Claude.
    anthropic_api_key: SecretStr | None = None
    # Used only by the automated tests, and only ever for the test database.
    test_database_url: str | None = Field(default=None, repr=False)
    test_app_database_url: str | None = Field(default=None, repr=False)

    @field_validator("anthropic_api_key")
    @classmethod
    def _blank_key_is_none(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None or not value.get_secret_value().strip():
            return None
        return SecretStr(value.get_secret_value().strip())

    @field_validator("database_url")
    @classmethod
    def _limited_account(cls, value: str | None) -> str | None:
        # The owner account could change or delete history, so the app must not use it.
        if value is None or not value.strip():
            return value
        try:
            name = make_url(value.strip()).username
        except (ArgumentError, ValueError):
            return value  # refused with a clear message by the check below
        if name != APP_ROLE:
            raise ValueError(f"OAK_DATABASE_URL must use the {APP_ROLE} account")
        return value

    @field_validator("database_url", "migration_database_url")
    @classmethod
    def _own_database_only(cls, value: str | None, info: ValidationInfo) -> str | None:
        if value is None or not value.strip():
            return None
        return check_database_url(
            value.strip(),
            allowed=frozenset({APP_DATABASE, TEST_DATABASE}),
            name=f"OAK_{(info.field_name or 'database_url').upper()}",
        )

    @field_validator("test_database_url", "test_app_database_url")
    @classmethod
    def _test_database_only(cls, value: str | None, info: ValidationInfo) -> str | None:
        if value is None or not value.strip():
            return None
        return check_database_url(
            value.strip(),
            allowed=frozenset({TEST_DATABASE}),
            name=f"OAK_{(info.field_name or 'test_database_url').upper()}",
        )

    @model_validator(mode="after")
    def _production_guard(self) -> Settings:
        if self.env != "production":
            return self
        if self.database_url is None or make_url(self.database_url).database != APP_DATABASE:
            raise ValueError(f"OAK_DATABASE_URL must name {APP_DATABASE} when OAK_ENV=production")
        return self
