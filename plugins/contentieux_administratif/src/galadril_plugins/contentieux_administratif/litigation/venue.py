"""Propose a venue only after the procedural specialist identifies the rule."""

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator

Insee = Annotated[str, Field(pattern=r"^(?:[0-9]{2}|2[AB])[0-9]{3}$")]


def _unused(value: object) -> bool:
    """Preserve the minimal MCP arguments when optional filters are absent."""
    return value is False or value == ()


class Orientation(BaseModel):
    """Public INSEE codes only. The connecting location may differ from the seat."""

    model_config = ConfigDict(
        frozen=True, strict=True, extra="forbid", hide_input_in_errors=True
    )
    rule: Literal[
        "seat",
        "property",
        "veteran_status",
        "individual_police",
        "assembly_election",
        "professional_activity",
        "contract_execution",
        "contract_multiple_districts",
        "public_service_assignment",
        "public_service_transfer",
        "public_service_termination",
        "local_pension",
        "damage_event",
        "oniam_l1221_14",
        "nuclear_tests",
        "body_operation",
        "labour_l8253_1",
        "local_fiscal_levy",
        "consular_visa",
        "residual",
        "naturalisation_art45",
        "fps",
        "parking_fine",
        "nationality_status",
        "unknown",
    ]
    municipality: Insee | None = Field(
        default=None,
        description="Only to look up a missing public municipal address in an initial real filing. Never a private or fictional party.",
    )
    location: Insee | None = Field(
        default=None,
        description="Verified INSEE commune code of the legal connecting fact for this rule. Never infer it from a postal code or the parties. Omit private locations unless authorized.",
    )
    airport: Literal["orly", "cdg"] | None = None

    candidates: tuple[
        Annotated[
            str, Field(pattern=r"^(ta|tj|caa|ca|tsp):[\p{L} ’\x27-]{1,60}$")
        ],
        ...,
    ] = Field(
        default=(),
        strict=False,
        exclude_if=_unused,
        max_length=24,
        description="Classified public directory entries, e.g. ta:Toulouse, tj:Toulouse. Never party names.",
    )
    exceptions_checked: bool = Field(
        default=False,
        exclude_if=_unused,
        description="Only after checking first-instance jurisdiction, specialized courts, dated CJA R. 312-6 to 19 and special legislation against the record.",
    )
    conflicting_rules: bool = Field(
        default=False,
        exclude_if=_unused,
        description="Competing classifications or inconsistent location evidence. Require human arbitration.",
    )

    @model_validator(mode="after")
    def consistent(self) -> Self:
        geographic = self.rule in _TERRITORIAL
        if geographic and not self.location:
            raise ValueError("Missing legal connecting location")
        if self.airport and not geographic:
            raise ValueError("Incompatible territorial exception")
        return self


# Metropolitan departments under CJA R. 221-3. Verify again as of filing.
_DISTRICTS = {
    "Amiens": "02 60 80",
    "Bastia": "2A 2B",
    "Besançon": "25 39 70 90",
    "Bordeaux": "24 33 47",
    "Caen": "14 50 61",
    "Cergy-Pontoise": "92 95",
    "Châlons-en-Champagne": "08 10 51 52",
    "Clermont-Ferrand": "03 15 43 63",
    "Dijon": "21 58 71 89",
    "Grenoble": "26 38 73 74",
    "Lille": "59 62",
    "Limoges": "19 23 36 87",
    "Lyon": "01 07 42 69",
    "Marseille": "04 05 13",
    "Melun": "77 94",
    "Montpellier": "11 34 66",
    "Montreuil": "93",
    "Nancy": "54 55 88",
    "Nantes": "44 49 53 72 85",
    "Nice": "06",
    "Nîmes": "30 48 84",
    "Orléans": "18 28 37 41 45",
    "Paris": "75",
    "Pau": "32 40 64 65",
    "Poitiers": "16 17 79 86",
    "Rennes": "22 29 35 56",
    "Rouen": "27 76",
    "Strasbourg": "57 67 68",
    "Toulon": "83",
    "Toulouse": "09 12 31 46 81 82",
    "Versailles": "78 91",
}
_SEATS = {
    code: seat for seat, codes in _DISTRICTS.items() for code in codes.split()
}


