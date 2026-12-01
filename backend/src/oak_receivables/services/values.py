"""Turning cell values into exact data. Nothing here guesses: a value that cannot be read
exactly is refused (decision DEC-15)."""

from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import date, datetime, time
from decimal import Decimal

AMOUNT_TEXT = re.compile(r"-?[0-9]+(\.[0-9]{1,2})?")
ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
# The database's own limit.
AMOUNT_LIMIT = Decimal("10000000000000000")
# Excel keeps about 15 significant digits. A number cell of this size or more cannot be
# trusted to the paisa, so it must be entered as text.
NUMBER_CELL_LIMIT = Decimal("10000000000000")
WHOLE_CODE_LIMIT = 10**15
MAX_TEXT = 200


class ValueRefused(ValueError):
    """The message says what is wrong, without repeating the cell's contents."""


def is_blank(value: object) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def read_text(value: object) -> str | None:
    """Text such as a code, ledger or bill number. A whole number is accepted and written
    without decimals. Leading zeros survive only if Excel stored the cell as text."""
    if is_blank(value):
        return None
    if isinstance(value, str):
        text = value.strip()
    elif isinstance(value, int) and not isinstance(value, bool):
        if abs(value) >= WHOLE_CODE_LIMIT:
            raise ValueRefused("is a very long number; format the cell as Text and type it again")
        text = str(value)
    elif isinstance(value, float) and value.is_integer() and abs(value) < WHOLE_CODE_LIMIT:
        text = str(int(value))
    else:
        raise ValueRefused("must be text; format the cell as Text")
    if len(text) > MAX_TEXT:
        raise ValueRefused(f"is longer than {MAX_TEXT} characters")
    if "\x00" in text:
        raise ValueRefused("contains a character that cannot be stored")
    return text


def read_yes_no(value: object) -> bool | None:
    """Yes or No (or an Excel TRUE or FALSE). Blank means not given."""
    if is_blank(value):
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        found = {"yes": True, "no": False}.get(value.strip().casefold())
        if found is not None:
            return found
    raise ValueRefused("must be Yes, No or blank")


def read_choice(value: object, choices: Mapping[str, str]) -> str | None:
    """One of the listed words, ignoring capital letters. Blank means not given."""
    if is_blank(value):
        return None
    if isinstance(value, str):
        found = choices.get(value.strip().casefold())
        if found is not None:
            return found
    raise ValueRefused(f"must be one of: {', '.join(choices)}; or blank")


def read_amount(value: object) -> Decimal:
    if is_blank(value):
        raise ValueRefused("is missing")
    if isinstance(value, str):
        text = value.strip()
        if not AMOUNT_TEXT.fullmatch(text):
            raise ValueRefused(
                "must be a plain number with at most 2 decimals, without commas or symbols"
            )
        amount = Decimal(text)
        limit = AMOUNT_LIMIT
    elif isinstance(value, int | float) and not isinstance(value, bool):
        # Round to Excel's own 15 significant digits, which removes binary noise such as
        # 0.30000000000000004 without hiding a real third decimal.
        amount = Decimal(format(value, ".15g")) if isinstance(value, float) else Decimal(value)
        limit = NUMBER_CELL_LIMIT
    else:
        raise ValueRefused("is not a number")
    if not amount.is_finite():
        raise ValueRefused("is not a number")
    if abs(amount) >= limit:
        raise ValueRefused(
            "is too large to read exactly from a number cell; enter it as text"
            if limit == NUMBER_CELL_LIMIT
            else "is too large"
        )
    exponent = amount.normalize().as_tuple().exponent
    if isinstance(exponent, int) and exponent < -2:
        raise ValueRefused("has more than 2 decimal places")
    return amount.quantize(Decimal("0.01"))


# Dates outside these years are typing mistakes.
FIRST_YEAR, LAST_YEAR = 1900, 2100


def read_date(value: object) -> date | None:
    """A real Excel date, or text written YYYY-MM-DD. Other text is refused because
    01-02-2026 can mean two different days."""
    if is_blank(value):
        return None
    if isinstance(value, datetime):
        if value.time() != time(0):
            raise ValueRefused("includes a time of day; enter a date only")
        found = value.date()
    elif isinstance(value, date):
        found = value
    elif isinstance(value, str) and ISO_DATE.fullmatch(value.strip()):
        try:
            found = date.fromisoformat(value.strip())
        except ValueError:
            raise ValueRefused("is not a real date") from None
    else:
        raise ValueRefused("is not a readable date; use an Excel date or YYYY-MM-DD")
    if found.year < FIRST_YEAR:
        raise ValueRefused(f"is before the year {FIRST_YEAR}")
    if found.year > LAST_YEAR:
        raise ValueRefused(f"is after the year {LAST_YEAR}")
    return found
