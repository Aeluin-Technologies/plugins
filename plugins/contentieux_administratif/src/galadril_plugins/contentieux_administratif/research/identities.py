"""Owner-only address specialist. External requests carry only public registry identifiers."""

import asyncio
import hashlib
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID, uuid4

import httpx
from galadril_plugin_sdk.instances import (
    Instance,
    InstanceBody,
    InstanceCommit,
    InstanceStore,
)
from galadril_plugins.law.writing import Record, literal
from pydantic import AwareDatetime, Field

from .orientation import (
    DILA_BASE,
    DirectoryEntry,
    DirectoryPage,
    DirectoryRecord,
    read_directory,
)
from .registry import RegistryQuery, registered_office
from .temporal import Digest

_JO = "https://www.journal-officiel.gouv.fr/api/explore/v2.1/catalog/datasets/jo_associations/records"


class _Notice(DirectoryRecord):
    id: str = Field(pattern=r"^[0-9]+$")
    numero_rna: str
    titre: str
    adresse_actuelle: str
    codepostal_actuel: str = Field(pattern=r"^[0-9]{5}$")
    commune_actuelle: str


class AddressResult(Record):
    """Private receipt, tied to the exact authorized Party head and independent of the model."""

    binding: Digest = Field(repr=False)
    status: Literal[
        "record",
        "candidate",
        "client",
        "closed",
        "identifier_required",
        "unavailable",
        "unconfirmed",
    ]
    checked_at: AwareDatetime
    source: str = Field(default="", repr=False)
    digest: Digest | None = Field(default=None, repr=False)
    name: str | None = Field(default=None, repr=False)
    address: str | None = Field(default=None, repr=False)
    postal: str | None = Field(default=None, repr=False)
    kind: Literal["registered", "administrative", "unknown"] = "unknown"


def _bind(row: Instance) -> str:
    if (
        row.definition.ontology_id != "law.core"
        or row.state != "active"
        or row.definition.symbol != "Party"
        or row.definition.kind != "entity"
    ):
        raise ValueError("Expected active Party")
    return hashlib.sha256(row.model_dump_json().encode()).hexdigest()


