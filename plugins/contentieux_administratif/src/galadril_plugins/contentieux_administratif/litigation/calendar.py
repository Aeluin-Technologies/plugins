"""Replay a party's authenticated ordinary-track notices without adjudicating legality."""

from calendar import monthrange
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Annotated, Literal

from galadril_plugin_sdk.instances import InstanceId
from pydantic import AwareDatetime, Field

from .conditions import Record


class Kind(StrEnum):
    """Distinguish a request, a formal procedural act and its observed effects."""

    FILING = "filing"
    DEFENCE = "defence"
    COMMUNICATION = "communication"
    DEMAND = "demand"
    REMINDER = "reminder"
    REGULARIZE = "regularize"
    INQUIRY = "inquiry"
    OFFICIAL_GROUND = "official_ground"
    RECAP = "recap"
    CRYSTALLIZE = "crystallize"
    FORECAST = "forecast"
    SUMMONS = "summons"
    POSTPONE = "postpone"
    ORDER = "order"
    IMMEDIATE = "immediate"
    CLOSE = "close"
    LIMITED = "limited"
    REOPEN = "reopen"
    HEARING = "hearing"
    NOTE = "note"
    JUDGMENT = "judgment"
    NOTIFICATION = "notification"
    EXPIRY = "expiry"


class Notice(Record):
    """Facts attested by the receiving cabinet, never inferred from generated text.

    CLOSE records an observed effect. IMMEDIATE records the order as issued,
    independently of eligibility. Dates are local court times. FORECAST.due
    is the earliest possible closure, never a production deadline.
    """

    kind: Kind
    at: AwareDatetime
    available: AwareDatetime
    court_copy: InstanceId | None = None
    due: AwareDatetime | None = None
    hearing: AwareDatetime | None = None
    items: tuple[Annotated[str, Field(min_length=1, max_length=96)], ...] = (
        Field(default=(), max_length=32)
    )
    informed: bool = False
    reproduced: bool = False
    ordinary_notice: bool = False
    satisfies: tuple[InstanceId, ...] = Field(default=(), max_length=16)


class Act(Notice):
    """Authenticated notice bound to the exact GOL timeline projection."""

    event: InstanceId
    digest: str = Field(pattern=r"^[a-f0-9]{64}$")


class Calendar(Record):
    """Read-only indications. Only the court can settle disputed effects."""

    scope: Literal["open", "closed", "limited"] = "open"
    items: tuple[str, ...] = ()
    checks: tuple[str, ...] = ()
    deadlines: dict[str, AwareDatetime] = Field(default_factory=dict)
    candidate_closure: AwareDatetime | None = None


def _month(day: datetime) -> datetime:
    month = day.month % 12 + 1
    year = day.year + int(month == 1)
    return day.replace(
        year=year, month=month, day=min(day.day, monthrange(year, month)[1])
    )


def _possible(notice: Act | None, at: datetime, *, forecast: bool) -> bool:
    if notice is None or notice.hearing is None or notice.due is None:
        return False
    if forecast:
        return notice.informed and notice.at <= notice.due <= at
    return (
        notice.reproduced
        and notice.at <= notice.due
        and at > _month(notice.due)
    )


_DATED = {
    Kind.DEMAND,
    Kind.REMINDER,
    Kind.REGULARIZE,
    Kind.RECAP,
    Kind.INQUIRY,
    Kind.OFFICIAL_GROUND,
    Kind.CRYSTALLIZE,
    Kind.LIMITED,
    Kind.COMMUNICATION,
}


class _Clock:
    def __init__(self) -> None:
        self.scope: Literal["open", "closed", "limited"] = "open"
        self.items: tuple[str, ...] = ()
        self.forecast: Act | None = None
        self.warning: Act | None = None
        self.defence = False
        self.renew = False
        self.candidate: datetime | None = None
        self.ordered = False
        self.checks: set[str] = set()
        self.deadlines: dict[str, datetime] = {}

    def advance(self, act: Act) -> None:
        kind = act.kind
        for key in act.satisfies:
            if key not in self.deadlines:
                raise ValueError("Unknown procedural obligation")
            del self.deadlines[key]
            if self.warning and self.warning.event == key:
                self.warning = None
        if kind in _DATED and act.due is not None:
            self.deadlines[act.event] = act.due
        if kind == Kind.DEFENCE and self.scope == "open":
            self.defence = True
        if kind == Kind.REMINDER:
            self.warning = act
        if kind == Kind.FORECAST:
            self.forecast = act
        if kind in (Kind.CLOSE, Kind.IMMEDIATE):
            self.close(act)
        elif kind == Kind.REOPEN:
            self.scope = "open"
            self.forecast = self.warning = self.candidate = None
            self.ordered = False
            self.items = ()
        elif kind == Kind.LIMITED:
            if self.scope == "open" or not act.items:
                self.checks.add("check_limited_basis")
            else:
                self.scope = "limited"
                self.items = tuple(dict.fromkeys((*self.items, *act.items)))
        elif (
            kind in (Kind.FILING, Kind.DEFENCE)
            and self.scope != "open"
            and not (
                self.scope == "limited"
                and act.items
                and set(act.items) <= set(self.items)
            )
        ):
            self.checks.add("late_materiality")
        elif kind == Kind.NOTE:
            self.checks.add("review_deliberation_note")
        elif kind == Kind.ORDER:
            self.ordered = True
            self.candidate = act.due
        elif kind == Kind.POSTPONE and not self.ordered:
            self.candidate = None
        elif kind == Kind.SUMMONS and not self.ordered:
            self.candidate = None
            if (
                act.ordinary_notice
                and act.hearing is not None
                and self.scope == "open"
            ):
                self.candidate = (act.hearing - timedelta(days=3)).replace(
                    hour=0, minute=0, second=0, microsecond=0
                )

    def close(self, act: Act) -> None:
        if act.kind == Kind.IMMEDIATE:
            forecast = _possible(self.forecast, act.at, forecast=True)
            default = not self.renew and _possible(
                self.warning, act.at, forecast=False
            )
            if not (forecast or default):
                self.checks.add("check_immediate_closure")
            self.renew = True
        if self.warning and not self.defence:
            self.checks.add("defence_trace_needed")
        self.scope = "closed"
        self.items = ()
        self.candidate = None


def detect(events: tuple[Act, ...], now: datetime) -> Calendar:
    """Derive signals only from visible receipts. Silence never establishes default."""
    if now.utcoffset() is None or len({e.event for e in events}) != len(events):
        raise ValueError("Invalid clock or duplicate receipt")
    clock = _Clock()
    signals: set[str] = set()
    for event in sorted(events, key=lambda e: e.at):
        if not event.at <= event.available <= now:
            raise ValueError("Future or premature act")
        clock.checks.clear()
        clock.advance(event)
        if event == events[-1]:
            signals.update(clock.checks)
    clock.checks = signals
    if any(due < now for due in clock.deadlines.values()):
        clock.checks.add("verify_unanswered_deadlines")
    if clock.candidate is not None and clock.candidate <= now:
        clock.checks.add("verify_effective_closure")
    return Calendar(
        scope=clock.scope,
        items=clock.items,
        checks=tuple(sorted(clock.checks)),
        deadlines=clock.deadlines,
        candidate_closure=clock.candidate,
    )
