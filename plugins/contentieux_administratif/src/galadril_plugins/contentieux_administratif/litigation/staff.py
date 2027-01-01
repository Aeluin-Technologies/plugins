"""Compose installed missions with one legal foundation and one procedural regime."""

from typing import Literal

type Route = Literal[
    "rep",
    "plein_contentieux",
    "appel",
    "cassation",
    "refere_suspension",
    "refere_liberte",
    "refere_mesures_utiles",
    "refere_constat",
    "refere_expertise",
    "refere_provision",
]
ROUTES: dict[Route, str] = {
    "rep": "fond",
    "plein_contentieux": "plein-contentieux",
    "appel": "appel",
    "cassation": "cassation",
    "refere_suspension": "refere-suspension",
    "refere_liberte": "refere-liberte",
    "refere_mesures_utiles": "refere-mesures-utiles",
    "refere_constat": "refere-constat",
    "refere_expertise": "refere-expertise",
    "refere_provision": "refere-provision",
}
PREFIX = "contentieux_administratif.skill."
RESEARCHERS = ("question", "objections")
FOUNDATIONS = ("normes", "jurisprudence", "faits")
SPECIALISTS = ("procedure", "statistique", "donnees", "injonctions", "veille")
MISSIONS = {
    "question": "raisonnement",
    "objections": "objections",
    "procedure": "procedure",
    "statistique": "faits",
    "donnees": "normes",
    "injonctions": "procedure",
    "veille": "veille",
}
TASKS = {
    "question": "Pour chaque condition, confronte les textes à la date utile, les décisions de principe et topiques dans les deux sens et les pages des pièces pertinentes.",
    "statistique": "Examine le dénominateur, les biais, les comparateurs et les incertitudes sans extrapolation individuelle.",
    "donnees": "Examine base légale, minimisation, accès, conservation et régime spécial des données, sans révéler d'identité.",
    "injonctions": "Distingue mesure d’instruction, effet nécessaire et réexamen selon la marge d’appréciation résiduelle.",
    "defense-procedure": "Oppose les fins de non-recevoir et limites procédurales pertinentes.",
    "defense-sources": "Conteste les faits, les pièces et la portée des sources communiquées.",
    "defense-rejet": "Construis la meilleure défense au fond et examine l’incidence effective des vices.",
}
SKILLS = tuple(
    PREFIX + name
    for name in dict.fromkeys(
        (
            "raisonnement",
            "suivi-instance",
            "coordination",
            "collaboration",
            "synthese",
            "partie-adverse",
            "redaction",
            "recoursadmin",
            "relecture",
            *FOUNDATIONS,
            *MISSIONS.values(),
            *ROUTES.values(),
        )
    )
)


def skills(
    route: Route, mission: str, *, latex: bool = False
) -> tuple[str, ...]:
    """The isolated reviewer receives neither internal coordination nor the directory."""
    names = ["raisonnement", ROUTES[route], mission]
    if mission not in ("partie-adverse", "relecture"):
        names.append("collaboration")
    if mission in {*MISSIONS.values(), *FOUNDATIONS}:
        names.extend(FOUNDATIONS)
    if latex and mission in ("redaction", "relecture"):
        names.append("recoursadmin")
    return tuple(PREFIX + name for name in dict.fromkeys(names))


def workers() -> dict[str, tuple[str, ...]]:
    """Bind the SDK's short research path to explicit, installed role and route pairs."""
    roles = {
        "facts": "faits",
        "admissibility": "procedure",
        "question": MISSIONS["question"],
        "objections": "objections",
    }
    return {
        role + suffix: skills(route, mission)
        for route in ROUTES
        for suffix in (("",) if route == "rep" else ("_" + route,))
        for role, mission in roles.items()
    }
