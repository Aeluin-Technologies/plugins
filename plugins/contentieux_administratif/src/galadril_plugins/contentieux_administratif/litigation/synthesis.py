"""Reconcile competing propositions without aggregating votes or probabilities."""

from collections import defaultdict
from collections.abc import Iterable
from typing import Literal

from galadril_plugins.contentieux_administratif.litigation.conditions import (
    Condition,
    EvidenceStatus,
    Record,
    Source,
)

type Observation = tuple[str, Condition]
type Pinpoint = tuple[str, str, str, str]
type Direction = Literal["supports", "opposes", "unresolved"]


class Finding(Record):
    """Internal prioritization only. Original reports retain evidence and dissent."""

    condition_id: str
    task_ids: tuple[str, ...]
    position: Direction
    rationale: str
    leading_sources: tuple[Source, ...]
    references: tuple[Pinpoint, ...]
    guidance: tuple[str, ...]
    reservations: tuple[str, ...]
    follow_up: str
    human_review_required: Literal[True] = True


_WORDING: dict[EvidenceStatus, str] = {
    "unknown": "Fait indéterminé. Ne rien inférer de l’absence de pièce.",
    "unsubstantiated": "Simple allégation. Chercher un appui avant de la soutenir.",
    "plausible": "Hypothèse compatible avec les indices, à vérifier.",
    "seriously_supported": "Indices sérieux et circonstanciés, preuve encore incomplète.",
    "corroborated": "Éléments convergents. Préciser la réserve subsistante.",
    "established": "Affirmer le fait établi en visant sa pièce et sa page.",
    "contradicted": "Présenter la preuve contraire et écarter ou reformuler le fait.",
}


def _proof(item: Condition) -> Iterable[str]:
    """Keep evidential force independent of the adversary's posture."""
    yield _WORDING[item.evidence_status]
    if item.adversarial_status == "disputed":
        yield "Traiter la contestation sans confondre contestation et réfutation."
    if item.proof_regime == "discrimination":
        yield "Perreux. Examiner les faits permettant de présumer la discrimination, les justifications objectives étrangères à celle-ci et les mesures utiles en cas de doute."
    elif item.proof_regime == "special":
        yield "Vérifier le texte spécial et la répartition des charges de preuve."
    elif (
        item.evidence_status == "seriously_supported"
        and item.adversarial_status == "not_disputed"
    ):
        yield "En REP, examiner si les pouvoirs d’instruction sont nécessaires. Le silence ne suffit pas à établir le fait."
    for gap in item.missing_evidence:
        if gap.inquiry:
            yield f"À examiner avant de statuer, auprès de {gap.holder} pour {gap.item} — {gap.inquiry}"


def _execution(item: Condition) -> Iterable[str]:
    """Identify legal obstacles before considering any consequence at the merits."""
    if item.admissibility in {"inadmissible", "late"}:
        yield "Traiter d’abord l’irrecevabilité ou la tardiveté et les exceptions."
    elif item.operability == "ineffective":
        yield "Moyen inopérant dans ce cadre, indépendamment de la preuve."
    elif item.incidence == "none":
        yield "Vice sans incidence identifiée. Ne pas en déduire une annulation."
    elif item.merits == "unfounded":
        yield "Ne pas déduire une mesure d’un moyen non fondé."
    else:
        for proposal in sorted(item.relief, key=lambda row: row.priority):
            priority = (
                "À titre principal"
                if proposal.priority == "principal"
                else "À titre subsidiaire"
            )
            if proposal.consequence == "specific_measure":
                yield f"{priority} — vérifier si le motif impose une mesure déterminée (L. 911-1) et les circonstances d’exécution."
            elif proposal.consequence == "new_decision":
                yield f"{priority} — vérifier si une nouvelle décision après réexamen dans un délai déterminé est nécessaire (L. 911-2)."
            else:
                yield "Effet d’exécution à déterminer. Ne pas ajouter de demande."


def _quality(source: Source) -> int:
    """Compare reported primary support by scope. Secondary material is context."""
    if (
        source.kind not in {"statute", "judgment"}
        or source.position == "context"
    ):
        return 0
    if source.verification != "checked":
        return 0
    return {"decisive": 2, "relevant": 1, "unexamined": 0}[source.scope]