# The procedural specialist establishes these facts from the authorized record.
# Each value covers a particular branch of an article, never all disputes with
# a similar label. Unsupported or conflicting branches require a fresh review.
_TERRITORIAL: dict[str, tuple[str, str]] = {
    "seat": (
        "1",
        "Siège légal de l’autorité ayant pris l’acte initial, première autorité nommée en cas de cosignature",
    ),
    "veteran_status": (
        "6",
        "Résidence du demandeur de la qualité de combattant lors de la réclamation",
    ),
    "property": (
        "7",
        "Situation de l’immeuble objet du litige, notamment en matière de domaine public",
    ),
    "individual_police": (
        "8",
        "Résidence de la personne visée à la date de la mesure individuelle de police, hors exclusions ministérielles et textes spéciaux",
    ),
    "assembly_election": (
        "9",
        "Siège de l’assemblée concernée par la désignation, hors opérations préliminaires aux élections parlementaires",
    ),
    "professional_activity": (
        "10",
        "Établissement ou activité à l’origine du litige professionnel non réglementaire, hors régimes particuliers",
    ),
    "contract_execution": (
        "11",
        "Lieu prévu d’exécution du contrat administratif dans un seul ressort, sous réserve d’une clause valable",
    ),
    "contract_multiple_districts": (
        "11",
        "Exécution dans plusieurs ressorts ou non localisée au contrat, siège de l’autorité habilitée ou de la première autorité publique nommée, sous réserve d’une clause valable",
    ),
    "public_service_assignment": (
        "12",
        "Affectation de l’agent public concerné par une décision individuelle sans mutation ni cessation",
    ),
    "public_service_transfer": (
        "12",
        "Nouvelle affectation en cas de nomination ou de mutation individuelle",
    ),
    "public_service_termination": (
        "12",
        "Dernière affectation en cas de cessation de fonctions",
    ),
    "local_pension": (
        "13",
        "Siège de la collectivité employeur lors du départ en retraite",
    ),
    "damage_event": (
        "14",
        "Fait générateur du dommage extracontractuel relevant du 2°, hors décision attaquable devant un TA",
    ),
    "oniam_l1221_14": (
        "14-1",
        "Résidence du demandeur contestant le rejet ou l’offre de l’ONIAM au titre de L. 1221-14 CSP",
    ),
    "nuclear_tests": (
        "14-2",
        "Résidence du demandeur lors de l’introduction de la demande au titre des essais nucléaires, loi 2010-2, art. 4 I",
    ),
    "body_operation": (
        "15",
        "Siège de la collectivité hors État ou de l’organisme dont le fonctionnement ou l’organisation est en cause, sous réserve de R. 312-6 à 14",
    ),
    "labour_l8253_1": (
        "16",
        "Lieu de constatation de l’infraction pour l’amende administrative de L. 8253-1 du code du travail",
    ),
    "local_fiscal_levy": (
        "17",
        "Siège de la collectivité ou du groupement pour un prélèvement notifié sur ses recettes fiscales",
    ),
}
_ARTICLE = "https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI0000"
_EXCEPTIONS = "https://www.legifrance.gouv.fr/codes/section_lc/LEGITEXT000006070933/LEGISCTA000006165713/"
_GENERAL = _ARTICLE + "33340842"
_DISTRICT = _ARTICLE + "31459523"
_TA = _ARTICLE + "24967312"
_FPS = _ARTICLE + "49919633"
_NANTES = _ARTICLE + "46000401"
_CIVIL = _ARTICLE + "06420548"
_POLICE = "https://www.legifrance.gouv.fr/codes/section_lc/LEGITEXT000006071154/LEGISCTA000006151901/"


def _district(query: Orientation) -> str | None:
    code = query.location or ""
    if code.endswith("000"):
        return None
    department = code[:2]
    if query.airport == "orly":
        return "Melun" if department in {"91", "94"} else None
    if query.airport == "cdg":
        return "Montreuil" if department in {"77", "93", "95"} else None
    return _SEATS.get(department)


def _ta(seat: str) -> str:
    preposition = "d’" if seat.startswith(("A", "O")) else "de "
    return "Tribunal administratif " + preposition + seat


