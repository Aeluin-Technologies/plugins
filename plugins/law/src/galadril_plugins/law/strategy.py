"""Private review of a party's positions before projecting a public filing."""

from typing import Annotated, Literal

from galadril_plugins.law.writing import FilingText, Ground, Narrative, Record
from pydantic import Field, model_validator

Key = Annotated[str, Field(pattern=r"^[a-zA-Z0-9._-]{1,100}$")]


class Prior(Record):
    """Previous position from this authorized dossier, at its observed revision."""

    key: Key
    revision: int = Field(ge=1)
    ground: Ground


class Objection(Record):
    """An argument made by the opposing party, located in a served brief."""

    filing: Key
    page: int = Field(ge=1)


class Assessment(Record):
    """One reasoned choice. A risk without public purpose stays in the audit."""

    key: Key
    change: Literal["initial", "maintain", "new", "reformulate", "withdraw"]
    use: Literal["answer", "support", "duty", "internal"]
    reason: str
    revision: int | None = Field(default=None, ge=1)
    ground: Ground | None = None
    objection: Objection | None = None
    procedure: str = ""
    alternative: str = ""

    @model_validator(mode="after")
    def consistent(self) -> "Assessment":
        carry = self.change in ("maintain", "reformulate", "withdraw")
        if not self.reason.strip() or carry != (self.revision is not None):
            raise ValueError("Missing reason or prior revision")
        if (self.use == "answer") != (self.objection is not None):
            raise ValueError("Locate the actual adverse argument")
        if (
            self.change in ("new", "withdraw") or self.use == "duty"
        ) and not self.procedure.strip():
            raise ValueError("Missing procedural assessment")
        if self.change == "maintain" and self.use != "support":
            raise ValueError("A new reply requires a separate public argument")
        if self.change == "withdraw" and self.use != "internal":
            raise ValueError("An abandoned point is not an argument for relief")
        if self.use == "internal" and self.change not in (
            "initial",
            "withdraw",
        ):
            raise ValueError(
                "An internal observation cannot replace a prior ground"
            )
        publishes = self.use != "internal" and self.change != "maintain"
        if publishes != (self.ground is not None):
            raise ValueError("Inconsistent publication decision")
        # A first answer to newly served relief is new in the private history.
        # An independent ground requires its own public assessment.
        new_ground = self.change == "new" and self.use != "answer"
        if self.ground and self.ground.new != new_ground:
            raise ValueError("Inconsistent new ground")
        return self


class SelectionReview(Record):
    """Reconcile all prior positions without asking the writer to redo unchanged work."""

    assessments: tuple[Assessment, ...] = Field(min_length=1)
    narrative: tuple[Narrative, ...] = ()

    def select(
        self,
        prior: tuple[Prior, ...],
        served: dict[str, int],
        *,
        recapitulate: bool,
        confirmed_withdrawals: frozenset[str] = frozenset(),
        approved_support: frozenset[str] = frozenset(),
    ) -> FilingText:
        """Use fresh owner pins and previously authorized objection page limits.

        The operator determines the procedural need for a full recapitulation.
        No abandonment is inferred from silence or from an adverse document.
        """
        old = {p.key: p for p in prior}
        choices = {p.key: p for p in self.assessments}
        if (
            len(old) != len(prior)
            or len(choices) != len(self.assessments)
            or old.keys()
            != {p.key for p in self.assessments if p.revision is not None}
            or set(approved_support)
            != {
                p.key
                for p in self.assessments
                if p.use == "support" and p.change != "maintain"
            }
            or set(confirmed_withdrawals)
            != {p.key for p in self.assessments if p.change == "withdraw"}
        ):
            raise ValueError("Incomplete, ambiguous or unconfirmed disposition")
        public: list[Ground] = []
        for point in self.assessments:
            if (
                point.revision is not None
                and old[point.key].revision != point.revision
            ):
                raise ValueError("Stale position")
            if (
                point.objection
                and served.get(point.objection.filing, 0) < point.objection.page
            ):
                raise ValueError("Unknown adverse page")
            if point.change == "maintain" and recapitulate:
                public.append(
                    old[point.key].ground.model_copy(update={"new": False})
                )
            elif point.ground is not None:
                public.append(point.ground)
        return FilingText(narrative=self.narrative, grounds=tuple(public))

    def private_positions(self) -> tuple[dict[str, str], ...]:
        """Fields of private law.core Positions, linked without the public filing role."""
        return tuple(
            {
                "grounds": point.key,
                "relief": point.change,
                "argument": point.use,
                "counterargument": point.model_dump_json(exclude_none=True),
            }
            for point in self.assessments
        )
