"""Render verified filing fields as literal LaTeX in the public template."""

from galadril_plugins.contentieux_administratif.litigation.dossier import (
    Brief,
    Dossier,
    Filing,
    Petition,
    Proceeding,
)

from .purpose import FilingKind, specific_purpose

_LATEX = str.maketrans(
    {
        "\\": r"\textbackslash{}",
        "{": r"\{",
        "}": r"\}",
        "%": r"\%",
        "$": r"\$",
        "&": r"\&",
        "#": r"\#",
        "_": r"\_",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
        "’": "'",
        "‘": "`",
        "“": "``",
        "”": "''",
        "–": "--",
        "—": "---",
        "\u00a0": "~",
        "\u202f": r"\,",
    }
)
_REGIMES = {
    "fond": "fond",
    "exces_pouvoir": "rep",
    "exces_de_pouvoir": "rep",
    "plein_contentieux": "plein-contentieux",
    "appel": "appel",
    "cassation": "cassation",
    "autre": "autre",
    "refere_suspension": "suspension",
    "refere_liberte": "liberte",
    "refere_mesures_utiles": "mesures-utiles",
    "refere_modification": "modification",
    "refere_constat": "constat",
    "refere_expertise": "expertise",
    "refere_provision": "provision",
}


def procedure_mode(regime: str) -> str:
    """Map a supported public regime to its finite class vocabulary."""
    try:
        return _REGIMES[regime]
    except KeyError:
        raise ValueError("Unsupported proceeding") from None


def _literal(value: str, *, paragraphs: bool = False) -> str:
    """Escape text once and reject controls that could obscure its review."""
    clean = value.replace("\r\n", "\n").replace("\t", " ")
    checked = clean.replace("\n", "") if paragraphs else clean
    if not checked.replace("\u00a0", " ").replace("\u202f", " ").isprintable():
        raise ValueError("Invalid control in filing")
    return clean.translate(_LATEX)


def _defendants(
    dossier: Dossier, proceeding: Proceeding, filing: Petition | Brief
) -> list[str]:
    parties = {party.id: party for party in dossier.parties}
    primary, *others = (
        parties[identifier] for identifier in proceeding.defendant_ids
    )
    name = _literal(primary.name)
    address = _literal(primary.location) if isinstance(filing, Petition) else ""
    parts = [rf"\DefinirDefendeur{{{name}}}{{}}{{{address}}}{{}}"]
    defense = isinstance(filing, Brief) and filing.defendant
    parts.append(
        r"\PositionAuteur{defendeur}"
        if defense
        else r"\PositionAuteur{requerant}"
    )
    position = "pour" if defense else "contre"
    for other in others:
        name = _literal(other.name)
        address = (
            _literal(other.location) if isinstance(filing, Petition) else ""
        )
        parts.append(
            rf"\AjouterPartie{{{position}}}{{{name}}}{{partie défenderesse}}{{{address}}}{{}}"
        )
    return parts


def _inventory(dossier: Dossier, filing: Filing) -> list[str]:
    parts: list[str] = []
    cited = set(filing.exhibit_ids)
    dates = {item.exhibit_id: item.produced_on for item in filing.productions}
    previous: int | None = 0 if isinstance(filing, Petition) else None
    for number, exhibit in enumerate(dossier.exhibits, start=1):
        if exhibit.id not in cited:
            continue
        if previous is not None and number != previous + 1:
            raise ValueError("Select a continuous exhibit inventory")
        previous = number
        day = dates.get(exhibit.id)
        suffix = f"[{day.day:02}/{day.month:02}/{day.year:04}]" if day else ""
        parts.append(
            rf"\DeclarerPiece{{{number}}}{{{_literal(exhibit.title)}}}{suffix}"
        )
    return parts


def _brief_header(filing: Brief) -> list[str]:
    if title := FilingKind(filing.kind).letter_title:
        return [r"\NatureActe{courrier}", rf"\TitreDocumentLibre{{{title}}}"]
    parts = [r"\NatureActe{memoire}"]
    if filing.kind == "autre":
        parts.append(r"\TitreDocumentLibre{Mémoire}")
    else:
        parts.append(rf"\TypeMemoire{{{filing.kind}}}")
    if filing.brief_number is not None:
        parts.append(rf"\NumeroMemoire{{{filing.brief_number}}}")
    return parts


def render_filing(
    dossier: Dossier, filing_id: str, *, standalone: bool = True
) -> str:
    """Render a public preview with an external, owner-supplied information file.

    Set standalone to False for the draft.tex fragment of recoursadmin.json.
    Owner-side GOL and vault compilation accepts only reviewed text variables.
    """
    filing = next(
        (
            item
            for item in (dossier.petition, *dossier.briefs)
            if item.id == filing_id
        ),
        None,
    )
    if filing is None:
        raise ValueError("Unknown litigation filing")
    proceeding = next(
        item for item in dossier.proceedings if item.id == filing.proceeding_id
    )
    court = _literal(proceeding.court)
    court_address = _literal(proceeding.court_address or "")
    number = _literal(proceeding.number or "")
    mode = procedure_mode(proceeding.regime)
    parts: list[str] = []
    if standalone:
        parts.extend(
            [
                r"\documentclass{recoursadmin}",
                r"\GaladrilEnableSignatureFields",
                r"\input{information}",
            ]
        )
    parts.extend(
        [
            rf"\DefinirJuridiction{{{court}}}{{{court}}}{{{court_address}}}",
            rf"\DeclarerDossier{{redaction}}{{{number}}}{{{mode}}}",
            r"\ChoisirDossier{redaction}",
        ]
    )
    if mode == "autre":
        parts.append(r"\QualificationEntete{Contentieux administratif}")
    parts.extend(_defendants(dossier, proceeding, filing))
    if isinstance(filing, Petition):
        parts.extend(
            [
                r"\NatureActe{requete}",
                rf"\ObjetActe{{{_literal(filing.subject)}}}",
            ]
        )
        if mode == "autre":
            parts.append(r"\TitreDocumentLibre{Requête}")
        body = [
            r"\Faits",
            _literal(filing.facts, paragraphs=True),
            "",
            r"\Discussion",
            _literal(filing.discussion, paragraphs=True),
            "",
            # Keep leading brackets in reviewed prose out of the optional argument.
            r"\ParCesMotifs*{}",
            _literal(filing.relief, paragraphs=True),
        ]
    else:
        parts.extend(_brief_header(filing))
        if filing.subject and not specific_purpose(
            filing.subject,
            FilingKind(filing.kind),
            case=dossier.petition.subject,
        ):
            raise ValueError("Missing distinct filing purpose")
        if filing.subject:
            parts.append(rf"\ObjetActe{{{_literal(filing.subject)}}}")
        body = [_literal(filing.body, paragraphs=True)]
    if filing.exhibit_ids:
        parts.extend(_inventory(dossier, filing))
    letter = isinstance(filing, Brief) and bool(
        FilingKind(filing.kind).letter_title
    )
    if letter and isinstance(filing, Brief):
        recipient = (
            "À la présidence de la formation de jugement"
            if filing.kind == "note_delibere"
            else "Au greffe"
        )
        parts.append(rf"\DestinataireCourrier{{{recipient}\\{court}}}")
    parts.extend([r"\begin{document}", r"\EnteteDocument"])
    if letter:
        parts.append(r"\SalutationCourrier{}")
    parts.extend(body)
    parts.append(r"\FormuleCourrier" if letter else r"\SignatureActe")
    if filing.exhibit_ids:
        parts.append(r"\BordereauPieces")
    parts.append(r"\end{document}")
    return "\n".join(parts) + "\n"
