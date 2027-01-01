"""Separate private negotiation advice, client instruction and court correspondence."""

from typing import Literal

from galadril_plugin_sdk.instances import InstanceId
from pydantic import Field

from .conditions import Record, Statement

type Choice = Literal["accept", "decline", "clarify", "extend"]


class Advice(Record):
    """Private comparison against continued litigation, never a mandate."""

    merits: Statement
    evidence: Statement
    objectives: Statement
    judgment: Statement
    concessions: Statement
    prospects: Statement
    outcome: Statement
    constraints: Statement
    recommendation: Choice
    reason: Statement


class Authorization(Record):
    """Explicit owner instruction bound to a single reviewed proposal revision."""

    assessment: InstanceId
    revision: int = Field(ge=1)
    choice: Choice

    def public_text(self, issued: str) -> tuple[str, str, str]:
        """Only fixed language and the attested date can cross the public boundary."""
        subject, reply = {
            "extend": (
                "Prolongation du délai de réponse",
                "Afin de permettre un examen utile des modalités proposées, je sollicite une prolongation du délai de réponse. Cette demande ne préjuge pas de ma position sur la médiation.",
            ),
            "accept": (
                "Accord pour participer à une médiation",
                "Pour ma part, je donne mon accord à la mise en œuvre de cette médiation, sans préjuger de son issue.",
            ),
            "decline": (
                "Poursuite de l’instruction",
                "Pour ma part, je ne souhaite pas donner suite à cette proposition et sollicite la poursuite de l’instruction.",
            ),
            "clarify": (
                "Précisions sur les modalités de la médiation",
                "Avant de me prononcer, je vous serais reconnaissant de bien vouloir préciser la durée envisagée de la médiation et son coût éventuel pour les parties.",
            ),
        }[self.choice]
        return (
            subject,
            f"Vous avez proposé aux parties, le {issued}, de recourir à une médiation.",
            reply,
        )
