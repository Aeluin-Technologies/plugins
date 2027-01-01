"""Private, proposition-specific applicability. Only an authenticated reviewer supplies evidence."""

from datetime import UTC, date, datetime
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    model_validator,
)

from .temporal import Digest, Justification


class Grade(StrEnum):
    VERIFIED = "verified"
    STRONG = "strongly_supported"
    PLAUSIBLE = "plausible_uncertain"
    CONTESTED = "seriously_contested"
    EXCLUDED = "inapplicable"
    UNVERIFIED = "authenticity_unverified"


class Check(BaseModel):
    """The host records successful and failed lookups, without untrusted URLs."""

    model_config = ConfigDict(
        extra="forbid", frozen=True, hide_input_in_errors=True
    )
    kind: Literal[
        "chronology", "creator", "publication", "amendment", "transition"
    ]
    identifier: Annotated[
        str, Field(pattern=r"^(?:LEGIARTI|JORFTEXT|JORFARTI)[0-9]{12}$")
    ]
    outcome: Literal[
        "matched", "missing", "conflict", "unavailable", "unresolved"
    ]
    provision: Annotated[str, Field(pattern=r"^JORFARTI[0-9]{12}$")] | None = (
        None
    )
    digest: Digest | None = None
    available_on: date | None = None

    @model_validator(mode="after")
    def evidence(self) -> Self:
        if self.outcome == "matched" and not self.digest:
            raise ValueError("Missing official record")
        return self


class Assessment(BaseModel):
    """Host adjudication for one statute. No implicit date or verified reading.

    Dates refer to the reviewed text, not the current law. A separate transition
    receipt is required to displace an ordinary interval. Judgments keep their
    interpretation-specific path. Only the evaluator can inspect withheld records.
    """

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        hide_input_in_errors=True,
        str_strip_whitespace=True,
    )
    identifier: Annotated[str, Field(pattern=r"^LEGIARTI[0-9]{12}$")]
    scope: Digest
    passage: Digest | None
    question: int = Field(ge=1, le=10)
    proposition: Justification
    on: date
    start: date | None
    end: date | None = None
    open_end: bool = False
    published: date | None
    available_at: AwareDatetime | None
    access_proof: Digest | None
    checked_at: AwareDatetime
    checks: tuple[Check, ...] = Field(max_length=24)
    reason: Justification
    impact: Justification
    uncertainty: Justification
    conflict: bool = False
    indispensable: bool = False
    displaced: bool = False

    @model_validator(mode="after")
    def consistent(self) -> Self:
        if self.end and (
            self.open_end or (self.start and self.end <= self.start)
        ):
            raise ValueError("Contradictory interval")
        if (self.conflict or self.displaced) and self.uncertainty == "none":
            raise ValueError("Missing legal reason")
        return self

    @property
    def missing(self) -> tuple[str, ...]:
        return tuple(
            name
            for name, absent in (
                ("publication", self.published is None),
                ("entrée en vigueur", self.start is None),
                ("fin de vigueur", self.end is None and not self.open_end),
            )
            if absent
        )

    @property
    def grade(self) -> Grade:
        """Grade effect independently of historical visibility and the requested use."""
        if not self.passage:
            return Grade.UNVERIFIED
        if self.conflict or any(c.outcome == "conflict" for c in self.checks):
            return Grade.CONTESTED
        if not any(
            c.kind == "chronology"
            and c.identifier == self.identifier
            and c.outcome == "matched"
            for c in self.checks
        ):
            return Grade.UNVERIFIED
        if (
            self.displaced
            or (self.start and self.start > self.on)
            or (self.end and self.end <= self.on)
        ):
            return Grade.EXCLUDED
        if (
            self.uncertainty != "none"
            or not self.start
            or len(self.missing) > 1
            or any(c.outcome != "matched" for c in self.checks)
        ):
            return Grade.PLAUSIBLE
        return Grade.STRONG if self.missing else Grade.VERIFIED

    def visible(self, cutoff: datetime, scope: str) -> bool:
        """Access proof is independent of the effective date. Date-only supplements need a completed day."""
        if (
            self.scope != scope
            or self.available_at is None
            or cutoff.utcoffset() is None
            or not self.access_proof
        ):
            return False
        stamp = self.available_at.astimezone(UTC)
        if stamp > cutoff.astimezone(UTC) or self.on > cutoff.date():
            return False
        if (
            self.published
            and self.published > stamp.astimezone(cutoff.tzinfo).date()
        ):
            return False
        return all(
            (c.identifier == self.identifier and c.available_on is None)
            # A failed lookup supplied no extra source. The independent proof
            # for the article is still mandatory, even for a tentative use.
            or (
                c.outcome in ("unavailable", "missing")
                and c.digest is None
                and c.available_on is None
            )
            or (c.available_on is not None and c.available_on < cutoff.date())
            for c in self.checks
        )

    def release(
        self, cutoff: datetime, scope: str
    ) -> dict[str, JsonValue] | None:
        """Return drafting constraints only. Never return the private review as prose."""
        if not self.visible(cutoff, scope) or self.grade in {
            Grade.EXCLUDED,
            Grade.UNVERIFIED,
            Grade.CONTESTED,
        }:
            return None
        use = (
            "basis"
            if self.grade == Grade.VERIFIED
            else ("priority_review" if self.indispensable else "supplement")
        )
        return dict(
            identifier=self.identifier,
            question=self.question,
            proposition=self.proposition,
            on=self.on.isoformat(),
            grade=self.grade.value,
            use=use,
            wording="conditional" if self.uncertainty != "none" else "ordinary",
        )

    def private_note(self) -> str:
        """Explain what is missing and its legal consequences without creating a verified receipt."""
        gaps = ", ".join(self.missing) or "aucune"
        legal = (
            "aucune réserve juridique identifiée"
            if self.uncertainty == "none"
            else self.uncertainty
        )
        priority = (
            "Vérification complémentaire ou validation humaine prioritaire."
            if self.indispensable and self.grade != Grade.VERIFIED
            else ""
        )
        history = " / ".join(
            f"{c.kind} {c.identifier} {c.provision or ''} ({c.outcome})"
            for c in self.checks
        )
        return f"{self.proposition} — {self.identifier} au {self.on}. {self.grade.value}. Métadonnées manquantes ({gaps}). {legal}. {self.reason} Conséquence possible — {self.impact}. {history}. {priority}".strip()


