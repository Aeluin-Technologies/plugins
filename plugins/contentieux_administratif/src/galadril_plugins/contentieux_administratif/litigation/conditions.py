"""Finite legal observations. Source checks remain assertions pending review."""

from datetime import date
from typing import Annotated, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

AUTHORITY_PRIORITY = (
    "Dès le premier lot, vérifie en parallèle les fondements décisifs du litige, "
    "les pouvoirs de l’auteur, la procédure et les effets demandés. "
    "Avant d’élargir aux hypothèses secondaires, reprends tout point sérieux encore sans source datée. "
)

REPORT_GUIDANCE = (
    "Contraintes du rapport. Les hypothèses de l’énoncé servent au raisonnement conditionnel. "
    "Sans pièce autorisée, garde evidence_status à unknown ou unsubstantiated et ne crée aucun renvoi. "
    "Pour tout autre degré, renseigne fact et au moins un support exact (contrary pour contradicted), avec index, page et passage. "
    "Distingue les demandes du client des effets nécessaires du motif. Dans relief, ne propose que les effets conditionnels juridiquement possibles. "
    "Une specific_measure exige residual_discretion=false. Explique dans la prose toute demande principale que le motif ne suffit pas à justifier."
)

type Statement = Annotated[str, Field(min_length=1, max_length=768)]
type Day = Annotated[str, Field(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")]
type Position = Literal["supports", "opposes", "context"]
type EvidenceStatus = Literal[
    "unknown",
    "unsubstantiated",
    "plausible",
    "seriously_supported",
    "corroborated",
    "established",
    "contradicted",
]


class Record(BaseModel):
    """Reject coercion, mutable collections and unknown fields in research inputs."""

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        frozen=True,
        str_strip_whitespace=True,
        hide_input_in_errors=True,
    )


class Source(Record):
    """Pin one authority and locator. A worker cannot certify legal applicability."""

    identifier: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$")
    version: Day
    passage: Statement
    kind: Literal["statute", "judgment", "opinion", "commentary"]
    position: Position = "context"
    scope: Literal["decisive", "relevant", "unexamined"] = "unexamined"
    verification: Literal["checked", "pending"] = "pending"
    valid_until: Day | None = None

    @model_validator(mode="after")
    def version_interval(self) -> Self:
        """Use an exclusive end date for statutory versions."""
        start = date.fromisoformat(self.version)
        if self.valid_until is not None and (
            self.kind != "statute"
            or date.fromisoformat(self.valid_until) <= start
        ):
            raise ValueError("Invalid version interval")
        return self

    @property
    def pinpoint(self) -> tuple[str, str, str, str]:
        """Distinguish a decision from the rapporteur's opinion on the same case."""
        return self.kind, self.identifier, self.version, self.passage

    def applies(self, on: str | None) -> bool:
        """Only statutes are evaluated as validity intervals, never judgments."""
        if self.kind != "statute":
            return True
        return (
            on is not None
            and self.version <= on
            and (self.valid_until is None or on < self.valid_until)
        )


class Exhibit(Record):
    """An attachment index is scoped to the task. Page numbers start at one."""

    index: int = Field(ge=0)
    page: int = Field(ge=1)
    passage: Statement


class MissingEvidence(Record):
    """Record the precise gap even when no useful judicial inquiry is known."""

    item: Statement
    relevance: Statement
    holder: Statement
    diligence: Statement
    inquiry: Statement | None = None


class JudicialOffice(Record):
    """State the reach of judicial powers for the claim under examination."""

    claim: Statement
    review: Statement
    inquiry: Statement
    decision: Statement
    execution: Statement


class Relief(Record):
    """Analyze the consequences of a hypothetical ruling, never grant new relief."""

    priority: Literal["principal", "subsidiary"]
    consequence: Literal["specific_measure", "new_decision", "undetermined"]
    reason: Statement
    residual_discretion: bool | None = None

    @model_validator(mode="after")
    def discretion(self) -> Self:
        """A residual choice precludes treating a specific outcome as necessary."""
        if (
            self.consequence == "specific_measure"
            and self.residual_discretion is not False
        ):
            raise ValueError(
                "A specific measure requires exclusion of residual discretion"
            )
        return self


class Condition(Record):
    """One assessed proposition under a stable condition key within a question."""

    id: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,31}$")
    proposition: Statement
    on: Day | None = None
    exceptions: tuple[Statement, ...] = Field(default=(), max_length=6)
    sources: tuple[Source, ...] = Field(default=(), max_length=12)
    office: JudicialOffice | None = None
    legal_status: Literal["uncertain", "disputed", "established"] = "uncertain"
    fact: Statement | None = None
    support: tuple[Exhibit, ...] = Field(default=(), max_length=8)
    contrary: tuple[Exhibit, ...] = Field(default=(), max_length=8)
    missing_evidence: tuple[MissingEvidence, ...] = Field(
        default=(), max_length=6
    )
    evidence_status: EvidenceStatus = "unknown"
    adversarial_status: Literal[
        "not_yet_discussed", "not_disputed", "admitted", "disputed"
    ] = "not_yet_discussed"
    proof_regime: Literal["ordinary", "discrimination", "special"] = "ordinary"
    objection: Statement | None = None
    response: Statement | None = None
    admissibility: Literal["unknown", "admissible", "inadmissible", "late"] = (
        "unknown"
    )
    operability: Literal["unknown", "operative", "ineffective"] = "unknown"
    merits: Literal[
        "uncertain", "requires_inquiry", "supported", "established", "unfounded"
    ] = "uncertain"
    incidence: Literal["unknown", "none", "possible", "material"] = "unknown"
    effect: Statement | None = None
    relief: tuple[Relief, ...] = Field(default=(), max_length=2)

    @field_validator("on")
    @classmethod
    def valid_day(cls, value: str | None) -> str | None:
        """Check civil calendar validity separately from legal relevance."""
        if value is not None:
            date.fromisoformat(value)
        return value

    @model_validator(mode="after")
    def references(self) -> Self:
        """Keep distinct locators and require support for affirmative fact findings."""
        if len({s.pinpoint for s in self.sources}) != len(self.sources):
            raise ValueError("Duplicate authority passage")
        if self.evidence_status not in {"unknown", "unsubstantiated"}:
            refs = (
                self.contrary
                if self.evidence_status == "contradicted"
                else self.support
            )
            if not refs or not self.fact:
                raise ValueError("Fact and exhibit locator required")
        if len({item.priority for item in self.relief}) != len(self.relief):
            raise ValueError("Ambiguous order of conditional relief")
        return self

    def check_scope(self, evidence: tuple[int, ...]) -> None:
        """Validate both favorable and adverse citations against actual task grants."""
        if any(
            ref.index not in evidence for ref in (*self.support, *self.contrary)
        ):
            raise ValueError("Exhibit outside task scope")


