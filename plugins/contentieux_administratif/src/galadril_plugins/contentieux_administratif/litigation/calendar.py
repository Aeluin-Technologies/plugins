"""Replay a party's authenticated ordinary-track notices without adjudicating legality."""

from calendar import monthrange
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Annotated, Literal

from galadril_plugin_sdk.instances import InstanceId
from pydantic import AwareDatetime, Field, model_validator

from .conditions import Record, Statement


class Kind(StrEnum):
    """Distinguish a request, a formal procedural act and its observed effects."""

    FILING = "filing"
    DEFENCE = "defence"
    COMMUNICATION = "communication"
    DEMAND = "demand"
    REMINDER = "reminder"
    REGULARIZE = "regularize"
    INQUIRY = "inquiry"
    MOTION = "motion"
    RESPONSE = "measure_response"
    REFUSAL = "measure_refusal"
    CANCEL_HEARING = "cancel_hearing"
    HEARING_LIST = "hearing_list"
    OPINION_NOTICE = "opinion_notice"
    OPINION = "opinion"
    OPINION_WAIVER = "opinion_waiver"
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


Measure = Literal[
    "production",
    "formal_notice",
    "hearing_list",
    "hearing_schedule",
    "communication",
    "response_period",
    "reopening",
    "inquiry_status",
    "expertise",
    "site_visit",
    "witness_inquiry",
    "technical_opinion",
    "other",
]


def _absent(value: object) -> bool:
    return value is None or value == ()


class JudgmentSections(Record):
    """Verbatim anchors chosen by the host inside an approved, pseudonymized decision."""

    visas: Statement | None = None
    reasons: Statement | None = None
    disposition: Statement | None = None

    @property
    def complete(self) -> bool:
        """Coverage of the three sections does not certify their legal sufficiency."""
        return bool(self.visas and self.reasons and self.disposition)

    def verify(self, projection: str, disposition: str) -> None:
        """Reject missing, overlapping or ambiguous passages before model access."""
        if self.disposition and self.disposition != disposition:
            raise ValueError("Unbound judicial disposition")
        cursor = 0
        for anchor in (self.visas, self.reasons, self.disposition):
            if anchor:
                start = projection.find(anchor)
                if start < cursor or projection.rfind(anchor) != start:
                    raise ValueError("Unbound judgment passage")
                cursor = start + len(anchor)
        if not cursor:
            raise ValueError("Empty judgment sections")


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

    request: InstanceId | None = Field(default=None, exclude_if=_absent)
    previous_hearing: AwareDatetime | None = Field(
        default=None, exclude_if=_absent
    )
    measures: tuple[Measure, ...] = Field(
        default=(), max_length=9, exclude_if=_absent
    )
    rapporteur_direction: Statement | None = Field(
        default=None, exclude_if=_absent
    )
    rapporteur_summary: Statement | None = Field(
        default=None, exclude_if=_absent
    )
    rapporteur_proposal: Statement | None = Field(
        default=None, exclude_if=_absent
    )
    decision: InstanceId | None = Field(default=None, exclude_if=_absent)
    judgment_sections: JudgmentSections | None = Field(
        default=None, exclude_if=_absent
    )

    @model_validator(mode="after")
    def consistent(self) -> "Notice":
        """Separate requests, judicial effects and each stage of the public opinion."""
        if self.request and self.kind not in (
            Kind.INQUIRY,
            Kind.RESPONSE,
            Kind.REFUSAL,
            Kind.MOTION,
            Kind.REMINDER,
            Kind.ORDER,
            Kind.LIMITED,
        ):
            raise ValueError("Unrelated procedural request")
        if self.previous_hearing and self.kind not in (
            Kind.POSTPONE,
            Kind.CANCEL_HEARING,
        ):
            raise ValueError("Unrelated previous hearing")
        if (
            self.kind == Kind.HEARING
            and self.hearing
            and self.hearing != self.at
        ):
            raise ValueError("Use the effective hearing time")
        if self.kind == Kind.CANCEL_HEARING and self.hearing:
            raise ValueError("A cancellation cannot schedule a hearing")
        if self.kind == Kind.MOTION and (self.due or not self.measures):
            raise ValueError("A party request does not prescribe a deadline")
        if len(set(self.measures)) != len(self.measures) or (
            self.measures
            and self.kind
            not in (
                Kind.MOTION,
                Kind.INQUIRY,
                Kind.RESPONSE,
                Kind.REFUSAL,
                Kind.REMINDER,
                Kind.LIMITED,
                Kind.ORDER,
            )
        ):
            raise ValueError("Invalid measures")
        if bool(self.rapporteur_direction) != (
            self.kind == Kind.OPINION_NOTICE
        ):
            raise ValueError("Missing or misplaced advance notice")
        if bool(self.rapporteur_summary or self.rapporteur_proposal) != (
            self.kind == Kind.OPINION
        ):
            raise ValueError("Missing or misplaced oral conclusions")
        if (
            self.kind == Kind.OPINION
            and self.hearing
            and self.hearing > self.at
        ):
            raise ValueError("Premature oral conclusions")
        if self.judgment_sections and (
            not self.decision or self.kind != Kind.JUDGMENT
        ):
            raise ValueError("Misplaced judgment passages")
        if self.decision and self.kind not in (
            Kind.JUDGMENT,
            Kind.NOTIFICATION,
        ):
            raise ValueError("Misplaced decision")
        return self


