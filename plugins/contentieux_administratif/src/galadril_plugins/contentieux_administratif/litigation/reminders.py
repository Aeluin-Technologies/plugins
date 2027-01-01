"""Reconcile private reminder plans. No email, calendar event or court action is executed."""

from datetime import date, datetime, timedelta
from typing import Annotated, Literal

from galadril_plugin_sdk.instances import InstanceId, InstanceSearch
from pydantic import AwareDatetime, Field

from ..pleadings.graph import PleadingRecords
from .calendar import Act, Kind, schedule
from .conditions import Record
from .exchange import identifier
from .limits import court_clock
from .monitor import CabinetScope, restore_history


class Preferences(Record):
    """Host-provided opt-in. Larger offsets request earlier preparation."""

    offsets: tuple[Annotated[int, Field(ge=0, le=365)], ...] = Field(
        default=(15, 7, 3, 1), max_length=16
    )
    preparation_days: int = Field(default=3, ge=0, le=365)
    critical_days: int = Field(default=7, ge=0, le=365)


class Reminder(Record):
    """Opaque identity and local date only, with no case text, recipients or attachments."""

    key: str
    on: date
    purpose: Literal["prepare", "review", "alert"]


class Delivery(Record):
    """Trusted receipt from a future authorized adapter. Never satisfies an obligation."""

    key: str = Field(pattern="^[a-f0-9]{64}$")
    state: Literal["delivered", "failed", "pending"]
    at: AwareDatetime


async def reminders(
    store: PleadingRecords,
    scope: CabinetScope,
    assessments: tuple[InstanceId, ...],
    now: datetime,
    preferences: Preferences | None = None,
    receipts: tuple[Delivery, ...] = (),
) -> tuple[Reminder, ...]:
    """Replace the previous plan on each refresh. Authorize again before any future handoff."""
    if not preferences:
        return ()
    history = await restore_history(store, scope, assessments, now)
    case = await store.get(scope.case)
    links = await store.search(
        InstanceSearch(symbol="CaseTimeline", related_to=scope.party, limit=64)
    )
    events = {
        target
        for link in links
        if link.body.roles.get("source") == (scope.case,)
        and link.body.roles.get("proceeding") == (scope.proceeding,)
        and link.body.roles.get("recipient") == (scope.party,)
        for target in link.body.roles.get("target", ())
    }
    if len(links) >= 64 or events != {a.event for a in history}:
        raise ValueError("Refresh the authorized calendar")
    active: dict[str, Delivery] = {}
    for receipt in sorted(receipts, key=lambda entry: entry.at):
        if receipt.at > now:
            raise ValueError("Premature reminder receipt")
        if (
            receipt.key not in active
            or active[receipt.key].state != "delivered"
        ):
            active[receipt.key] = receipt
    entries = {a.event: a for a in history}
    plan: dict[str, Reminder] = {}
    for deadline in schedule(history, now):
        act = entries[deadline.event]
        zone = court_clock(act.court_zone)
        release_day = (
            act.available.astimezone(zone) if zone else act.available
        ).date()

        def add(
            on: date,
            purpose: Literal["prepare", "review", "alert"],
            source: Act = act,
        ) -> None:
            key = identifier(
                "reminder/1",
                case.tenant_id,
                case.workspace_id,
                case.installation_id,
                case.actor_id,
                scope.model_dump(),
                source.event,
                source.digest,
                on.isoformat(),
                purpose,
            )
            if key not in active or active[key].state == "failed":
                plan[key] = Reminder(key=key, on=on, purpose=purpose)

        if act.duty in ("unknown", "opponent"):
            add(release_day, "review")
            continue
        if deadline.review or deadline.day is None:
            add(release_day, "review")
        if deadline.day:
            lead = preferences.preparation_days
            if act.kind in (
                Kind.RECAP,
                Kind.REGULARIZE,
                Kind.ORDER,
                Kind.CRYSTALLIZE,
                Kind.REMINDER,
            ):
                lead = max(lead, preferences.critical_days)
            add(
                max(release_day, deadline.day - timedelta(days=lead)),
                "prepare",
            )
            for offset in preferences.offsets:
                on = deadline.day - timedelta(days=offset)
                if on >= release_day:
                    add(on, "alert")
    return tuple(sorted(plan.values(), key=lambda entry: (entry.on, entry.key)))
