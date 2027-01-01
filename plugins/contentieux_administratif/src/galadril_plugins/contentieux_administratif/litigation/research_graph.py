"""Attach authorized legal assessments to the installed Law ontology."""

from dataclasses import dataclass
from datetime import date
from typing import Protocol

from galadril_plugin_sdk.instances import Instance, InstanceContext
from galadril_plugins.contentieux_administratif.litigation.inquiry import (
    Inquiry,
    Issue,
    PreparationRejected,
)
from galadril_plugins.contentieux_administratif.litigation.reads import (
    ReadingPort as ReadingPort,
)
from galadril_plugins.contentieux_administratif.litigation.reads import (
    ordered_map,
    revisions_match,
)
from galadril_plugins.contentieux_administratif.research.temporal import (
    TemporalReceipt,
)
from pydantic import JsonValue


class ResearchWriter(Protocol):
    """The host binds the authenticated installation, workspace and actor."""

    saved: list[Instance]

    def branch(self) -> "ResearchWriter":
        """Return a fresh receipt list under the identical authenticated writer."""
        ...

    async def entity(
        self,
        symbol: str,
        *,
        documents: tuple[str, ...] = (),
        **fields: JsonValue,
    ) -> Instance: ...
    async def link(
        self, symbol: str, **roles: Instance | tuple[Instance, ...]
    ) -> None: ...


@dataclass(frozen=True, repr=False)
class QuestionSnapshot:
    """Hold only an assistant proposal and pins into its persisted GOL subgraph."""

    key: str
    topic: str
    payload: str
    participants: tuple[Instance, ...]


@dataclass(frozen=True, repr=False)
class WorkingRecord:
    """Pin the legal working graph without putting the conversation in GOL."""

    records: tuple[Instance, ...]
    notes: dict[str, Instance]
    labels: dict[str, str]
    source_sets: dict[str, set[str]]
    anchors: tuple[Instance, Instance, Instance]
    questions: tuple[QuestionSnapshot, ...] = ()

    async def recall(
        self, store: ReadingPort, key: str
    ) -> dict[str, JsonValue]:
        """Resolve exactly one finding without copying actor, tenant or private record fields."""
        (finding,) = await self.recall_many(store, (key,))
        return finding

    async def recall_many(
        self, store: ReadingPort, keys: tuple[str, ...]
    ) -> tuple[dict[str, JsonValue], ...]:
        """Resolve one ordered projection from the union of selected GOL pins.

        Resolve shared authorities once inside the call. A new request always
        reauthorizes its case and participants. No partial result is returned
        on denial, conflicting revisions or a changed cabinet.
        """
        questions = {q.key: q for q in self.questions}
        if (
            not keys
            or len(keys) > len(questions)
            or len(questions) != len(self.questions)
            or len(set(keys)) != len(keys)
            or not questions.keys() >= set(keys)
        ):
            raise ValueError("Unknown or ambiguous question")
        selected = tuple(questions[key] for key in keys)
        records = {row.instance_id: row for row in self.records}
        if len(records) != len(self.records):
            raise ValueError("Ambiguous research record")
        pins: dict[str, Instance] = {}
        for question in selected:
            if not question.participants:
                raise ValueError("Missing research participants")
            for row in question.participants:
                if records.get(row.instance_id) != row:
                    raise ValueError("Unbound research participant")
                pins[row.instance_id] = row
        await self._validate(store, tuple(pins.values()))
        if len(selected) > 1:
            await self._validate(store, ())
        return tuple(self._finding(q) for q in selected)

    @staticmethod
    def _finding(question: QuestionSnapshot) -> dict[str, JsonValue]:
        issue = Issue.model_validate_json(question.payload)
        if issue.topic != question.topic:
            raise ValueError("Changed research topic")
        return {
            "question": question.key,
            "topic": issue.topic,
            "on": issue.on.isoformat(),
            "rule": issue.rule,
            "conditions": issue.conditions,
            "support": [*issue.support, *issue.both],
            "against": [*issue.against, *issue.both],
            "objection": issue.objection,
            "gap": issue.gap,
            "authorities": list(issue.authorities),
        }

    async def recheck(self, store: ReadingPort) -> None:
        """Recheck each participant under the active principal before reuse."""
        await self._validate(store, self.records)

    async def _validate(
        self, store: ReadingPort, rows: tuple[Instance, ...]
    ) -> None:
        if not await revisions_match(store, self.anchors + rows):
            raise ValueError("Changed or withdrawn research")