class Act(Notice):
    """Authenticated notice bound to the exact GOL timeline projection."""

    event: InstanceId
    court_copy_revision: int | None = Field(
        default=None, ge=1, exclude_if=_absent
    )
    decision_revision: int | None = Field(
        default=None, ge=1, exclude_if=_absent
    )
    digest: str = Field(pattern=r"^[a-f0-9]{64}$")


class ProductionProgress(Record):
    """Match declared items within one request, without attesting delivery or probative value."""

    reported: tuple[str, ...]
    refused: tuple[str, ...]
    outstanding: tuple[str, ...]


def production_progress(
    events: tuple[Act, ...], request: InstanceId
) -> ProductionProgress:
    """Retain historical refusals even when a later response supplies the item."""
    order = next((e for e in events if e.event == request), None)
    if order is None or "production" not in order.measures:
        raise ValueError("Missing production request")
    reported: set[str] = set()
    refused: set[str] = set()
    for reply in events:
        if reply.request != request or "production" not in reply.measures:
            continue
        if reply.kind == Kind.RESPONSE:
            reported.update(reply.items)
        elif reply.kind == Kind.REFUSAL:
            refused.update(reply.items)
    return ProductionProgress(
        reported=tuple(i for i in order.items if i in reported),
        refused=tuple(i for i in order.items if i in refused),
        outstanding=tuple(i for i in order.items if i not in reported),
    )


def check_production(history: tuple[Act, ...], notice: Notice) -> None:
    """A partial answer, refusal or unrelated submission cannot clear a production clock."""
    for order in history:
        if (
            order.event not in notice.satisfies
            or "production" not in order.measures
        ):
            continue
        if (
            notice.request != order.event
            or notice.kind != Kind.RESPONSE
            or not set(order.measures).issubset(notice.measures)
        ):
            raise ValueError("Unrelated production response")
        pending = production_progress(history, order.event).outstanding
        if not set(pending).issubset(notice.items):
            raise ValueError("Incomplete production response")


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


DATED_STEPS = {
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
        self.summons: Act | None = None
        self.disputed_targets: set[str] = set()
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
        if kind in DATED_STEPS and act.due is not None:
            self.deadlines[act.event] = act.due
        if kind in (Kind.OPINION, Kind.OPINION_NOTICE, Kind.OPINION_WAIVER):
            self.checks.add(
                "review_rapporteur_notice"
                if kind != Kind.OPINION
                else "review_oral_conclusions"
            )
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
            self.summons = None
            self.disputed_targets.clear()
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
        elif kind in (Kind.POSTPONE, Kind.CANCEL_HEARING):
            self.change_hearing(act)
        elif kind == Kind.SUMMONS:
            self.summons = act
            self.disputed_targets.clear()
            if self.ordered:
                return
            self.candidate = None
            if (
                act.ordinary_notice
                and act.hearing is not None
                and self.scope == "open"
            ):
                self.candidate = (act.hearing - timedelta(days=3)).replace(
                    hour=0, minute=0, second=0, microsecond=0
                )

    def change_hearing(self, act: Act) -> None:
        """A notice for a different sitting cannot discharge the current reminder."""
        if (
            self.summons is not None
            and self.summons.hearing is not None
            and act.previous_hearing is not None
            and self.summons.hearing != act.previous_hearing
        ):
            self.disputed_targets.update((act.event, self.summons.event))
            return
        self.summons = None
        self.disputed_targets.clear()
        if not self.ordered:
            self.candidate = None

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
    ordered = tuple(sorted(events, key=lambda e: e.at))
    for index, event in enumerate(ordered):
        if not event.at <= event.available <= now:
            raise ValueError("Future or premature act")
        clock.checks.clear()
        if event.satisfies:
            check_production(ordered[:index], event)
        clock.advance(event)
        if event == events[-1]:
            signals.update(clock.checks)
    # The summons itself may have reached the cabinet after the change.
    if events and events[-1].event in clock.disputed_targets:
        signals.add("verify_hearing_target")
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