class StatuteReview(BaseModel):
    """Owner-approved version for a single proposition, never a new proof of validity."""

    model_config = ConfigDict(
        extra="forbid", frozen=True, hide_input_in_errors=True
    )
    issue: str = Field(pattern=r"^[a-zA-Z0-9._-]{1,100}$")
    article: Assessment
    appraisal: date
    event: Literal["act", "procedure", "regularization", "judgment", "other"]
    fallback: Justification | None = None
    controlling: bool = False

    def project(self, cutoff: datetime, scope: str) -> dict[str, JsonValue]:
        """Prefer the governing version. Unknown effect may only support qualified reasoning."""
        item = self.article
        data = item.release(cutoff, scope)
        if (
            data is None
            or self.appraisal > cutoff.date()
            or not any(
                c.identifier == item.identifier
                and c.kind == "chronology"
                and c.outcome == "matched"
                and c.digest == item.passage
                for c in item.checks
            )
        ):
            raise ValueError("Unreleased statute")
        if item.on != self.appraisal:
            if (
                not self.fallback
                or item.on != cutoff.date()
                or (item.start and self.appraisal < item.start)
                or (item.end and self.appraisal >= item.end)
            ):
                raise ValueError("No retrospective authority")
            data.update(
                grade=Grade.PLAUSIBLE.value,
                use="priority_review" if item.indispensable else "supplement",
                wording="conditional",
            )
        elif self.fallback:
            raise ValueError("Unexpected fallback")
        elif item.start is None or item.grade == Grade.PLAUSIBLE:
            data["wording"] = "conditional"
        data.update(
            controlling=self.controlling,
            issue=self.issue,
            event=self.event,
            appraisal=self.appraisal.isoformat(),
        )
        return data
