"""Reconcile private retrieval with public placements before any GOL write."""

from datetime import date

from galadril_plugin_sdk.instances import Instance
from galadril_plugins.law.writing import AuthorityId, Record, literal
from pydantic import Field, field_validator

from ..research.piste_references import OfficialVersion
from ..research.temporal import Digest, TemporalReceipt
from .graph import text


class Omission(Record):
    """Justification for keeping a consultation out of the public brief."""

    identifier: AuthorityId
    reason: str = Field(max_length=900)

    @field_validator("reason")
    @classmethod
    def substantive(cls, value: str) -> str:
        return literal(value)


def is_historical(note: Instance) -> bool:
    """Reserve structured hypotheses for the explicit preview path."""
    return text(note, "hypothesis", optional=True).lstrip().startswith("{")


def replay_version(
    note: Instance, pins: frozenset[str], signed_on: date
) -> OfficialVersion:
    """Verify an evaluator-pinned historical record without backdating a real check."""
    proof = TemporalReceipt.model_validate_json(text(note, "hypothesis"))
    source = proof.reading.source.version
    cutoff = proof.reading.cutoff.date()
    proof.verify(source, cutoff)
    if (
        proof.digest() not in pins
        or cutoff > signed_on
        or proof.reading.checked_at is None
        or proof.reading.checked_at.date().isoformat()
        != text(note, "verified_on")
        or text(note, "source_id") != source.identifier
        or text(note, "source_kind")
        != (
            "legislation"
            if source.identifier.startswith("LEGIARTI")
            else "case_law"
        )
        or text(note, "source_version")
        != f"{source.start.isoformat()} | {source.label}"
        or date.fromisoformat(text(note, "applicable_on"))
        not in {u.basis.on for u in proof.uses}
    ):
        raise ValueError("Unbound historical receipt")
    return source


class ResearchReview(Record):
    """The owner supplies the exact signed-in run's authenticated official versions."""

    day: date
    versions: tuple[OfficialVersion, ...] = ()
    receipts: frozenset[str] = frozenset()
    historical: frozenset[Digest] = frozenset()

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
            if self.historical:
                if replay_version(note, self.historical, self.day) != source:
                    raise ValueError("Mismatched historical version")
                continue
            if is_historical(note):
                raise ValueError("Historical review requires a pinned replay")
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
