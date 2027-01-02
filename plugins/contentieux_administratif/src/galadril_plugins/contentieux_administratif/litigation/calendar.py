"""Replay a party's authenticated ordinary-track notices without adjudicating legality."""

from calendar import monthrange
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Annotated, Literal

from galadril_plugin_sdk.instances import InstanceId
from pydantic import AwareDatetime, Field, model_validator

from .computation import Regime, TeleRecours, compute_day
from .conditions import Record, Statement
from .limits import Context, Countdown, Limit, court_clock, extract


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
    replaces: InstanceId | None = Field(default=None, exclude_if=_absent)
    tele_recours: TeleRecours | None = Field(default=None, exclude_if=_absent)
    regime: Regime | None = Field(default=None, exclude_if=_absent)
    mediation: (
        Literal[
            "proposal",
            "ordered",
            "accept",
            "decline",
            "clarify",
            "extend",
            "ongoing",
            "agreement",
            "failure",
            "resumed",
        ]
        | None
    ) = Field(default=None, exclude_if=_absent)
    notified_at: AwareDatetime | None = Field(default=None, exclude_if=_absent)
    obligation: (
        Literal[
            "appeal",
            "production",
            "regularization",
            "reply",
            "crystallization",
            "closure",
            "other",
        ]
        | None
    ) = Field(default=None, exclude_if=_absent)
    duty: Literal["recipient", "opponent", "both", "unknown"] | None = Field(
        default=None, exclude_if=_absent
    )
    court_zone: str | None = Field(
        default=None, max_length=64, exclude_if=_absent
    )
    limit: Limit | None = Field(default=None, exclude_if=_absent)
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
        court_clock(self.court_zone)
        if (
            self.notified_at
            and not self.at <= self.notified_at <= self.available
        ):
            raise ValueError("Unattested notification time")
        delivery = self.tele_recours
        if delivery and (
            self.notified_at
            or not self.court_zone
            or delivery.posted < self.at
            or any(
                t and t > self.available
                for t in (
                    delivery.posted,
                    delivery.first_read,
                    delivery.unread_through,
                )
            )
        ):
            raise ValueError("Check TeleRecours evidence and court zone")
        if any(item.startswith("mediation/") for item in self.items):
            raise ValueError("Reserved receipt discriminator")
        reply = self.mediation in ("accept", "decline", "clarify", "extend")
        if self.mediation and (
            self.items
            or self.kind != (Kind.FILING if reply else Kind.NOTIFICATION)
        ):
            raise ValueError("Unexpected mediation stage")
        if reply and (
            not self.request
            or self.satisfies not in ((), (self.request,))
            or (
                self.satisfies
                and (
                    not self.court_copy
                    or self.mediation in ("clarify", "extend")
                )
            )
        ):
            raise ValueError("Missing proposal or final reply receipt")
        if (
            self.request
            and not reply
            and self.kind
            not in (
                Kind.INQUIRY,
                Kind.RESPONSE,
                Kind.REFUSAL,
                Kind.MOTION,
                Kind.REMINDER,
                Kind.ORDER,
                Kind.LIMITED,
            )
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


TIMED = DATED_STEPS | {Kind.ORDER, Kind.FORECAST, Kind.NOTIFICATION}


def with_limit(notice: Notice, projection: str) -> Notice:
    """Extract on admission. Only explicit, unambiguous timed instructions enter the clock."""
    limit = extract(
        projection,
        notice.notified_at,
        notice.court_zone,
        notice.due,
        notice.tele_recours,
        notice.regime,
    )
    if notice.kind in (Kind.MOTION, Kind.FILING, Kind.DEFENCE, Kind.NOTE):
        return notice
    if (
        notice.kind not in DATED_STEPS | {Kind.ORDER, Kind.FORECAST}
        and notice.mediation != "proposal"
        and not notice.obligation
        and not limit.clauses
        and notice.due is None
        and not notice.tele_recours
    ):
        return notice
    due = notice.due or (limit.instant if limit.basis == "explicit" else None)
    if limit.basis == "review":
        due = None
    return notice.model_copy(update={"limit": limit, "due": due})


def schedule(events: tuple[Act, ...], now: datetime) -> tuple[Countdown, ...]:
    """Recompute remaining time on an authorized history, preserving unresolved reviews."""
    state = detect(events, now)
    pending: dict[str, Countdown] = {}
    for act in sorted(events, key=lambda event: event.at):
        for key in act.satisfies:
            pending.pop(key, None)
        if act.replaces:
            pending.pop(act.replaces, None)
        if act.kind in (Kind.ORDER, Kind.CLOSE, Kind.IMMEDIATE, Kind.REOPEN):
            pending = {
                k: v
                for k, v in pending.items()
                if v.purpose not in (Kind.ORDER, Kind.FORECAST, "closure")
            }
        if (
            act.mediation
            and act.mediation != "proposal"
            and act.limit
            and not act.limit.clauses
            and not act.due
        ):
            continue
        if not act.limit and not (act.due and act.kind in TIMED):
            continue
        zone = court_clock(act.court_zone) or act.available.tzinfo
        instant = act.limit.instant if act.limit else act.due
        day = (
            act.limit.day
            if act.limit
            else instant.astimezone(zone).date()
            if instant
            else None
        )
        pending[act.event] = Countdown(
            event=act.event,
            purpose=act.mediation or act.obligation or act.kind.value,
            day=day,
            legal_start=act.limit.legal_start if act.limit else None,
            legal_day=act.limit.legal_day if act.limit else None,
            remaining_days=(day - now.astimezone(zone).date()).days
            if day
            else None,
            remaining_seconds=int(
                (instant.astimezone(UTC) - now.astimezone(UTC)).total_seconds()
            )
            if instant
            else None,
            review=act.limit.review if act.limit else "",
        )
    if state.candidate_closure and not any(
        v.purpose in (Kind.ORDER, "closure") for v in pending.values()
    ):
        source = next(
            (
                act
                for act in reversed(sorted(events, key=lambda e: e.at))
                if act.kind == Kind.SUMMONS
                and act.hearing
                and act.ordinary_notice
                and (act.hearing - timedelta(days=3)).date()
                == state.candidate_closure.date()
            ),
            None,
        )
        if source:
            stamp = state.candidate_closure
            pending[source.event] = Countdown(
                event=source.event,
                purpose="possible_closure",
                day=stamp.date(),
                remaining_days=(
                    stamp.date() - now.astimezone(stamp.tzinfo).date()
                ).days,
                remaining_seconds=int(
                    (
                        stamp.astimezone(UTC) - now.astimezone(UTC)
                    ).total_seconds()
                ),
                review="verify_ordinary_closure",
            )
    context = [
        Context(purpose=v.purpose, day=v.day)
        for v in pending.values()
        if v.day
        and v.purpose
        in (
            Kind.ORDER,
            "closure",
            "crystallization",
            "regularization",
            Kind.FORECAST,
            Kind.CRYSTALLIZE,
            Kind.REMINDER,
            Kind.REGULARIZE,
            Kind.RECAP,
        )
    ]
    if state.candidate_closure and not any(
        c.purpose == Kind.ORDER for c in context
    ):
        context.append(
            Context(
                purpose="possible_closure", day=state.candidate_closure.date()
            )
        )
    return tuple(
        v if v.day else v.model_copy(update={"context": tuple(context)})
        for v in pending.values()
    )


class _Clock:
    def __init__(self) -> None:
        self.scope: Literal["open", "closed", "limited"] = "open"
        self.items: tuple[str, ...] = ()
        self.forecast: Act | None = None
        self.warning: Act | None = None
        self.pending_dates: set[str] = set()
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
            if key in self.pending_dates:
                self.pending_dates.remove(key)
            elif key in self.deadlines:
                del self.deadlines[key]
            else:
                raise ValueError("Unknown procedural obligation")
            if self.warning and self.warning.event == key:
                self.warning = None
        if act.replaces:
            self.deadlines.pop(act.replaces, None)
            self.pending_dates.discard(act.replaces)
        if act.limit and act.duty in ("unknown", "opponent"):
            self.checks.add("check_obligated_party")
        if kind == Kind.RECAP and act.limit:
            self.checks.add("review_withdrawal")
            if not any(
                "désist" in clause.lower() for clause in act.limit.notices
            ):
                self.checks.add("verify_recap_warning")
            if (
                not act.limit.legal_start
                or not act.limit.day
                or act.limit.day
                < compute_day(
                    act.limit.legal_start,
                    Regime(
                        rule="R.611-8-1",
                        version="LEGIARTI000038114801",
                        unit="months",
                        count=1,
                    ),
                )
            ):
                self.checks.add("verify_recap_month")
        if kind == Kind.REGULARIZE and act.limit:
            if (
                not act.limit.legal_start
                or not act.limit.day
                or (act.limit.day - act.limit.legal_start).days < 15
            ):
                self.checks.add("verify_regularization_period")
        if act.limit and act.limit.review:
            self.checks.add("review_time_limit")
        if act.mediation == "proposal":
            self.checks.add("review_mediation")
        if kind in DATED_STEPS or (kind == Kind.NOTIFICATION and act.limit):
            if act.due is not None:
                self.deadlines[act.event] = act.due
            elif act.limit:
                self.pending_dates.add(act.event)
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


def check_changes(prior_events: tuple[Act, ...], event: Notice) -> None:
    """Check the target and type of an extension or discharge before persistence."""
    if len(set(event.satisfies)) != len(event.satisfies):
        raise ValueError("Duplicate discharge")
    for key in event.satisfies:
        target = next(
            (prior for prior in prior_events if prior.event == key), None
        )
        if (
            not target
            or target.at > event.at
            or target.available > event.available
            or not (target.limit or target.due)
            or any(
                key in entry.satisfies or key == entry.replaces
                for entry in prior_events
            )
        ):
            raise ValueError("Invalid obligation")
    if event.replaces:
        target = next(
            (prior for prior in prior_events if prior.event == event.replaces),
            None,
        )
        if (
            not target
            or target.at > event.at
            or target.available > event.available
            or target.kind != event.kind
            or target.mediation != event.mediation
            or target.duty != event.duty
            or target.obligation != event.obligation
            or target.measures != event.measures
            or target.items != event.items
            or event.replaces in event.satisfies
            or not (
                event.due
                or (
                    event.limit
                    and event.limit.day
                    and event.limit.nature == "express"
                )
            )
            or any(
                prior.replaces == event.replaces
                or event.replaces in prior.satisfies
                for prior in prior_events
            )
        ):
            raise ValueError("Unbound or unresolved extension")
    if event.satisfies:
        check_production(prior_events, event)
        for prior in prior_events:
            if (
                prior.event in event.satisfies
                and prior.mediation == "proposal"
                and not (
                    event.mediation in ("accept", "decline")
                    and event.request == prior.event
                    and event.court_copy
                )
            ):
                raise ValueError("Unrelated mediation response")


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
        if event.satisfies or event.replaces:
            check_changes(ordered[:index], event)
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
