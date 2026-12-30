"""Read-only, host-side Law 0.4.0 to 0.5.0 transition across installations.

Never issue a write, transplant a grant or manufacture an active instance.
The old record stays under the authority of the original installation.
"""

import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from hashlib import sha256
from typing import Literal

import httpx
from galadril_plugin_clients.instances import GatewayInstances, InstanceSettings
from galadril_plugin_sdk.instances import (
    DefinitionPin,
    Instance,
    InstanceContext,
    InstanceDescription,
    InstanceId,
    InstanceSchema,
)
from pydantic import BaseModel, ConfigDict, Field

_RELEASES = {
    "law.algorithm.open_case": "law.algorithm.open_case",
    "recours_contentieux_administratif.algorithm.propose_evidence": "contentieux_administratif.algorithm.propose_evidence",
}


_PUBLICATIONS = {
    ("law.socle", "0.7.0"): ("law.core", "0.8.0"),
    ("law.ecritures", "0.6.0"): ("law.filings", "0.8.0"),
    ("law.moyens", "0.5.0"): ("law.arguments", "0.8.0"),
    ("law.preuves", "0.5.0"): ("law.evidence", "0.8.0"),
    ("law.contentieux", "0.5.0"): ("law.litigation", "0.8.0"),
    ("law.correspondence", "1.1.0"): ("law.correspondence", "1.2.0"),
    ("law.administratif", "0.6.0"): ("law.administratif", "0.8.0"),
    ("law.judiciaire", "0.5.0"): ("law.judiciaire", "0.8.0"),
    ("law.penal", "0.5.0"): ("law.penal", "0.8.0"),
}


class TransitionRejected(ValueError):
    """No compatible view. Do not retry with a wider set of permissions."""


def _require(valid: bool) -> None:
    if not valid:
        raise TransitionRejected("Historical transition unavailable")


@dataclass(frozen=True, repr=False)
class Endpoint:
    """Trusted host configuration. Each deployment supplies its own credential."""

    settings: InstanceSettings
    http: httpx.AsyncClient
    credential: Callable[[], Awaitable[str]]

    def client(self) -> GatewayInstances:
        """Create a fresh adapter for the fixed, authenticated Gateway API."""
        return GatewayInstances(self.settings, self.http, self.credential)

    def fingerprint(self) -> str:
        """Bind checkpoints to the gateway, subject, installation and live release."""
        return sha256(self.settings.model_dump_json().encode()).hexdigest()


class _Contract(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        frozen=True,
        hide_input_in_errors=True,
        revalidate_instances="always",
    )


class Entry(_Contract):
    """Record two separate definitions without changing source provenance."""

    instance_id: InstanceId = Field(repr=False)
    revision: int = Field(ge=1, le=2**63 - 1)
    source: DefinitionPin
    target: DefinitionPin


class Checkpoint(_Contract):
    """A bounded review record, never accepted as a read credential."""

    version: Literal["law-transition-v1"]
    origin: str = Field(pattern=r"^[a-f0-9]{64}$")
    destination: str = Field(pattern=r"^[a-f0-9]{64}$")
    root: InstanceId = Field(repr=False)
    entries: tuple[Entry, ...] = Field(min_length=1, max_length=64, repr=False)


@dataclass(frozen=True, repr=False)
class HistoricalView:
    """Temporary human-facing index over one original authorized neighborhood."""

    checkpoint: Checkpoint
    original: InstanceContext

    def lookup(self, qualified_symbol: str) -> tuple[Instance, ...]:
        """Resolve a canonical key to its original records, preserving their pins."""
        return tuple(
            row
            for entry, row in zip(
                self.checkpoint.entries, self.original.instances, strict=True
            )
            if f"{entry.target.ontology_id}::{entry.target.symbol}"
            == qualified_symbol
        )


def _validate_pair(source: InstanceSettings, target: InstanceSettings) -> None:
    _require(
        source.tenant_id == target.tenant_id
        and source.actor_id == target.actor_id
        and source.workspace_selector == target.workspace_selector
        and source.installation_id != target.installation_id
    )
    _require(
        _RELEASES.get(source.capability_id) == target.capability_id
        and (source.version, target.version) == ("0.4.0", "0.5.0")
        and (source.context.ontology_id, target.context.ontology_id)
        == ("law.socle", "law.core")
    )


def _qualified(schema: InstanceSchema, pin: DefinitionPin) -> None:
    expected = f"{pin.ontology_id}::{pin.symbol}"
    _require(
        schema.key == expected
        and all(
            field.key == f"{expected}.{field.name}"
            for field in schema.properties
        )
    )


def check_pin_pair(before: DefinitionPin, after: DefinitionPin) -> None:
    """Check proposed pin correspondence for the nine Law modules.

    Use only on metadata already authorized by the host. This check grants
    no access, proves no schema equivalence and never rewrites either pin.
    """
    _require(
        _PUBLICATIONS.get((before.ontology_id, before.module_version))
        == (after.ontology_id, after.module_version)
        and before.kind == after.kind
        and before.symbol == after.symbol
        and before.generation != after.generation
        and before.sha256 != after.sha256
    )


