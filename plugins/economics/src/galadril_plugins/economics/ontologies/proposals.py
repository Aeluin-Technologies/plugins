"""Map decoded Eurostat evidence to host-reviewed instance proposals."""

import json
from datetime import UTC, datetime, timedelta

from galadril_plugin_sdk.instances import (
    InstanceBody,
    InstanceId,
    InstanceProposal,
)
from pydantic import TypeAdapter

from ..sdmx import Observation
from ..sdmx.observations import instant

_ID = TypeAdapter(InstanceId)


def _instant(value: datetime) -> str:
    """Encode i64 epoch microseconds as decimal text without a float roundtrip."""
    return str(
        (value - datetime(1970, 1, 1, tzinfo=UTC)) // timedelta(microseconds=1)
    )


def propose_eurostat(
    row: Observation,
    *,
    publication: InstanceId,
    capture: InstanceId,
    series: InstanceId,
) -> tuple[InstanceProposal, InstanceProposal, InstanceProposal]:
    """Project a public Eurostat row in publication, capture, observation order.

    The host supplies distinct references and must check each tenant, pin,
    ordered series key and write scope. The proposal cannot commit a change.
    The revision token is opaque. No prior observation is inferred from it.

    Raises:
        ValueError: Invalid identities, non-public data or SDK budget exceeded.
    """
    for reference in (publication, capture, series):
        _ID.validate_python(reference, strict=True)
    if len({publication, capture, series}) != 3:
        raise ValueError("ambiguous economic references")
    if row.confidentiality or not row.dataflow.startswith("ESTAT:"):
        raise ValueError("expected public Eurostat row")

    release = InstanceProposal(
        symbol="Publication",
        body=InstanceBody(
            fields={
                "provider": "ESTAT",
                "published_at_unix_us": _instant(row.published_at)
                if row.published_at is not None
                else None,
                "vintage": row.vintage,
                "source_updated": row.source_updated,
            }
        ),
    )
    acquisition = InstanceProposal(
        symbol="Capture",
        body=InstanceBody(
            fields={
                "publication": publication,
                "acquired_at_unix_us": _instant(row.acquired_at),
                "payload_sha256": row.payload_sha256,
                "structure_sha256": row.structure_sha256,
            }
        ),
    )
    measurement = InstanceProposal(
        symbol="Observation",
        body=InstanceBody(
            fields={
                "capture": capture,
                "series": series,
                "period": row.period,
                "value": str(row.value) if row.value is not None else None,
                "status": "observed" if row.value is not None else "missing",
                "flag": row.flag,
                "confidentiality": row.confidentiality,
                "source_revision": row.revision,
            }
        ),
    )
    return release, acquisition, measurement


def propose_availability(
    row: Observation, *, cutoff: datetime
) -> InstanceProposal:
    """Supply facts for one revision of a Gateway knowledge partition.

    A release timestamp or an archive identifier may be absent. Unknown
    premises stay absent. GOL alone evaluates the signed historical rule.

    Raises:
        ValueError: Cutoff lacks a timezone, data is restricted or too large.
    """
    when = instant(cutoff)
    if row.confidentiality:
        raise ValueError("expected public observation")
    facts = [("AcquiredByCutoff", row.acquired_at > when)]
    if row.published_at is not None:
        facts.append(("PublishedByCutoff", row.published_at > when))
    if row.vintage:
        facts.append(("ArchivedEdition", False))
    observations = [
        {"predicate": name, "arguments": ["Vintage"], "refuted": refuted}
        for name, refuted in facts
    ]
    return InstanceProposal(
        symbol="AvailabilityEvidence",
        body=InstanceBody(
            fields={
                "payload_sha256": row.payload_sha256,
                "series_key": json.dumps(
                    (row.dataflow, row.dimensions), separators=(",", ":")
                ),
                "period": row.period,
                "cutoff_unix_us": _instant(when),
                "acquired_at_unix_us": _instant(row.acquired_at),
                "published_at_unix_us": _instant(row.published_at)
                if row.published_at is not None
                else None,
                "vintage": row.vintage,
                "source_revision": row.revision,
                "observations": json.dumps(observations, separators=(",", ":")),
            }
        ),
    )