_ROUTE_CHECKS = {
    "rep": (
        "Décision faisant grief et recevabilité",
        "Légalité à la date pertinente",
        "Incidence du moyen et portée de l’annulation",
    ),
    "plein_contentieux": (
        "Régime et préalable propres au litige",
        "Pouvoirs de réformation ou de condamnation",
        "Date d’appréciation et justification des montants",
    ),
    "appel": (
        "Chefs critiqués et motifs du jugement",
        "Effet dévolutif",
        "Conclusions nouvelles et représentation",
    ),
    "cassation": (
        "Erreurs imputables au juge",
        "Qualification, dénaturation et appréciation souveraine",
        "Ne pas rejouer le fond",
    ),
    "refere_suspension": (
        "Décision, requête distincte et copie du recours au fond concordant en droit commun. En cas de RAPO non suspensif exercé, vérifier sa copie, l’urgence à ne pas attendre la réponse et les suites du rejet éventuel",
        "Urgence concrète et globale",
        "Doute sérieux sur la légalité",
        "Effets provisoires de la suspension",
    ),
    "refere_liberte": (
        "Liberté fondamentale et titulaire",
        "Atteinte imputable et gravité",
        "Illégalité manifeste",
        "Urgence particulière à quarante-huit heures",
        "Sauvegarde nécessaire et réalisable",
    ),
    "refere_mesures_utiles": (
        "Compétence et urgence sauf dérogation",
        "Utilité autonome et caractère provisoire",
        "Absence de contestation sérieuse",
        "Subsidiarité et absence d’obstacle à une décision sauf péril grave",
    ),
    "refere_constat": (
        "Constatation sans délai des seuls faits",
        "Lien avec un litige administratif éventuel",
    ),
    "refere_expertise": (
        "Mission technique contradictoire",
        "Utilité autonome sans redondance pour le litige actuel ou éventuel",
    ),
    "refere_provision": (
        "Créancier, débiteur et préalables. Distinguer dispense de requête au fond et liaison du contentieux en cas de paiement demandé à l’administration",
        "Obligation non sérieusement contestable et montant correspondant",
        "Garantie éventuelle",
    ),
}


def route_checks(route: str) -> tuple[str, ...]:
    """Supply route-specific lines of inquiry without predicting their outcome."""
    try:
        return _ROUTE_CHECKS[route]
    except KeyError:
        raise ValueError("Unknown procedural route") from None
