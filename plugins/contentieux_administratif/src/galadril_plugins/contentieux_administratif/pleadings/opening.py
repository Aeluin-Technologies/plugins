"""Private, revision-bound identity and forum checks for an initiating application."""

import json
from datetime import date
from typing import Literal
from urllib.parse import urlsplit

from galadril_plugin_sdk.instances import Instance, InstanceId, VaultReference
from galadril_plugins.contentieux_administratif.litigation.dossier import (
    PartyKind,
)
from galadril_plugins.contentieux_administratif.litigation.venue import (
    Orientation,
    venue_review,
)
from galadril_plugins.law.writing import Record
from pydantic import Field, field_validator

from .graph import text


class PartyCheck(Record):
    """Owner findings on a specific Party revision, never fields in an author's answer."""

    party: InstanceId
    revision: int = Field(ge=1)
    identity: Literal["confirmed", "ambiguous", "fictional", "unknown"]
    nature: Literal[
        "individual",
        "private",
        "administration",
        "state",
        "municipality",
        "public_body",
        "unknown",
    ]
    address_kind: Literal[
        "domicile",
        "registered",
        "administrative",
        "secondary",
        "correspondence",
        "unknown",
    ]
    checked_on: date
    source: str = Field(max_length=768, repr=False)
    siren: str | None = Field(default=None, pattern=r"^[0-9]{9}$")
    fingerprint: str | None = Field(
        default=None, pattern=r"^[a-f0-9]{64}$", repr=False
    )

    @field_validator("source")
    @classmethod
    def provenance(cls, value: str) -> str:
        if value.startswith("record:") and value[7:].strip():
            return value
        url = urlsplit(value)
        if (
            url.scheme != "https"
            or not url.hostname
            or url.username
            or url.password
            or url.fragment
        ):
            raise ValueError("Invalid identity source")
        return value

    def valid(self, party: Instance, kind: PartyKind | None, day: date) -> bool:
        if (
            self.identity != "confirmed"
            or self.revision != party.revision
            or self.party != party.instance_id
            or self.checked_on > day
            or not text(party, "name", optional=True)
        ):
            return False
        if self.nature == "individual":
            return (
                kind is PartyKind.NATURAL
                and self.address_kind == "domicile"
                and self.siren is None
            )
        if self.nature == "unknown" or kind is not PartyKind.LEGAL:
            return False
        return self.address_kind == (
            "registered" if self.nature == "private" else "administrative"
        )

    @property
    def introduction(self) -> str:
        if self.nature == "individual":
            return "demeurant"
        if self.nature == "state":
            return "adresse administrative"
        if self.nature == "private":
            return "dont le siège social est situé"
        return "dont le siège administratif est situé"


class Opening(Record):
    """Owner confirmation, kept outside the public filing and all model input."""

    parties: tuple[PartyCheck, ...] = Field(
        min_length=2, max_length=64, repr=False
    )
    party_name: VaultReference = Field(repr=False)
    party_address: VaultReference = Field(repr=False)
    court: InstanceId
    revision: int = Field(ge=1)
    checked_on: date
    assessment: Orientation
    reason: str = Field(min_length=1, max_length=1200, repr=False)

    def matches(self, court: Instance, day: date) -> bool:
        review = venue_review(self.assessment)
        proposal = review.get("court")
        return bool(
            self.assessment.exceptions_checked
            and review["certainty"] == "conditional"
            and self.reason.strip()
            and self.court == court.instance_id
            and self.revision == court.revision
            and self.checked_on <= day
            and proposal
            and proposal == text(court, "name")
        )

    def audit(self) -> str:
        """Save the private reasons and provenance separately, without vault handles."""
        return json.dumps(
            {
                "opening": self.model_dump(
                    mode="json", exclude={"party_name", "party_address"}
                ),
                "venue": venue_review(self.assessment),
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )
