"""Court-local calculations on reviewed premises. No implicit extension or deemed opening."""

from calendar import monthrange
from datetime import date, timedelta
from typing import Literal, Self
from zoneinfo import ZoneInfo

from pydantic import AwareDatetime, Field, model_validator

from .conditions import Record, Statement

DAY = timedelta(days=1)


class Regime(Record):
    """Owner-verified rule. An explicit calendar includes all applicable local closures."""

    rule: Statement
    version: Statement
    unit: Literal["days", "working", "clear", "months", "weeks"]
    count: int = Field(ge=1, le=3660)
    closed_days: tuple[date, ...] | None = Field(default=None, max_length=512)
    roll: bool = False
    extension_basis: Statement | None = None

    @model_validator(mode="after")
    def check_rule(self) -> Self:
        if self.roll != bool(self.extension_basis) or (
            (self.roll or self.unit == "working") and self.closed_days is None
        ):
            raise ValueError(
                "Check holiday calendar and legal basis for extension"
            )
        return self


def compute_day(start: date, rule: Regime) -> date:
    """Count from the following day. Clear days exclude both boundary dates."""
    closed = set(rule.closed_days or ())

    def working(day: date) -> bool:
        return day.weekday() < 5 and day not in closed

    day = start
    if rule.unit == "months":
        years, month = divmod(day.month - 1 + rule.count, 12)
        year = day.year + years
        day = date(
            year, month + 1, min(day.day, monthrange(year, month + 1)[1])
        )
    elif rule.unit == "working":
        remaining = rule.count
        while remaining:
            day += DAY
            remaining -= int(working(day))
    else:
        day += DAY * (
            rule.count * (7 if rule.unit == "weeks" else 1)
            + int(rule.unit == "clear")
        )
    while rule.roll and not working(day):
        day += DAY
    return day


class ReceiptDate(Record):
    """Record legal receipt separately from an operational start at release."""

    mode: Literal[
        "immediate",
        "opened",
        "deemed",
        "pending",
        "regime_unknown",
        "calendar_unknown",
    ]
    day: date | None = None
    possible: date | None = None


class TeleRecours(Record):
    """Attested electronic delivery. Silence in a local inbox never proves non-consultation."""

    posted: AwareDatetime
    first_read: AwareDatetime | None = None
    unread_through: AwareDatetime | None = None
    statutory_month: bool | None = None
    closed_days: tuple[date, ...] | None = Field(default=None, max_length=512)
    receipt_reference: Statement | None = None

    @model_validator(mode="after")
    def chronological(self) -> Self:
        if (
            (self.first_read and self.first_read < self.posted)
            or (self.unread_through and self.unread_through < self.posted)
            or (
                self.first_read
                and self.unread_through
                and self.first_read <= self.unread_through
            )
        ):
            raise ValueError("Conflicting electronic receipt evidence")
        return self

    def receipt(self, zone: ZoneInfo) -> ReceiptDate:
        """CJA R. 611-8-6, CE 492214 §5. No extra clear day, no invented time."""
        release = self.posted.astimezone(zone).date()
        if self.statutory_month:
            return ReceiptDate(mode="immediate", day=release)
        opened = (
            self.first_read.astimezone(zone).date() if self.first_read else None
        )
        if opened == release:
            return ReceiptDate(mode="opened", day=opened)
        if self.statutory_month is None:
            return ReceiptDate(mode="regime_unknown")
        if self.closed_days is None:
            return ReceiptDate(mode="calendar_unknown")
        limit = compute_day(
            release,
            Regime(
                rule="CJA R. 611-8-6",
                version="LEGIARTI000042417014",
                unit="working",
                count=2,
                closed_days=self.closed_days,
            ),
        )
        if opened and opened <= limit:
            return ReceiptDate(mode="opened", day=opened)
        if opened or (
            self.unread_through
            and self.unread_through.astimezone(zone).date() > limit
        ):
            return ReceiptDate(mode="deemed", day=limit)
        return ReceiptDate(mode="pending", possible=limit)
