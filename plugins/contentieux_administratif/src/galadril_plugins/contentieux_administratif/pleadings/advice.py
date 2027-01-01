"""Private owner-only compilation of the agent's advice. No court delivery operation."""

from galadril_plugins.law.strategy import Advice
from pydantic import JsonValue

from ..litigation.letter_request import (
    AdviceBindings as AdviceBindings,
)
from ..litigation.letter_request import (
    document_request,
)
from .graph import Evidence, PleadingRecords, one, role, text


async def advice_request(
    store: PleadingRecords,
    bindings: AdviceBindings,
    *,
    tenant_id: str,
    case_id: str,
    proceeding_id: str,
    party_id: str,
    position_id: str,
) -> dict[str, JsonValue]:
    """Resolve the selected private Position anew in the current owner session.

    The host supplies the tenant and installed consultation.json binding, never
    the agent. Pin membership and content for the vault's final authorization.
    """
    graph = Evidence(store)
    case = await graph.entity(case_id, "Case")
    if case.tenant_id != tenant_id:
        raise ValueError("Invalid consultation scope")
    await graph.entity(proceeding_id, "Proceeding")
    one(
        await graph.links(
            "CaseProceedings", target=proceeding_id, source=case_id
        )
    )
    await graph.entity(party_id, "Party")
    relation = one(await graph.links("CasePositions", target=position_id))
    if (
        set(relation.body.roles) != {"source", "proceeding", "party", "target"}
        or role(relation, "source") != case_id
        or role(relation, "proceeding") != proceeding_id
        or role(relation, "party") != party_id
    ):
        raise ValueError("Not a private consultation")
    position = await graph.entity(position_id, "Position")
    if (
        text(position, "grounds") != "Consultation confidentielle"
        or text(position, "relief") != "Analyse interne"
        or text(position, "argument") != "law.advice/1"
    ):
        raise ValueError("Missing agent consultation")
    advice = Advice.model_validate_json(text(position, "counterargument"))
    await graph.refresh()
    return await document_request(
        case_id,
        graph.sources(),
        case.workspace_id,
        {
            "advice_subject": advice.subject,
            "advice_body": "\n\n".join(p.text for p in advice.paragraphs),
            "recommendation": advice.recommendation,
        },
        bindings,
    )