async def identify(
    http: httpx.AsyncClient | None,
    row: Instance,
    *,
    allow_live: bool,
    service: UUID | None = None,
    refresh: bool = False,
) -> AddressResult:
    """A closed replay cannot query a live directory, even if a public identifier is known."""
    binding = _bind(row)
    data = row.body.fields

    def unresolved(
        status: Literal[
            "client",
            "closed",
            "identifier_required",
            "unavailable",
            "unconfirmed",
        ],
        source: str = "",
    ) -> AddressResult:
        return AddressResult(
            binding=binding,
            status=status,
            checked_at=datetime.now(UTC),
            source=source,
        )

    if data.get("party_kind") != "legal_person":
        return unresolved("client")
    saved = data.get("public_postal_address")
    if isinstance(saved, str) and saved.strip() and not refresh:
        return AddressResult(
            binding=binding,
            status="record",
            checked_at=datetime.now(UTC),
            address=literal(saved),
        )
    if not allow_live:
        return unresolved("closed")
    if http is None:
        return unresolved("unavailable")
    key = data.get("official_identifier")
    url = ""
    try:
        async with asyncio.timeout(15):
            if service:
                url = DILA_BASE + "/records"
                raw = await read_directory(
                    http,
                    url,
                    f'id="{service}"',
                    "id,nom,code_insee_commune,url_service_public,adresse",
                )
                entry = (
                    DirectoryPage[DirectoryEntry]
                    .model_validate_json(raw)
                    .unique()
                )
                if entry.id != service or not entry.url_service_public.endswith(
                    "/" + str(service)
                ):
                    raise ValueError("Mismatched service")
                (office,) = [
                    a for a in entry.adresse if a.type_adresse == "Adresse"
                ]
                mail = [
                    a
                    for a in entry.adresse
                    if a.type_adresse == "Adresse postale"
                ]
                if len(mail) > 1:
                    raise ValueError("Ambiguous mailing address")
                return AddressResult(
                    binding=binding,
                    status="candidate",
                    checked_at=datetime.now(UTC),
                    name=literal(entry.nom),
                    source=entry.url_service_public,
                    digest=hashlib.sha256(raw).hexdigest(),
                    kind="administrative",
                    address=literal(office.format_postal()),
                    postal=literal(mail[0].format_postal()) if mail else None,
                )
            if isinstance(key, str) and re.fullmatch("W[0-9]{9}", key):
                url = _JO
                raw = await read_directory(
                    http,
                    url,
                    f'numero_rna="{key}"',
                    "id,numero_rna,titre,adresse_actuelle,codepostal_actuel,commune_actuelle",
                )
                notice = (
                    DirectoryPage[_Notice].model_validate_json(raw).unique()
                )
                if (
                    notice.numero_rna != key
                    or not notice.adresse_actuelle.strip()
                    or not notice.commune_actuelle.strip()
                ):
                    raise ValueError("Ambiguous association")
                return AddressResult(
                    binding=binding,
                    status="candidate",
                    checked_at=datetime.now(UTC),
                    name=literal(notice.titre),
                    kind="registered",
                    source="https://www.journal-officiel.gouv.fr/pages/associations-detail-annonce/?q.id=id%3A"
                    + notice.id,
                    digest=hashlib.sha256(raw).hexdigest(),
                    address=literal(
                        f"{notice.adresse_actuelle}, {notice.codepostal_actuel} {notice.commune_actuelle}"
                    ),
                )
            if isinstance(key, str) and re.fullmatch("[0-9]{9}", key):
                lead = await registered_office(
                    http, RegistryQuery(siren=key, kind="private")
                )
                url = str(lead["source"])
                if lead.get("address_status") == "candidate":
                    return AddressResult(
                        binding=binding,
                        status="candidate",
                        checked_at=datetime.now(UTC),
                        name=literal(str(lead["name"])),
                        kind="registered",
                        source=str(lead["directory_url"]),
                        digest=str(lead["directory_sha256"]),
                        address=literal(str(lead["postal_address"])),
                    )
                return unresolved(
                    "unavailable"
                    if lead.get("address_status") == "unavailable"
                    else "unconfirmed",
                    url,
                )
            return unresolved("identifier_required")
    except (TimeoutError, httpx.HTTPError):
        return unresolved("unavailable", url)
    except ValueError:
        return unresolved("unconfirmed", url)


async def persist_reviewed(
    store: InstanceStore,
    party: str,
    receipt: AddressResult,
    *,
    approved_digest: Digest,
) -> Instance:
    """Write a reviewed public lead only through the owner's revision-checked GOL session."""
    row = await store.get(party)
    if (
        row.instance_id != party
        or _bind(row) != receipt.binding
        or receipt.status != "candidate"
        or not receipt.digest
        or not receipt.address
        or not receipt.source
        or row.body.fields.get("party_kind") != "legal_person"
        or row.body.fields.get("public_postal_address")
        or hashlib.sha256(receipt.model_dump_json().encode()).hexdigest()
        != approved_digest
    ):
        raise ValueError("Missing or stale address review")
    body = InstanceBody(
        fields={
            **row.body.fields,
            "public_postal_address": literal(receipt.address),
        },
        roles=row.body.roles,
        documents=row.body.documents,
        assertions=row.body.assertions,
    )
    saved = await store.commit(
        InstanceCommit(
            request_id=str(uuid4()),
            instance_id=party,
            expected_revision=row.revision,
            definition=row.definition,
            body=body,
        )
    )
    current = await store.get(party)
    if (
        saved != current
        or current.body != body
        or current.revision <= row.revision
    ):
        raise ValueError("Address persistence not confirmed")
    return current


@dataclass(frozen=True, slots=True, repr=False)
class DirectorySpecialist:
    """Trusted service mapping comes from the owner's authorization, never from a model."""

    http: httpx.AsyncClient | None
    services: Mapping[str, UUID]
    allow_live: bool = False

    async def __call__(
        self, row: Instance, *, refresh: bool = False
    ) -> AddressResult:
        return await identify(
            self.http,
            row,
            allow_live=self.allow_live,
            service=self.services.get(row.instance_id),
            refresh=refresh,
        )
