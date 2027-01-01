"""Read the public DILA directory without disclosing a name or a case."""

import asyncio
import hashlib
from datetime import UTC, datetime
from uuid import UUID

import httpx
from galadril_plugins.contentieux_administratif.litigation.venue import (
    Orientation as Orientation,
)
from galadril_plugins.contentieux_administratif.litigation.venue import (
    venue_review,
)
from pydantic import BaseModel, ConfigDict, Field, Json, JsonValue

DILA_BASE = "https://api-lannuaire.service-public.gouv.fr/api/explore/v2.1/catalog/datasets/api-lannuaire-administration"
_SCOPE = DILA_BASE + "-locale-competence-geographique/records"


class DirectoryRecord(BaseModel):
    model_config = ConfigDict(strict=True, hide_input_in_errors=True)


class _Match(DirectoryRecord):
    id_service_local: Json[list[UUID]]
    code_insee_commune: str
    nom_commune: str
    code_type_service_local: str


class _Address(DirectoryRecord):
    type_adresse: str
    complement1: str = ""
    complement2: str = ""
    numero_voie: str = ""
    service_distribution: str = ""
    code_postal: str = Field(pattern=r"^[0-9]{5}$")
    nom_commune: str = Field(min_length=1)

    def format_postal(self) -> str:
        if not (self.numero_voie.strip() or self.service_distribution.strip()):
            raise ValueError("Incomplete address")
        return ", ".join(
            filter(
                None,
                (
                    self.complement1,
                    self.complement2,
                    self.numero_voie,
                    self.service_distribution,
                    self.code_postal + " " + self.nom_commune,
                ),
            )
        )


class DirectoryEntry(DirectoryRecord):
    id: UUID
    nom: str
    code_insee_commune: str
    url_service_public: str = Field(
        pattern=r"^https://lannuaire\.service-public\.gouv\.fr/[a-z0-9-]+/[a-z0-9-]+/[a-f0-9-]{36}$"
    )
    adresse: Json[list[_Address]]


class DirectoryPage[T: DirectoryRecord](DirectoryRecord):
    total_count: int
    results: list[T]

    def unique(self) -> T:
        if self.total_count != 1 or len(self.results) != 1:
            raise ValueError("No unique service")
        return self.results[0]


async def read_directory(
    http: httpx.AsyncClient, url: str, where: str, select: str
) -> bytes:
    params = {"where": where, "select": select, "limit": "2"}
    request = httpx.Request(
        "GET", url, params=params, headers={"Accept-Encoding": "identity"}
    )
    response = await http.send(
        request, stream=True, follow_redirects=False, auth=None
    )
    try:
        response.raise_for_status()
        data = bytearray()
        async for part in response.aiter_bytes(chunk_size=8192):
            if len(data) + len(part) > 32768:
                raise ValueError("Oversized directory entry")
            data.extend(part)
        return bytes(data)
    finally:
        await response.aclose()


async def _municipality(
    http: httpx.AsyncClient, code: str
) -> dict[str, JsonValue]:
    raw = await read_directory(
        http,
        _SCOPE,
        f'code_insee_commune="{code}" and code_type_service_local="mairie"',
        "code_insee_commune,nom_commune,code_type_service_local,id_service_local",
    )
    match = DirectoryPage[_Match].model_validate_json(raw).unique()
    if (
        match.code_insee_commune != code
        or match.code_type_service_local != "mairie"
    ):
        raise ValueError("Mismatched municipality")
    (identifier,) = match.id_service_local
    entry = await read_directory(
        http,
        DILA_BASE + "/records",
        f'id="{identifier}"',
        "id,nom,code_insee_commune,url_service_public,adresse",
    )
    service = DirectoryPage[DirectoryEntry].model_validate_json(entry).unique()
    if (
        service.id != identifier
        or service.code_insee_commune != code
        or not service.url_service_public.endswith("/" + str(identifier))
        or service.nom.casefold() != "mairie - " + match.nom_commune.casefold()
    ):
        raise ValueError("Mismatched service")
    postal = [a for a in service.adresse if a.type_adresse == "Adresse postale"]
    (address,) = postal or [
        a for a in service.adresse if a.type_adresse == "Adresse"
    ]
    label = address.format_postal()
    if not label.isprintable() or len(label) > 360:
        raise ValueError("Invalid address")
    return {
        "municipality": code,
        "service": service.nom,
        "postal_address": label,
        "address_kind": "correspondence",
        "source": service.url_service_public,
        "consulted": datetime.now(UTC).isoformat(),
        "directory_sha256": hashlib.sha256(entry).hexdigest(),
        "mapping_sha256": hashlib.sha256(raw).hexdigest(),
        "address_status": "candidate",
    }


async def orient(
    http: httpx.AsyncClient, request: Orientation
) -> dict[str, JsonValue]:
    """Keep geographic selection separate from a revocable public address lead."""
    answer = venue_review(request)
    if request.municipality:
        try:
            async with asyncio.timeout(12):
                answer.update(await _municipality(http, request.municipality))
        except (httpx.HTTPError, TimeoutError):
            answer["address_status"] = "unavailable"
        except ValueError:
            answer["address_status"] = "unconfirmed"
    return answer
