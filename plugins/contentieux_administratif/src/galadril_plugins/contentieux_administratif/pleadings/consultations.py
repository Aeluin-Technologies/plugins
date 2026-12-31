"""Reconcile private retrieval with public placements before any GOL write."""

from datetime import date

from galadril_plugin_sdk.instances import Instance
from galadril_plugins.law.writing import AuthorityId, Record, literal
from pydantic import Field, field_validator

from ..research.piste_references import OfficialVersion
from .graph import text


class Omission(Record):
    """Justification for keeping a consultation out of the public brief."""

    identifier: AuthorityId
    reason: str = Field(max_length=900)

    @field_validator("reason")
    @classmethod
    def substantive(cls, value: str) -> str:
        return literal(value)


class ResearchReview(Record):
    """The owner supplies the exact signed-in run's authenticated official versions."""

    day: date
    versions: tuple[OfficialVersion, ...] = ()
    receipts: frozenset[str] = frozenset()

    def reconcile(
        self, cited: set[str], omitted: tuple[Omission, ...]
    ) -> dict[str, OfficialVersion]:
        """Every consultation is cited or explicitly set aside, never both."""
        available = {row.identifier: row for row in self.versions}
        if (
            len(available) != len(self.versions)
            or frozenset(row.fingerprint() for row in self.versions)
            != self.receipts
        ):
            raise ValueError("Ambiguous or missing consultation receipt")
        discarded = {row.identifier for row in omitted}
        if (
            len(discarded) != len(omitted)
            or discarded & cited
            or discarded | cited != available.keys()
        ):
            raise ValueError("Unreconciled legal authorities")
        return available

    def verify(
        self,
        notes: tuple[Instance, ...],
        cited: set[str],
        omitted: tuple[Omission, ...],
    ) -> None:
        """Bind dated GOL notes to actual versions, independently of legal relevance."""
        versions = self.reconcile(cited, omitted)
        if (
            len(notes) != len(cited)
            or {text(row, "source_id") for row in notes} != cited
        ):
            raise ValueError("Mismatch between cited and selected research")
        for note in notes:
            source = versions[text(note, "source_id")]
            day = date.fromisoformat(text(note, "applicable_on"))
            checked = date.fromisoformat(text(note, "verified_on"))
            if (
                not source.applies(day)
                or day > self.day
                or not source.start <= checked <= self.day
                or text(note, "source_version")
                != f"{source.start.isoformat()} | {source.label}"
                or text(note, "source_kind")
                != (
                    "legislation"
                    if source.identifier.startswith("LEGIARTI")
                    else "case_law"
                )
            ):
                raise ValueError("Mismatched or inapplicable consultation")
