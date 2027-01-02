"""Read a public SIRENE head-office lead through the official company directory.

The search API exposes SIRENE and RNE update dates. They do not prove an
independent RNE consultation or establish the identity of a case party.
"""

import asyncio
import hashlib
from datetime import UTC, datetime
from typing import Annotated, Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, JsonValue, field_validator

_ENDPOINT = "https://recherche-entreprises.api.gouv.fr/search"
Kind = Literal["private", "administration", "public_body", "municipality"]
_Label = Annotated[str, Field(min_length=1, max_length=360)]


def _check_digits(number: str) -> bool:
    total = 0
    for index, character in enumerate(reversed(number)):
        value = int(character) * (1 + index % 2)
        total += value if value < 10 else value - 9
    return total > 0 and total % 10 == 0


class RegistryQuery(BaseModel):
    """Only the public SIREN of an identified legal entity may leave the workspace."""

    model_config = ConfigDict(
        strict=True, extra="forbid", frozen=True, hide_input_in_errors=True
    )
    siren: str = Field(pattern=r"^[0-9]{9}$")
    kind: Kind

    @field_validator("siren")
    @classmethod
    def validate_siren(cls, number: str) -> str:
        if not _check_digits(number):
            raise ValueError("Invalid SIREN check digit")
        return number


class _Record(BaseModel):
    model_config = ConfigDict(strict=True, hide_input_in_errors=True)


class _Office(_Record):
    siret: str = Field(pattern=r"^[0-9]{14}$")
    est_siege: bool
    etat_administratif: Literal["A"]
    statut_diffusion_etablissement: Literal["O"]
    adresse: _Label
    code_postal: str = Field(pattern=r"^[0-9]{5}$")
    libelle_commune: _Label
    libelle_voie: _Label

    def valid_for(self, siren: str) -> bool:
        return (
            self.est_siege
            and self.siret.startswith(siren)
            and _check_digits(self.siret)
            and self.adresse.isprintable()
            and self.adresse.endswith(
                f" {self.code_postal} {self.libelle_commune}"
            )
            and bool(self.libelle_voie.strip())
            and self.libelle_voie
            in self.adresse.removesuffix(
                f" {self.code_postal} {self.libelle_commune}"
            )
        )


class _Entity(_Record):
    siren: str
    siren_conserve: None = None
    nature_juridique: str = Field(pattern=r"^[0-9]{4}$")
    etat_administratif: Literal["A"]
    statut_diffusion: Literal["O"]
    nom_raison_sociale: _Label
    siege: _Office
    date_mise_a_jour_insee: datetime | None = None
    date_mise_a_jour_rne: datetime | None = None


class _Search(_Record):
    total_results: int
    results: list[_Entity]


def _category(code: str) -> Kind | None:
    """Conservative subset of INSEE CJ, https://xml.insee.fr/schema/cj-enum.html."""
    if code == "7210":
        return "municipality"
    if (
        code in {"7220", "7225", "7229", "7230"}
        or code.startswith("71")
        and code != "7190"
    ):
        return "administration"
    if code.startswith("73") or code in {"4110", "4120", "4140"}:
        return "public_body"
    if (
        code[:2]
        in {
            "51",
            "52",
            "53",
            "54",
            "55",
            "56",
            "57",
            "58",
            "61",
            "62",
            "63",
            "64",
            "65",
            "69",
            "82",
            "83",
            "84",
            "91",
            "92",
            "93",
            "99",
        }
        and code != "9210"
    ):
        return "private"
    return None


async def _read(http: httpx.AsyncClient, query: httpx.Request) -> bytes:
    response = await http.send(
        query, auth=None, follow_redirects=False, stream=True
    )
    try:
        response.raise_for_status()
        data = bytearray()
        async for part in response.aiter_bytes(chunk_size=8192):
            if len(data) + len(part) > 65536:
                raise ValueError("Oversized directory entry")
            data.extend(part)
        return bytes(data)
    finally:
        await response.aclose()


def _candidate(raw: bytes, request: RegistryQuery) -> dict[str, JsonValue]:
    search = _Search.model_validate_json(raw)
    if search.total_results != 1 or len(search.results) != 1:
        raise ValueError("Legal entity not uniquely identified")
    entity = search.results[0]
    if (
        entity.siren != request.siren
        or _category(entity.nature_juridique) != request.kind
        or not entity.nom_raison_sociale.strip()
        or not entity.nom_raison_sociale.isprintable()
        or not entity.siege.valid_for(request.siren)
    ):
        raise ValueError("Public legal identity not confirmed")
    lead: dict[str, JsonValue] = {
        "status": "review",
        "address_status": "candidate",
        "name": entity.nom_raison_sociale,
        "legal_category": entity.nature_juridique,
        "siret": entity.siege.siret,
        "postal_address": entity.siege.adresse,
        "address_kind": "registered"
        if request.kind == "private"
        else "administrative",
        "directory_sha256": hashlib.sha256(raw).hexdigest(),
        "directory_url": "https://annuaire-entreprises.data.gouv.fr/etablissement/"
        + entity.siege.siret,
    }
    if entity.date_mise_a_jour_insee:
        lead["insee_updated"] = entity.date_mise_a_jour_insee.isoformat()
    if entity.date_mise_a_jour_rne:
        lead["rne_updated"] = entity.date_mise_a_jour_rne.isoformat()
    return lead


async def registered_office(
    http: httpx.AsyncClient, request: RegistryQuery
) -> dict[str, JsonValue]:
    """Supply a lead, never mark a party verified or silently substitute another address."""
    # Construct independently of client defaults to exclude credentials, cookies and case metadata.
    query = httpx.Request(
        "GET",
        _ENDPOINT,
        params={
            "q": request.siren,
            "minimal": "true",
            "include": "siege",
            "per_page": "2",
        },
        headers={"Accept-Encoding": "identity"},
    )
    result: dict[str, JsonValue] = {
        "status": "unresolved",
        "kind": request.kind,
        "siren": request.siren,
        "source": str(query.url),
    }
    try:
        async with asyncio.timeout(12):
            raw = await _read(http, query)
        result.update(_candidate(raw, request))
    except (httpx.HTTPError, TimeoutError):
        result["address_status"] = "unavailable"
    except ValueError:
        result["address_status"] = "unconfirmed"
    result["consulted"] = datetime.now(UTC).isoformat()
    return result
