"""Calendar arithmetic shared by the ageing rules."""

from __future__ import annotations

import calendar
from datetime import date


def add_months(start: date, months: int) -> date:
    """The same day ``months`` later. Where that month is shorter, its last day. A result
    past the last date the calendar holds is that last date, so no saved date can make a
    report fail."""
    year, month_index = divmod(start.month - 1 + months, 12)
    year += start.year
    month = month_index + 1
    if year > date.max.year:
        return date.max
    return date(year, month, min(start.day, calendar.monthrange(year, month)[1]))
