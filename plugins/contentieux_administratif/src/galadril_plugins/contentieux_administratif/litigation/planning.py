"""Describe legal work in the plugin; delegate scoped execution to Scribe."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Identifier = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]{0,31}$")]
_VICE_NATURE = {
    "danthony": "procedure_administrative",
    "el_bahi": "base_legale",
    "hallal": "motif",
}


class Ground(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        str_strip_whitespace=True,
        frozen=True,
        hide_input_in_errors=True,
    )
    id: Identifier
    question: str = Field(min_length=1, max_length=2048)
    cause: str = Field(min_length=1, max_length=256)
    branches: tuple[
        Annotated[str, Field(min_length=1, max_length=512)], ...
    ] = Field(min_length=1, max_length=16)
    passages: tuple[
        Annotated[str, Field(min_length=1, max_length=1024)], ...
    ] = Field(min_length=1, max_length=16)
    evidence: tuple[int, ...] = Field(default=(), max_length=8)
    status: Literal["raised", "lead"] = "raised"
    depends_on: tuple[Identifier, ...] = Field(default=(), max_length=128)

    @property
    def conditions(self) -> dict[str, str]:
        """Number the coordinator's immutable branches once for every collaborator."""
        return {
            f"c{n}": proposition
            for n, proposition in enumerate(self.branches, 1)
        }


class Decomposition(BaseModel):
    model_config = Ground.model_config
    relief: tuple[Annotated[str, Field(min_length=1, max_length=1024)], ...] = (
        Field(default=(), max_length=16)
    )
    common: str = Field(default="", max_length=4096)
    grounds: tuple[Ground, ...] = Field(min_length=1, max_length=128)

    @model_validator(mode="after")
    def dependencies(self) -> Decomposition:
        """Validate a finite DAG before scheduling any model work."""
        by_id = {item.id: item for item in self.grounds}
        if len(by_id) != len(self.grounds):
            raise ValueError("Ground identifiers must be unique")
        for ground in self.grounds:
            if len(set(ground.branches)) != len(ground.branches):
                raise ValueError("Duplicate legal condition")
            if len(set(ground.evidence)) != len(ground.evidence) or len(
                set(ground.depends_on)
            ) != len(ground.depends_on):
                raise ValueError("Duplicate ground dependency or exhibit")
        self.layers()
        return self

    def layers(self) -> tuple[tuple[Ground, ...], ...]:
        """Group independent grounds while preserving explicit legal dependencies."""
        pending = {item.id: item for item in self.grounds}
        finished: set[str] = set()
        layers: list[tuple[Ground, ...]] = []
        while pending:
            ready = tuple(
                item
                for item in pending.values()
                if set(item.depends_on) <= finished
            )
            if not ready:
                raise ValueError("Unknown or cyclic ground dependency")
            layers.append(ready)
            for item in ready:
                finished.add(item.id)
                del pending[item.id]
        return tuple(layers)

    def verify_source(self, memorandum: str, evidence_count: int) -> None:
        """Reject invented passages and exhibit indices before specialist delegation."""
        for ground in self.grounds:
            if any(
                not passage.strip() or passage not in memorandum
                for passage in ground.passages
            ):
                raise ValueError(
                    "Ground passage is absent from the original memorandum"
                )
            if any(
                index < 0 or index >= evidence_count
                for index in ground.evidence
            ):
                raise ValueError("Ground refers to unavailable evidence")


class IncidenceCheck(BaseModel):
    """Reject category mistakes without deciding the legal effect of a vice."""

    model_config = Ground.model_config
    mechanism: Literal[
        "danthony",
        "el_bahi",
        "hallal",
        "inoperance",
        "defaut_fondement",
        "absence_incidence",
        "regularisation",
    ]
    vice: Literal[
        "procedure_administrative",
        "procedure_juridictionnelle",
        "competence",
        "fond",
        "base_legale",
        "motif",
    ]
    scope_verified: bool
    premise_refs: tuple[str, ...] = Field(max_length=32)
    status: Literal["human_review_required"] = "human_review_required"

    @model_validator(mode="after")
    def compatible(self) -> IncidenceCheck:
        """Reject mismatched categories; identified premises still need human review."""
        if not self.scope_verified or not self.premise_refs:
            raise ValueError(
                "Incidence requires identified premises and an examined scope"
            )
        nature = _VICE_NATURE.get(self.mechanism)
        if nature is not None and self.vice != nature:
            raise ValueError(
                "Mechanism is incompatible with the nature of the vice"
            )
        return self
