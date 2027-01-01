"""Lossless GOL migration planning for the linked-proceedings publication."""

from galadril_plugin_sdk.instances import (
    DefinitionPin,
    Instance,
    InstanceCommit,
    InstanceId,
    InstanceMigration,
)

_ADDED_FIELDS = {
    "Filing": {"joinder_requested"},
    "JudicialDecision": {"formal_joinder", "reasons"},
    "Party": {"official_identifier"},
    "ContestedAct": {"official_identifier"},
    "Proceeding": {"opened_on"},
    "Exhibit": {
        "author",
        "document_date",
        "source_communication",
        "restrictions",
        "page_count",
        "party",
        "proceeding",
        "source_revision",
        "production_receipt",
        "communicated_by",
        "communicated_at",
        "communication_receipt",
        "communicated_to",
    },
}

_PUBLICATIONS = {
    "law.core": ("0.9.0", "0.10.0"),
    "law.administratif": ("0.9.0", "0.10.0"),
    "law.judiciaire": ("0.9.0", "0.10.0"),
    "law.penal": ("0.9.0", "0.10.0"),
    "law.filings": ("0.9.0", "0.10.0"),
    "law.arguments": ("0.9.0", "0.10.0"),
    "law.evidence": ("0.9.0", "0.10.0"),
    "law.litigation": ("0.9.0", "0.10.0"),
    "law.correspondence": ("1.3.0", "1.4.0"),
}


def _scope(row: Instance) -> tuple[str, ...]:
    pin = row.definition
    return (
        row.tenant_id,
        row.actor_id,
        row.workspace_id,
        row.installation_id,
        pin.ontology_id,
        pin.module_version,
        pin.generation,
        pin.source_revision,
        pin.sha256,
    )


def _shared_shape(row: Instance, target: DefinitionPin) -> bool:
    source = row.definition
    pair = _PUBLICATIONS.get(source.ontology_id)
    if not pair or (source.module_version, target.module_version) not in (
        pair,
        pair[::-1],
    ):
        return False
    if source.ontology_id != "law.core":
        return True
    if source.symbol in {
        "ProceedingLink",
        "ExhibitReference",
        "WorkDocument",
        "JoinderReview",
    }:
        return False
    return not any(
        name in row.body.fields for name in _ADDED_FIELDS.get(source.symbol, ())
    )


def plan_migration(
    heads: tuple[Instance, ...],
    targets: tuple[DefinitionPin, ...],
    request_ids: tuple[InstanceId, ...],
) -> InstanceMigration:
    """Prepare a reviewed migration or rollback without submitting writes.

    Pass a fresh, authorized connected aggregate with corresponding target
    definitions from the approved publication. Gateway must still check graph
    closure, scope, revision, documents and access before an atomic commit.
    Reverse by supplying fresh heads and previous pins with new request IDs.
    Never coerce legacy relations to confirmed links, or drop new metadata
    to force a downgrade. Keep incompatible records under their existing pins.
    """
    if (
        not 1 <= len(heads) <= 64
        or len(heads) != len(targets)
        or len(request_ids) != len(heads)
    ):
        raise ValueError("Expected one bounded linked migration")
    scope = _scope(heads[0])
    commands: list[InstanceCommit] = []
    for row, pin, request_id in zip(heads, targets, request_ids, strict=True):
        if (
            row.state != "active"
            or _scope(row) != scope
            or not _shared_shape(row, pin)
        ):
            raise ValueError("No lossless linked migration")
        commands.append(
            InstanceCommit(
                instance_id=row.instance_id,
                request_id=request_id,
                expected_revision=row.revision,
                definition=pin,
                migrate_from=row.definition,
                body=row.body.model_copy(deep=True),
            )
        )
    return InstanceMigration(replacements=tuple(commands))