def venue_review(query: Orientation) -> dict[str, JsonValue]:
    """Explain a conditional proposal. A lookup never establishes venue.

    The caller must qualify the original act, its author, the factual nexus
    and applicable legal version. A partial input remains diagnostic only.
    No unreviewed exception is reported as having been checked.
    """
    examined: list[JsonValue] = []
    checks: list[JsonValue] = []
    sources: list[JsonValue] = []
    order = "administratif"
    jurisdiction = "Tribunal administratif de droit commun en premier ressort"
    court: str | None = None
    fact = ""
    if query.rule in ("parking_fine", "nationality_status"):
        order = "judiciaire"
        if query.rule == "parking_fine":
            jurisdiction = "Contravention pénale de stationnement"
            basis = "CPP art. 521, hors forfait de post-stationnement"
            sources.extend((_POLICE, _FPS))
            examined.append("CGCT L. 2333-87-2 écarté")
        else:
            jurisdiction = "Contestation sur la nationalité, juge civil"
            basis = "Code civil art. 29"
            sources.extend((_CIVIL, _NANTES))
            examined.append("CJA R. 312-18 écarté")
        checks.append(
            "Vérifier la voie de contestation et la juridiction judiciaire compétente."
        )
    elif query.rule == "unknown":
        order = "indéterminé"
        jurisdiction = "À qualifier"
        basis = "Ordre et compétence matérielle à déterminer"
        sources.append(_TA)
        checks.append(
            "Qualifier la décision, la voie de recours et le texte spécial applicable."
        )
    elif query.rule == "fps":
        fact = "Décision individuelle relative au forfait de post-stationnement"
        jurisdiction = "Juridiction administrative spécialisée"
        court = "Tribunal du stationnement payant"
        basis = "CGCT L. 2333-87-2"
        sources.append(_FPS)
        examined.append("Contravention exclue, compétence spéciale du TSP")
        checks.append(
            "Contrôler la nature de l’avis et le recours administratif préalable éventuellement requis."
        )
    else:
        sources.extend((_TA, _GENERAL, _EXCEPTIONS))
        if query.exceptions_checked:
            examined.append(
                "Contrôle déclaré des textes spéciaux et du CJA R. 312-6 à R. 312-19"
            )
        else:
            checks.append(
                "Contrôler compétence de premier ressort, textes spéciaux et CJA R. 312-6 à R. 312-19 dans leurs versions applicables."
            )
        if query.rule in ("naturalisation_art45", "consular_visa"):
            court = _ta("Nantes")
            naturalisation = query.rule == "naturalisation_art45"
            fact = (
                "Décision ministérielle sur recours, décret 93-1362 art. 45"
                if naturalisation
                else "Décision individuelle consulaire relative au visa d’entrée"
            )
            basis = "CJA R. 312-18, " + (
                "alinéa 2" if naturalisation else "alinéa 1"
            )
            sources.append(_NANTES)
            examined.append(basis)
        elif query.rule == "residual":
            basis = "CJA R. 312-19"
            fact = "Aucune attribution par R. 312-1 et R. 312-6 à R. 312-18"
            if query.exceptions_checked:
                court = _ta("Paris")
                examined.append(basis)
            else:
                checks.append(
                    "Établir l’absence de tout ressort applicable avant tout recours subsidiaire à Paris."
                )
        else:
            number, fact = _TERRITORIAL[query.rule]
            basis = f"CJA R. 312-{number} et R. 221-3"
            sources.append(_DISTRICT)
            if number != "1":
                examined.append(f"CJA R. 312-{number}")
            if query.airport:
                examined.append("Emprise aéroportuaire, CJA R. 221-3")
            seat = _district(query)
            if not seat:
                checks.append(
                    "Rattachement ou ressort non résolu. Vérifier le code INSEE et le ressort applicable."
                )
            elif query.candidates and f"ta:{seat}" not in query.candidates:
                checks.append(
                    "Le TA du ressort légal est absent des candidats. Vérifier la qualification et l’annuaire."
                )
            else:
                court = _ta(seat)
    if query.conflicting_rules:
        court = None
        checks.append(
            "Arbitrage humain nécessaire sur les règles concurrentes ou les faits de rattachement."
        )
    result: dict[str, JsonValue] = {
        "status": "review" if court else "unresolved",
        "matter": query.rule,
        "order": order,
        "jurisdiction": jurisdiction,
        "basis": basis,
        "connecting_fact": fact,
        "sources": sources,
        "exceptions_examined": examined,
        "checks_pending": checks,
        "certainty": "unresolved"
        if not court
        else "tentative"
        if checks
        else "conditional",
        "human_review_required": True,
    }
    if court:
        result["court"] = court
    return result


def venue(query: Orientation) -> tuple[str | None, str]:
    """Retain the original two-field interface for existing callers."""
    review = venue_review(query)
    court = review.get("court")
    return court if isinstance(court, str) else None, str(review["basis"])
