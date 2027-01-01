"""Persist one audit per authorized timeline release using law.core's existing deadline relation."""

import json

from galadril_plugin_sdk.instances import Instance, InstanceSearch
from pydantic import JsonValue

from ..pleadings.authoring import Writer
from ..pleadings.graph import Evidence, one
from .calendar import Act, Kind

_RULES = {
    Kind.REGULARIZE: "R.612-1",
    Kind.RECAP: "R.611-8-1",
    Kind.FORECAST: "R.611-11-1",
    Kind.REMINDER: "R.612-3",
    Kind.ORDER: "R.613-1",
    Kind.LIMITED: "R.613-1-1",
    Kind.SUMMONS: "R.613-2",
    Kind.REOPEN: "R.613-4",
}


async def journal(
    evidence: Evidence,
    writer: Writer,
    case: Instance,
    proceeding: Instance,
    party: Instance,
    row: Instance,
    act: Act,
) -> None:
    """Append on the serialized receipt path, including uncertain results, without legal strategy."""
    limit = act.limit
    if not limit or (
        not limit.clauses
        and act.court_copy
        and not act.due
        and not act.tele_recours
    ):
        return
    rule = limit.rule
    candidate = (
        "R.213-5"
        if act.mediation == "proposal"
        else _RULES.get(act.kind, "court-instruction")
    )
    trace = json.dumps(
        {
            "event": act.event,
            "recipient": party.instance_id,
            "revision": row.revision,
            "digest": act.digest,
            "available": act.available.isoformat(),
            "act": act.at.isoformat(),
            "zone": act.court_zone,
            "notified": act.notified_at.isoformat()
            if act.notified_at
            else None,
            "receipt": act.tele_recours.model_dump(
                mode="json", exclude_none=True
            )
            if act.tele_recours
            else None,
            "replaces": act.replaces,
            "calculation": limit.model_dump(mode="json", exclude_none=True),
            "status": "tentative" if limit.review or not rule else "confirmed",
            "action": act.mediation or act.obligation or act.kind.value,
            "obligated": act.duty or "unknown",
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )
    if len(trace.encode()) > 32768:
        raise ValueError("Review oversized deadline evidence")
    fields: dict[str, JsonValue] = {
        "trigger_date": (limit.legal_start or act.at.date()).isoformat(),
        "rule_id": rule.rule if rule else candidate,
        "rule_version": rule.version if rule else "unverified",
        "assumptions": trace,
    }
    if limit.legal_day:
        fields["candidate_date"] = limit.legal_day.isoformat()
    links = await evidence.links(
        "CaseDeadlines",
        triggering_event=row.instance_id,
        source=case.instance_id,
        proceeding=proceeding.instance_id,
    )
    if links:
        targets = one(links).body.roles["target"]
        if (
            len(targets) != 1
            or (await evidence.entity(targets[0], "DeadlineReview")).body.fields
            != fields
        ):
            raise ValueError("Conflicting deadline review")
        return
    existing = await evidence.store.search(
        InstanceSearch(
            symbol="DeadlineReview", fields={"assumptions": trace}, limit=2
        )
    )
    if existing:
        target = await evidence.entity(
            one(existing).instance_id, "DeadlineReview"
        )
        if target.body.fields != fields:
            raise ValueError("Inconsistent deadline review")
    else:
        target = await writer.entity(
            "DeadlineReview", documents=row.body.documents, **fields
        )
    await writer.link(
        "CaseDeadlines",
        source=case,
        proceeding=proceeding,
        triggering_event=row,
        target=target,
    )