def _leaders(items: tuple[Condition, ...]) -> tuple[Source, ...]:
    """Preserve equally applicable contrary interpretations of the same locator."""
    candidates = {
        source: _quality(source)
        for item in items
        for source in item.sources
        if source.applies(item.on)
    }
    priority = max(candidates.values(), default=0)
    if not priority:
        return ()
    return tuple(
        sorted(
            (src for src, weight in candidates.items() if weight == priority),
            key=lambda src: (src.pinpoint, src.position, src.valid_until or ""),
        )
    )


def _decision(leaders: tuple[Source, ...]) -> tuple[Direction, str]:
    positions = {source.position for source in leaders}
    if not positions:
        return (
            "unresolved",
            "Aucun fondement primaire contrôlé et applicable signalé.",
        )
    if len(positions) != 1:
        return (
            "unresolved",
            "Les sources prioritaires appuient des interprétations opposées.",
        )
    direction = "supports" if positions == {"supports"} else "opposes"
    return (
        direction,
        "Priorité à la portée des motifs et textes primaires signalés, sous réserve de vérification.",
    )


def _incompatible(items: tuple[Condition, ...]) -> Iterable[str]:
    if len({item.proposition for item in items}) > 1:
        yield "Prémisses différentes sous la même condition."
    if len({item.on for item in items if item.on}) > 1:
        yield "Dates d’appréciation divergentes."


def _reservations(items: tuple[Condition, ...]) -> Iterable[str]:
    if any(item.missing_evidence for item in items):
        yield "Preuves manquantes à rechercher auprès des détenteurs identifiés."
    if any(item.objection and not item.response for item in items):
        yield "Objection en attente de réponse."
    if any(item.legal_status == "disputed" for item in items):
        yield "Interprétation juridique discutée."
    if any(
        src.verification == "pending" or not src.applies(item.on)
        for item in items
        for src in item.sources
    ):
        yield "Vérifier les sources en attente ou hors version applicable."


def _divergences(items: tuple[Condition, ...]) -> Iterable[str]:
    axes = {
        "preuve": {i.evidence_status for i in items} - {"unknown"},
        "contradictoire": {i.adversarial_status for i in items}
        - {"not_yet_discussed"},
        "recevabilité": {i.admissibility for i in items} - {"unknown"},
        "opérance": {i.operability for i in items} - {"unknown"},
        "bien-fondé": {i.merits for i in items} - {"uncertain"},
        "incidence": {i.incidence for i in items} - {"unknown"},
    }
    for axis, values in axes.items():
        if len(values) > 1:
            yield f"Désaccord sur {axis} — {', '.join(sorted(values))}."


def _finding(key: str, observations: list[Observation]) -> Finding:
    items = tuple(
        item for _, item in sorted(observations, key=lambda row: row[0])
    )
    incompatible = tuple(_incompatible(items))
    leaders = () if incompatible else _leaders(items)
    decision, rationale = _decision(leaders)
    if incompatible:
        rationale = " ".join(incompatible)
    reservations = [*_reservations(items), *_divergences(items)]
    if decision == "unresolved":
        reservations.append(rationale)
    follow_up = (
        f"Réexaminer la condition {key}. " + " ".join(reservations)
        if reservations
        else ""
    )
    return Finding(
        condition_id=key,
        task_ids=tuple(sorted({task for task, _ in observations})),
        position=decision,
        rationale=rationale,
        leading_sources=leaders,
        references=tuple(
            sorted({s.pinpoint for i in items for s in i.sources})
        ),
        guidance=tuple(
            dict.fromkeys(
                line
                for item in items
                for line in (*_proof(item), *_execution(item))
            )
        ),
        reservations=tuple(reservations),
        follow_up=follow_up,
    )


def synthesize(observations: tuple[Observation, ...]) -> tuple[Finding, ...]:
    """Group one question's reports by condition. Replayed observations count once."""
    groups: dict[str, list[Observation]] = defaultdict(list)
    for task, item in observations:
        groups[item.id].append((task, item))
    return tuple(_finding(key, groups[key]) for key in sorted(groups))
