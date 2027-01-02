"""Keep the document type, contested act and purpose of this filing distinct."""

import re
import unicodedata
from enum import StrEnum


class FilingKind(StrEnum):
    """Stable law.core identifiers. Titles and operative purposes never select the type."""

    APPLICATION = "requete"
    DEFENCE = "defense"
    REPLY = "replique"
    REJOINDER = "duplique"
    OBSERVATIONS = "observations"
    SUPPLEMENT = "complementaire"
    RECAP = "recapitulatif"
    DELIBERATION = "note_delibere"
    INSTRUCTION = "demande_instruction"
    RENEWAL = "renouvellement_instruction"
    MEDIATION = "reponse_mediation"
    OTHER = "autre"

    @property
    def motion(self) -> bool:
        return self in (FilingKind.INSTRUCTION, FilingKind.RENEWAL)

    @property
    def letter_title(self) -> str:
        return {
            FilingKind.MEDIATION: "Réponse à la proposition de médiation",
            FilingKind.DELIBERATION: "Note en délibéré",
            FilingKind.INSTRUCTION: "Demande de mesures d’instruction",
            FilingKind.RENEWAL: "Renouvellement de la demande de mesures d’instruction",
        }.get(self, "")

    @property
    def nature(self) -> str:
        if self is FilingKind.APPLICATION:
            return "requete"
        return self.value.replace("_", "-") if self.letter_title else "memoire"

    @property
    def initial(self) -> bool:
        return self is FilingKind.APPLICATION


def _words(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value.casefold())
    return " ".join(
        re.findall(
            r"\w+",
            "".join(c for c in normalized if not unicodedata.combining(c)),
        )
    )


def specific_purpose(
    title: str,
    kind: FilingKind,
    *,
    case: str = "",
    act: str = "",
    requests: tuple[str, ...] = (),
    procedure: str = "",
) -> bool:
    """Reject boilerplate without guessing a purpose from the remaining words."""
    words = _words(title)
    if (
        not words
        or len(title.splitlines()) != 1
        or words
        in {
            "annulation",
            "recours pour exces de pouvoir",
            "observations",
            "complementaire",
            "recapitulatif",
            _words(kind),
            _words(kind.letter_title),
            *map(_words, requests),
        }
    ):
        return False
    if re.match(
        r"^(?:(?:premier|second|deuxieme|dernier) )?(?:memoire|requete|replique|duplique|defense|note en delibere)\b",
        words,
    ):
        return False
    if kind.initial:
        if words.startswith(
            (
                "recours pour exces de pouvoir de ",
                "recours pour exces de pouvoir tendant ",
            )
        ):
            return False
        if procedure == "rep":
            return bool(
                re.search(r"\b(?:annulation|annuler|exces de pouvoir)\b", words)
            )
        return True
    return words not in {_words(case), _words(act)} and not re.match(
        r"^(?:demande d |recours en )?(?:annulation|suspension|reformation)\b",
        words,
    )