def _core_reference(value: str) -> str:
    """Translate a qualified core symbol or nested Gateway type name."""
    return re.sub(r"(^|<)law[.]socle::", r"\1law.core::", value)


def _compatible(old: InstanceDescription, new: InstanceDescription) -> None:
    """Compare only projected metadata under the approved namespace change."""
    check_pin_pair(old.definition, new.definition)
    before, after = old.projection, new.projection
    _qualified(before, old.definition)
    _qualified(after, new.definition)
    _require(
        tuple(
            (field.name, _core_reference(field.type_name))
            for field in before.properties
        )
        == tuple((field.name, field.type_name) for field in after.properties)
    )
    _require(
        tuple(
            (
                role.name,
                _core_reference(role.target),
                role.minimum,
                role.maximum,
            )
            for role in before.roles
        )
        == tuple(
            (role.name, role.target, role.minimum, role.maximum)
            for role in after.roles
        )
    )
    _require(tuple(map(_core_reference, before.references)) == after.references)


def _check_links(
    context: InstanceContext, symbols: dict[str, InstanceDescription]
) -> None:
    records = {
        row.instance_id: row.definition.symbol for row in context.instances
    }
    for row in context.instances:
        definition = symbols[row.definition.symbol]
        schema = definition.projection
        _require(definition.definition == row.definition)
        _require(
            row.body.fields.keys()
            <= {field.name for field in schema.properties}
        )
        _require(row.body.roles.keys() <= {role.name for role in schema.roles})
        for role in schema.roles:
            targets = row.body.roles.get(role.name, ())
            _require(
                len(targets) >= role.minimum
                and (role.maximum is None or len(targets) <= role.maximum)
            )
            for link in targets:
                _require(
                    link in records
                    and role.target == f"law.socle::{records[link]}"
                )


def _same_publication(targets: dict[str, InstanceDescription]) -> None:
    _require(
        len(
            {
                (
                    item.definition.generation,
                    item.definition.source_revision,
                    item.definition.sha256,
                )
                for item in targets.values()
            }
        )
        == 1
    )


class Transition:
    """Resolve canonical names in the trusted host without cross-release writes."""

    def __init__(self, source: Endpoint, target: Endpoint) -> None:
        _validate_pair(source.settings, target.settings)
        self._source = source
        self._target = target

    async def _read(self, root: str) -> InstanceContext:
        rows = await self._source.client().context(root)
        return InstanceContext(
            version=1,
            instances=tuple(
                sorted(rows.instances, key=lambda row: row.instance_id)
            ),
        )

    async def _resolve(self, root: str) -> HistoricalView:
        context = await self._read(root)
        _require(
            len(context.instances) <= self._target.settings.context.max_nodes
        )
        source, target = self._source.client(), self._target.client()
        originals: dict[str, InstanceDescription] = {}
        targets: dict[str, InstanceDescription] = {}
        for symbol in sorted(
            {row.definition.symbol for row in context.instances}
        ):
            originals[symbol] = await source.describe(symbol)
            targets[symbol] = await target.describe(symbol)
            _compatible(originals[symbol], targets[symbol])
        _same_publication(targets)
        _check_links(context, originals)
        _require(await self._read(root) == context)
        checkpoint = Checkpoint(
            version="law-transition-v1",
            origin=self._source.fingerprint(),
            destination=self._target.fingerprint(),
            root=root,
            entries=tuple(
                Entry(
                    instance_id=row.instance_id,
                    revision=row.revision,
                    source=row.definition,
                    target=targets[row.definition.symbol].definition,
                )
                for row in context.instances
            ),
        )
        return HistoricalView(checkpoint, context)

    async def prepare(self, root: str) -> Checkpoint:
        """Resolve both publications for review without retaining object bodies."""
        return (await self._resolve(root)).checkpoint

    async def project(self, checkpoint: Checkpoint) -> HistoricalView:
        """Resume from a reviewed checkpoint, rejecting changed pins or access."""
        reviewed = Checkpoint.model_validate(checkpoint)
        _require(
            reviewed.origin == self._source.fingerprint()
            and reviewed.destination == self._target.fingerprint()
        )
        view = await self._resolve(reviewed.root)
        _require(view.checkpoint == reviewed)
        return view

    async def restore(self, checkpoint: Checkpoint) -> InstanceContext:
        """Leave the view and reopen only the original, still authorized context."""
        reviewed = Checkpoint.model_validate(checkpoint)
        _require(reviewed.origin == self._source.fingerprint())
        context = await self._read(reviewed.root)
        _require(
            tuple(
                (row.instance_id, row.revision, row.definition)
                for row in context.instances
            )
            == tuple(
                (entry.instance_id, entry.revision, entry.source)
                for entry in reviewed.entries
            )
        )
        return context
