"""Owner-side roll of appearances, independent of the writer and of the court bundle."""

import hashlib
import unicodedata
from datetime import UTC, datetime
from typing import Literal

from galadril_plugins.law.strategy import Key
from galadril_plugins.law.writing import Record
from pydantic import AwareDatetime, Field

from ..research.temporal import Digest


def fingerprint(value: str) -> str:
    """Compare rendered fragments locally, preserving punctuation and word boundaries."""
    normalized = " ".join(unicodedata.normalize("NFKC", value).split())
    if not normalized:
        raise ValueError("Empty identity fragment")
    return hashlib.sha256(normalized.encode()).hexdigest()


class AppearanceCheck(Record):
    """Owner evidence for one participant. Never accept these assertions from Scribe."""

    party: Key
    side: Literal["claimant", "respondent", "beneficiary"]
    nature: Literal["individual", "private", "public"]
    representation_checked: bool
    source: Literal["vault", "directory", "record", "closed", "unavailable"]
    receipt: Digest = Field(repr=False)
    available_at: AwareDatetime | None = None
    address_kind: Literal[
        "domicile",
        "registered",
        "administrative",
        "correspondence",
        "secondary",
        "unknown",
    ]
    name_hash: Digest = Field(repr=False)
    address_hash: Digest | None = Field(default=None, repr=False)
    confirmed: bool = False

    def issues(self, cutoff: datetime) -> tuple[str, ...]:
        """A contact in an act or a live registry hit alone cannot certify a seat."""
        if self.available_at and self.available_at.astimezone(
            UTC
        ) > cutoff.astimezone(UTC):
            raise ValueError("Future party evidence")
        if self.nature == "individual" and self.source == "directory":
            raise ValueError("Private domicile lookup forbidden")
        expected = {
            "individual": "domicile",
            "private": "registered",
            "public": "administrative",
        }
        issues: list[str] = []
        if self.source in ("closed", "unavailable"):
            issues.append("lookup." + self.party)
        if not (
            self.confirmed
            and self.address_hash
            and self.available_at
            and self.address_kind == expected[self.nature]
        ):
            issues.append("address." + self.party)
        if not self.representation_checked:
            issues.append("representation." + self.party)
        return tuple(issues)


class PartyRegister(Record):
    """Obtain from the current mandate and proceeding, never from generated appearances."""

    scope: Digest
    mandate_receipt: Digest = Field(repr=False)
    members: tuple[AppearanceCheck, ...] = Field(
        min_length=2, max_length=64, repr=False
    )
    diagnostic_reason: str | None = Field(
        default=None, min_length=1, max_length=500, repr=False
    )

    def verify(
        self, scope: str, parties: tuple[str, ...], cutoff: datetime
    ) -> tuple[str, ...]:
        expected = {p.party for p in self.members}
        if (
            scope != self.scope
            or len(expected) != len(self.members)
            or expected != set(parties)
            or len(parties) != len(expected)
            or not {"claimant", "respondent"} <= {p.side for p in self.members}
        ):
            raise ValueError("Incomplete or unbound party register")
        issues = tuple(
            issue for p in self.members for issue in p.issues(cutoff)
        )
        if issues and not (self.diagnostic_reason or "").strip():
            raise ValueError(
                "Incomplete party identification: " + ", ".join(issues)
            )
        return issues

    def check_projection(
        self, rows: tuple[tuple[str, str, str, str], ...]
    ) -> None:
        """Check each ordered (alias, role, name, address) extracted at one trusted boundary."""
        for member, (key, side, name, address) in zip(
            self.members, rows, strict=True
        ):
            if (
                member.party != key
                or member.side != side
                or member.name_hash != fingerprint(name)
                or not member.address_hash
                or member.address_hash != fingerprint(address)
            ):
                raise ValueError("Party projection mismatch")