async def record_inquiry(
    writer: ResearchWriter,
    *,
    case: Instance,
    proceeding: Instance,
    claimant: Instance,
    aliases: dict[str, str],
    inquiry: Inquiry,
    observed: set[str],
    consulted: dict[str, str],
    day: date,
    temporal: tuple[TemporalReceipt, ...] = (),
) -> WorkingRecord:
    """Bind conditions and competing evidence to separate, non-filed positions."""
    inquiry.validate_record(observed, consulted, day, temporal=temporal)
    reviews = {row.reading.source.version.identifier: row for row in temporal}
    if not inquiry.evidence() <= aliases.keys():
        raise PreparationRejected("missing_original")
    if len(set(aliases.values())) != len(aliases):
        raise PreparationRejected("ambiguous_original")
    InstanceContext(version=1, instances=(case, proceeding, claimant))
    if writer.saved or any(
        row.state != "active"
        or row.definition.ontology_id != "law.core"
        or row.definition.module_version not in {"0.9.0", "0.10.0"}
        or row.definition.symbol != symbol
        for row, symbol in (
            (case, "Case"),
            (proceeding, "Proceeding"),
            (claimant, "Party"),
        )
    ):
        raise PreparationRejected("stale_scope")
    scope = {"source": case, "proceeding": proceeding}
    versions = {v.identifier: v for v in inquiry.versions}
    notes: dict[str, Instance] = {}
    labels: dict[str, str] = {}
    source_sets: dict[str, set[str]] = {}
    # A version shared by several questions keeps its first authorized context.
    owners: dict[str, Issue] = {}
    for issue in inquiry.issues:
        for key in issue.authorities:
            owners.setdefault(key, issue)
            source_sets.setdefault(key, set()).update(
                aliases[name]
                for name in (*issue.support, *issue.against, *issue.both)
            )

    async def persist_version(key: str) -> Instance:
        issue = owners[key]
        version = versions[key]
        review = reviews.get(key)
        checked = day
        audit = "sha256=" + consulted[version.fingerprint()]
        if review is not None:
            if review.reading.checked_at is None:
                raise PreparationRejected("invalid_receipt")
            checked = review.reading.checked_at.date()
            audit = review.model_dump_json()
        return await writer.entity(
            "ResearchNote",
            question=issue.conditions,
            analysis=issue.rule,
            hypothesis=audit,
            source_kind="legislation"
            if key.startswith("LEGIARTI")
            else "case_law",
            source_id=key,
            source_version=f"{version.start.isoformat()} | {version.label}",
            applicable_on=issue.on.isoformat(),
            verified_on=checked.isoformat(),
        )

    branches = tuple(writer.branch() for _ in inquiry.issues)
    if (
        any(branch.saved for branch in branches)
        or len({id(branch.saved) for branch in (*branches, writer)})
        != len(branches) + 1
    ):
        raise PreparationRejected("stale_scope")
    keys = tuple(owners)
    ordered_notes = await ordered_map(keys, persist_version)
    if len(writer.saved) != len(ordered_notes) or {
        row.instance_id: row for row in writer.saved
    } != {row.instance_id: row for row in ordered_notes}:
        raise PreparationRejected("stale_scope")
    writer.saved[:] = ordered_notes
    for key, note in zip(keys, ordered_notes, strict=True):
        notes[key] = note
        labels[key] = versions[key].label

    async def persist_issue(number: int) -> QuestionSnapshot:
        issue = inquiry.issues[number]
        branch = branches[number]
        positive = tuple(aliases[key] for key in (*issue.support, *issue.both))
        contrary = tuple(aliases[key] for key in (*issue.against, *issue.both))
        position = await branch.entity(
            "Position",
            relief="Analyse préparatoire",
            grounds=issue.topic,
            argument=issue.rule,
            counterargument=issue.objection,
            documents=tuple(dict.fromkeys(positive + contrary)),
        )
        await branch.link(
            "CasePositions", **scope, party=claimant, target=position
        )
        predicates = [
            await branch.entity(
                "FactAssessment",
                statement=issue.conditions,
                status="alleged",
                rationale=issue.on.isoformat(),
                documents=positive,
            )
        ]
        if contrary:
            predicates.append(
                await branch.entity(
                    "FactAssessment",
                    statement=issue.objection,
                    status="contested",
                    rationale=issue.on.isoformat(),
                    documents=contrary,
                )
            )
        if issue.gap:
            predicates.append(
                await branch.entity(
                    "FactAssessment",
                    statement=issue.gap,
                    status="alleged",
                    rationale="Question ouverte",
                )
            )
        await branch.link(
            "CaseFacts", **scope, position=position, target=tuple(predicates)
        )
        linked = tuple(notes[key] for key in issue.authorities)
        if linked:
            await branch.link(
                "CaseResearch", **scope, position=position, target=linked
            )
        return QuestionSnapshot(
            f"q{number + 1}",
            issue.topic,
            issue.model_dump_json(),
            (*branch.saved, *linked),
        )

    try:
        questions = await ordered_map(
            tuple(range(len(branches))), persist_issue
        )
    finally:
        # Keep receipts for already committed rows even when another branch fails.
        for branch in branches:
            writer.saved.extend(branch.saved)
    for start in range(0, len(writer.saved), 63):
        InstanceContext(
            version=1, instances=(case, *writer.saved[start : start + 63])
        )
    return WorkingRecord(
        tuple(writer.saved),
        notes,
        labels,
        source_sets,
        (case, proceeding, claimant),
        tuple(questions),
    )
