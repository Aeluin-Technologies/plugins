"""Authorized, deterministic generation from one filing and its supporting records."""

import asyncio
import json
import unittest
from dataclasses import replace
from datetime import date
from importlib.resources import files
from itertools import permutations
from uuid import UUID

from galadril_plugin_sdk.instances import (
    DefinitionPin,
    Instance,
    InstanceBody,
    InstanceSearch,
    VaultReference,
)
from galadril_plugins.contentieux_administratif.litigation.letter_request import (
    LetterBindings,
)
from galadril_plugins.contentieux_administratif.pleadings import (
    Selection,
    prepare_pleading,
    reviewed_pleading,
)
from galadril_plugins.law.strategy import Advice, AdviceParagraph
from pydantic import JsonValue, TypeAdapter


def uid(n: int) -> str:
    return str(UUID(int=n))


def record(
    n: int,
    symbol: str,
    roles: dict[str, tuple[str, ...]] | None = None,
    **fields: JsonValue,
) -> Instance:
    return Instance(
        tenant_id="test",
        actor_id="owner",
        workspace_id=uid(90),
        installation_id=uid(91),
        instance_id=uid(n),
        revision=1,
        state="active",
        definition=DefinitionPin(
            ontology_id="law.core",
            module_version="0.10.0",
            source_revision="commit",
            generation="a" * 32,
            sha256="b" * 64,
            symbol=symbol,
            kind="relation" if roles else "entity",
        ),
        body=InstanceBody(
            fields=fields,
            roles=roles or {},
            documents=(f"{n:032x}",) if symbol == "Exhibit" else (),
        ),
    )


def edge(n: int, symbol: str, **roles: int | tuple[int, ...]) -> Instance:
    return record(
        n,
        symbol,
        {
            name: (uid(value),)
            if isinstance(value, int)
            else tuple(map(uid, value))
            for name, value in roles.items()
        },
    )


class Records:
    """Only exact entity lookups and bounded relation searches are available."""

    def __init__(self) -> None:
        self.revoked: set[str] = set()
        self.rows = {
            row.instance_id: row
            for row in (
                record(1, "Case", title="Secret title"),
                record(
                    2, "Proceeding", procedure="exces_pouvoir", number="2026-1"
                ),
                record(
                    3,
                    "Filing",
                    title="Annulation",
                    kind="requete",
                    revision_number="1",
                    body=r"Argument & \input{x}",
                ),
                record(
                    4, "Court", name="Tribunal fictif", postal_address="Greffe"
                ),
                record(5, "Party", name="Never disclose"),
                record(6, "Party", name="Commune fictive"),
                record(7, "Participation", quality="requérante"),
                record(8, "Participation", quality="défenderesse"),
                record(
                    9, "ContestedAct", title="Arrêté fictif", date="2026-01-03"
                ),
                record(
                    10,
                    "Exhibit",
                    number="1",
                    title="Arrêté",
                    passage="Not for export",
                ),
                record(11, "Exhibit", number="2", title="Reçu"),
                record(12, "Exhibit", number="3", title="Courrier"),
                record(
                    13,
                    "Position",
                    relief="Annuler l’arrêté.",
                    grounds="Incompétence",
                ),
                record(
                    14,
                    "ResearchNote",
                    question="Q",
                    analysis="Secret analysis",
                    source_kind="legislation",
                    source_id="Règle fictive",
                    source_version="A",
                    applicable_on="2026-01-03",
                    verified_on="2026-01-07",
                ),
                record(15, "Party", name="Association fictive"),
                record(16, "Participation", quality="corequérante"),
                edge(20, "CaseProceedings", source=1, target=2),
                edge(21, "CaseFilings", source=1, proceeding=2, target=3),
                edge(22, "ProceedingCourt", source=2, target=4),
                edge(23, "ProceedingClaimants", source=2, target=(5, 15)),
                edge(24, "ProceedingDefendants", source=2, target=6),
                edge(25, "Appearance", proceeding=2, participant=5, capacity=7),
                edge(26, "Appearance", proceeding=2, participant=6, capacity=8),
                edge(27, "ProceedingContestedActs", source=2, target=9),
                edge(
                    28,
                    "CaseExhibits",
                    source=1,
                    proceeding=2,
                    filing=3,
                    target=(10, 11, 12),
                ),
                edge(
                    29,
                    "CasePositions",
                    source=1,
                    proceeding=2,
                    filing=3,
                    party=5,
                    target=13,
                ),
                edge(
                    30,
                    "CaseResearch",
                    source=1,
                    proceeding=2,
                    position=13,
                    target=14,
                ),
                edge(
                    31, "Appearance", proceeding=2, participant=15, capacity=16
                ),
            )
        }

    async def get(self, instance_id: str) -> Instance:
        row = self.rows[instance_id]
        if self.revoked.intersection(row.body.documents):
            raise PermissionError("Attachment unavailable")
        return row

    async def search(self, query: InstanceSearch) -> tuple[Instance, ...]:
        return tuple(
            row
            for row in self.rows.values()
            if row.definition.symbol == query.symbol
            and query.fields.items() <= row.body.fields.items()
            and (
                query.related_to is None
                or any(
                    query.related_to in ids for ids in row.body.roles.values()
                )
            )
        )[: query.limit]


class MemoryWriter:
    """Serialize each returned record before the independent projection reads it."""

    def __init__(self, store: Records) -> None:
        self.store = store
        self.sequence = 100

    def append(self, row: Instance) -> Instance:
        self.store.rows[row.instance_id] = Instance.model_validate_json(
            row.model_dump_json()
        )
        self.sequence += 1
        return row

    async def entity(
        self,
        symbol: str,
        *,
        documents: tuple[str, ...] = (),
        **fields: JsonValue,
    ) -> Instance:
        if documents:
            raise ValueError("Unexpected original")
        return self.append(record(self.sequence, symbol, None, **fields))

    async def link(
        self, symbol: str, **roles: Instance | tuple[Instance, ...]
    ) -> None:
        self.append(
            record(
                self.sequence,
                symbol,
                {
                    key: tuple(
                        row.instance_id
                        for row in (
                            value if isinstance(value, tuple) else (value,)
                        )
                    )
                    for key, value in roles.items()
                },
            )
        )


def advice(key: str) -> Advice:
    return Advice(
        subject="Évaluation du risque",
        paragraphs=(
            AdviceParagraph(points=(key,), text="Réserve strictement interne."),
        ),
        recommendation="Vérifier la date du registre.",
    )


class PleadingsTest(unittest.IsolatedAsyncioTestCase):
    async def test_historical_review_never_backdates_or_permits_filing(
        self,
    ) -> None:
        from datetime import UTC, datetime

        from galadril_plugins.contentieux_administratif.pleadings.consultations import (
            ResearchReview,
        )
        from galadril_plugins.contentieux_administratif.research.piste_references import (
            OfficialVersion,
        )
        from galadril_plugins.contentieux_administratif.research.temporal import (
            Basis,
            Reading,
            Reliance,
            SourceHistory,
            TemporalReceipt,
        )

        cutoff = datetime(2026, 1, 9, 23, tzinfo=UTC)
        checked = datetime(2027, 1, 1, tzinfo=UTC)
        version = OfficialVersion(
            identifier="CETATEXT000000000123",
            label="Décision de contrôle",
            start=date(2026, 1, 6),
            end=None,
        )
        reading = Reading(
            source=SourceHistory(
                version=version,
                published_on=date(2026, 1, 7),
                available_at=cutoff,
                expiry="not_applicable",
                access_proof="d" * 64,
                passage="b" * 64,
            ),
            scope="a" * 64,
            cutoff=cutoff,
            consulted_at=checked,
            checked_at=checked,
            reviewer="f" * 64,
        )
        receipt = TemporalReceipt(
            uses=(
                Reliance(
                    question=1,
                    proposition="c" * 64,
                    reading=reading,
                    basis=Basis(
                        on=date(2026, 1, 3),
                        event="act",
                        reason="Portée confidentielle",
                        interpretation="applicable",
                    ),
                ),
            ),
            admitted_at=checked,
        )
        note = record(
            14,
            "ResearchNote",
            question="Q",
            analysis="Secret analysis",
            source_kind="case_law",
            source_id=version.identifier,
            source_version="2026-01-06 | Décision de contrôle",
            applicable_on="2026-01-03",
            verified_on="2027-01-01",
            hypothesis=receipt.model_dump_json(),
        )
        self.store.rows[uid(14)] = note
        pins = frozenset({receipt.digest()})
        verified = ResearchReview(
            day=cutoff.date(),
            versions=(version,),
            receipts=frozenset({version.fingerprint()}),
            historical=pins,
        )
        verified.verify((note,), {version.identifier}, ())
        for wrong in (frozenset[str](), frozenset({"0" * 64})):
            with self.assertRaises(ValueError):
                verified.model_copy(update={"historical": wrong}).verify(
                    (note,), {version.identifier}, ()
                )
            with self.assertRaises(ValueError):
                await prepare_pleading(
                    self.store,
                    self.selection.model_copy(update={"historical": wrong}),
                )
        replay = self.selection.model_copy(update={"historical": pins})
        draft = await prepare_pleading(self.store, replay)
        self.assertIn("historical.review_only", draft.review_issues)
        self.assertNotIn("Portée confidentielle", str(draft.variables))
        with self.assertRaises(ValueError):
            await reviewed_pleading(self.store, draft, self.bindings)

    async def test_removing_a_citation_cannot_bypass_the_review(self) -> None:
        from galadril_plugins.contentieux_administratif.pleadings import (
            ProofReview,
        )
        from galadril_plugins.law.writing import FilingText, Ground, Passage

        self._complete_public_addresses()
        del self.store.rows[uid(30)]
        paragraph = Passage(text="Le demandeur en déduit une irrégularité.")
        prose = FilingText(
            grounds=(Ground(heading="Portée", paragraphs=(paragraph,)),)
        )
        self.store.rows[uid(3)] = record(
            3,
            "Filing",
            title="Contestations sur la procédure",
            kind="replique",
            revision_number="1",
            body=prose.encode(),
        )
        preview = await prepare_pleading(self.store, self.selection)
        self.assertIn("evidence.review_required", preview.review_issues)
        key = preview.proofs[0].key
        covered = ProofReview(
            key=key, result="no_documentary_claim", publication="suitable"
        )
        selected = self.selection.model_copy(
            update={"proof_reviews": (covered,)}
        )
        self.assertFalse(
            (await prepare_pleading(self.store, selected)).review_issues
        )
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            await prepare_pleading(
                self.store,
                selected.model_copy(
                    update={"proof_reviews": (covered, covered)}
                ),
            )
        required = ProofReview(
            key=key, result="supported", documents=(f"{75:032x}",)
        )
        scoped = await prepare_pleading(
            self.store,
            selected.model_copy(update={"proof_reviews": (required,)}),
        )
        self.assertIn("evidence.uncited_source", scoped.review_issues)
        with self.assertRaises(ValueError):
            ProofReview(
                key=key,
                result="no_documentary_claim",
                documents=required.documents,
            )

    async def test_date_review_is_private_and_bound_to_cited_pages(
        self,
    ) -> None:
        from galadril_plugins.contentieux_administratif.pleadings.prose import (
            ExhibitCheck,
        )
        from galadril_plugins.law.writing import (
            FilingText,
            Ground,
            Page,
            Passage,
        )

        del self.store.rows[uid(30)]
        evidence = "a" * 64
        private = "c" * 32
        self.store.rows[uid(10)] = record(
            10, "Exhibit", number="1", title="Acte", fingerprint=evidence
        )
        self.store.rows[uid(65)] = record(65, "TimelineEntry").model_copy(
            update={
                "body": InstanceBody(
                    fields={
                        "occurred_on": "2025-03-01",
                        "description": "Source privée",
                    },
                    documents=(private,),
                )
            }
        )
        self.store.rows[uid(66)] = edge(
            66, "CaseTimeline", source=1, proceeding=2, filing=3, target=65
        )
        page = Page(exhibit=uid(10), page=2)
        selection = self.selection.model_copy(
            update={
                "exhibit_checks": (
                    ExhibitCheck(
                        exhibit=page.exhibit, pages=2, fingerprint=evidence
                    ),
                ),
                "consulted_pages": frozenset({page}),
            }
        )
        passage = Passage(
            text="Notification le 1er mars 2025 et délai au 2 mai 2025 [p1].",
            pages=(page,),
        )
        self.store.rows[uid(3)] = record(
            3,
            "Filing",
            title="Annulation de la mesure",
            kind="requete",
            revision_number="1",
            body=FilingText(
                grounds=(Ground(heading="Délai", paragraphs=(passage,)),)
            ).encode(),
        )
        draft = await prepare_pleading(self.store, selection)
        (gap,) = draft.date_gaps({(evidence, 2): "Le 11 mars 2025"})
        self.assertEqual(
            (gap.ground, gap.ordinal, gap.day), (1, 1, date(2025, 3, 1))
        )
        self.assertEqual(gap.other_documents, frozenset({private}))
        self.assertEqual(gap.reason, "not_located")
        self.assertNotIn(private, repr(gap))
        self.assertNotIn(private, str(draft.variables))
        self.assertNotIn("Source privée", str(draft.variables))
        (short,) = draft.date_gaps(
            {(evidence, 2): "Mars 2025. Envoi le 1er\nmars à 10 h."}
        )
        self.assertEqual(short.reason, "year_not_explicit")
        (different_year,) = draft.date_gaps(
            {(evidence, 2): "Le 1er mars 2024."}
        )
        self.assertEqual(different_year.reason, "not_located")
        (extra_digit,) = draft.date_gaps({(evidence, 2): "Le 001 mars 2025."})
        self.assertEqual(extra_digit.reason, "not_located")
        for spelling in (
            "01/03/2025",
            "1.3.2025",
            "2025-03-01",
            "1er\u00a0MARS 2025",
            "1 mars\n2025",
        ):
            self.assertFalse(draft.date_gaps({(evidence, 2): spelling}))
        for pages in (
            {(evidence, 1): "2025-03-01"},
            {("b" * 64, 2): "2025-03-01"},
            {(evidence, 2): " "},
        ):
            (gap,) = draft.date_gaps(pages)
            self.assertEqual(gap.reason, "page_unavailable")
        self.assertIn("evidence.review_required", draft.review_issues)
        self.store.revoked.add(private)
        with self.assertRaises(PermissionError):
            await prepare_pleading(self.store, selection)

    async def test_two_named_exhibits_survive_filing_and_projection(
        self,
    ) -> None:
        from galadril_plugins.contentieux_administratif.pleadings.prose import (
            ExhibitCheck,
        )
        from galadril_plugins.law.composition import Binder
        from galadril_plugins.law.writing import FilingText, Page

        del self.store.rows[uid(30)]
        pages: dict[tuple[str, int], Page] = {}
        checks: list[ExhibitCheck] = []
        for n, title, page in ((1, "Acte", 2), (2, "Reçu", 3)):
            exhibit = uid(n + 9)
            fingerprint = str(n) * 64
            self.store.rows[exhibit] = record(
                n + 9,
                "Exhibit",
                number=str(n),
                title=title,
                fingerprint=fingerprint,
            )
            pages[(f"D{n + 4:02}", page)] = Page(exhibit=exhibit, page=page)
            checks.append(
                ExhibitCheck(
                    exhibit=exhibit, pages=page, fingerprint=fingerprint
                )
            )
        pages[("D06", 1)] = Page(exhibit=uid(11), page=1)
        ground = Binder(pages, {}).ground(
            "Notification",
            "Le reçu vise cet acte. [p6:3!] [p5:2!] Le greffe en atteste. M. [p6:1] Dupont le confirme.",
            (),
        )
        filing = FilingText(grounds=(ground,))
        self.assertEqual(FilingText.decode(filing.encode()), filing)
        self.store.rows[uid(3)] = record(
            3,
            "Filing",
            title="Annulation de la mesure",
            kind="requete",
            revision_number="1",
            body=filing.encode(),
        )
        selection = self.selection.model_copy(
            update={
                "exhibit_checks": tuple(checks),
                "consulted_pages": frozenset(pages.values()),
            }
        )
        preview = await prepare_pleading(self.store, selection)
        body = preview.variables["body"]
        self.assertIn("cet acte (||I|2|3|| ; ||I|1|-||). Le greffe", body)
        self.assertIn("M. (||P|2|1||) Dupont", body)
        self.assertEqual(body.count("||I|"), 2)
        self.assertLess(body.index("||I|2|3||"), body.index("||I|1|-||"))
        self.assertEqual(len(preview.proofs), 1)
        self.assertEqual(len(preview.proofs[0].documents), 2)

    def test_authorities_share_parentheses(self) -> None:
        from galadril_plugins.contentieux_administratif.pleadings.details import (
            print_paragraphs,
        )

        labels = {
            "art. R. 10 du code du travail": "LEGIARTI000000000101",
            "art. L. 5 du code du travail": "LEGIARTI000000000102",
            "art. R. 12 du code du travail": "LEGIARTI000000000103",
            "CE, 1er mars 2000, n° 123": "CETATEXT000000000104",
            "art. R. 9 du CJA": "LEGIARTI000000000105",
        }
        result = print_paragraphs(
            "Texte " + " ".join(f"({v})" for v in labels) + ".", labels, set()
        )
        self.assertEqual(result.count(" du code du travail"), 1)
        self.assertEqual(result.count(" ; "), 2)
        self.assertNotIn(") (", result)
        for key in labels.values():
            self.assertEqual(result.count(key), 1)
        self.assertEqual(print_paragraphs("(a) (b)", labels, set()), "(a) (b)")

    async def test_exhibit_groups_use_authenticated_lengths_and_keep_page_pins(
        self,
    ) -> None:
        from galadril_plugins.contentieux_administratif.pleadings.prose import (
            ExhibitCheck,
        )
        from galadril_plugins.law.writing import (
            FilingText,
            Ground,
            Page,
            Passage,
        )

        del self.store.rows[uid(30)]
        pages = tuple(Page(exhibit=uid(n + 9), page=n) for n in (1, 2, 3))
        checks: list[ExhibitCheck] = []
        for n, page in enumerate(pages, 1):
            self.store.rows[page.exhibit] = record(
                n + 9,
                "Exhibit",
                number=str(n),
                title=f"Document {n}",
                fingerprint=str(n) * 64,
            )
            if n < 3:
                checks.append(
                    ExhibitCheck(
                        exhibit=page.exhibit,
                        pages=4 + n,
                        fingerprint=str(n) * 64,
                    )
                )
        prose = FilingText(
            grounds=(
                Ground(
                    section="Sur les moyens communs",
                    heading="Publicité",
                    paragraphs=(
                        Passage(
                            text="Le dossier [p1] [p2] [p3].",
                            pages=(
                                pages[1],
                                pages[0],
                                Page(exhibit=uid(11), page=5),
                            ),
                            featured=1,
                        ),
                        Passage(
                            text="Deux affichages [p1] [p2][p3].", pages=pages
                        ),
                        Passage(
                            text="Le délai ([p1]) ([p2]) est contesté [p3].",
                            pages=pages,
                        ),
                        Passage(
                            text="Le service écrit « avis » [p1].",
                            pages=pages[:1],
                        ),
                        Passage(
                            text="L’arrêté est publié [p1] [p2] [p3].",
                            pages=pages,
                            featured=2,
                        ),
                    ),
                ),
            )
        )
        self.store.rows[uid(3)] = record(
            3,
            "Filing",
            title="Annulation de la mesure",
            kind="requete",
            revision_number="1",
            body=prose.encode(),
        )
        selection = self.selection.model_copy(
            update={
                "exhibit_checks": tuple(checks),
                "consulted_pages": frozenset(pages),
            }
        )
        preview = await prepare_pleading(self.store, selection)
        text = preview.variables["body"]
        self.assertIn("[partie]Sur les moyens communs", text)
        self.assertIn("||I|2|2, 5|| ; ||P|1|-||", text)
        self.assertIn(
            "Deux affichages (||P|1|-|| ; ||P|2|2|| ; ||P|3|3||).", text
        )
        self.assertIn(
            "Le délai (||P|1|-|| ; ||P|2|2||) est contesté (||P|3|3||).", text
        )
        self.assertIn("||Q|avis|| (||P|1|1||).", text)
        single = checks[0].model_copy(update={"pages": 1})
        shortened = await prepare_pleading(
            self.store,
            selection.model_copy(
                update={"exhibit_checks": (single, checks[1])}
            ),
        )
        self.assertIn("||Q|avis|| (||P|1|-||).", shortened.variables["body"])
        self.assertIn("publié (||P|1|-|| ; ||P|3|3||).||D|2|2||", text)
        self.assertIn("unverified.page", preview.review_issues)
        self.assertEqual(
            FilingText.decode(str(self.store.rows[uid(3)].body.fields["body"])),
            prose,
        )

    async def test_source_review_is_private_and_bound_to_the_actual_paragraph(
        self,
    ) -> None:
        from galadril_plugins.contentieux_administratif.pleadings import (
            ProofReview,
        )
        from galadril_plugins.contentieux_administratif.pleadings.prose import (
            ExhibitCheck,
        )
        from galadril_plugins.law.writing import (
            FilingText,
            Ground,
            Page,
            Passage,
        )

        self._complete_public_addresses()
        del self.store.rows[uid(30)]
        row = self.store.rows[uid(10)]
        self.store.rows[uid(10)] = record(
            10, "Exhibit", number="1", title="Registre", fingerprint="a" * 64
        )
        page = Page(exhibit=uid(10), page=1)
        selection = self.selection.model_copy(
            update={
                "exhibit_checks": (
                    ExhibitCheck(
                        exhibit=page.exhibit, pages=2, fingerprint="a" * 64
                    ),
                ),
                "consulted_pages": frozenset({page}),
            }
        )

        def file(text: str) -> None:
            prose = FilingText(
                grounds=(
                    Ground(
                        heading="Publicité",
                        paragraphs=(Passage(text=text, pages=(page,)),),
                    ),
                )
            )
            self.store.rows[uid(3)] = record(
                3,
                "Filing",
                title="Annulation de la mesure",
                kind="requete",
                revision_number="1",
                body=prose.encode(),
            )

        file("Publication et transmission sont établies [p1].")
        preview = await prepare_pleading(self.store, selection)
        self.assertIn("evidence.review_required", preview.review_issues)
        self.assertEqual(len(preview.proofs), 1)
        target = preview.proofs[0]
        self.assertEqual(target.documents, row.body.documents)
        outside = f"{500:032x}"
        uncited = f"{11:032x}"
        gap = preview.compare_documents(
            1, frozenset((*target.documents, uncited, outside))
        )
        self.assertEqual(gap.outside_inventory, frozenset({outside}))
        self.assertEqual(gap.elsewhere, frozenset({uncited}))
        with self.assertRaisesRegex(ValueError, "Unknown ground"):
            preview.compare_documents(2, frozenset({outside}))
        with self.assertRaisesRegex(ValueError, "evidence.review_required"):
            await reviewed_pleading(self.store, preview, self.bindings)

        async def review(finding: ProofReview):
            return await prepare_pleading(
                self.store,
                selection.model_copy(update={"proof_reviews": (finding,)}),
            )

        private = f"{500:032x}"
        depends = ProofReview(
            key=target.key,
            result="supported",
            documents=(*target.documents, private),
        )
        incomplete = await review(depends)
        self.assertIn("evidence.uncited_source", incomplete.review_issues)
        self.assertNotIn(private, str(incomplete.variables))
        self.assertNotIn(private, repr(depends))
        selected_row = self.store.rows[uid(3)]
        selected_text = FilingText.decode(str(selected_row.body.fields["body"]))
        assert selected_text is not None
        ground = selected_text.grounds[0]
        marked = ground.paragraphs[0].model_copy(update={"featured": 1})
        structured = selected_text.model_copy(
            update={
                "grounds": (
                    ground.model_copy(update={"paragraphs": (marked,)}),
                )
            }
        )
        self.store.rows[uid(3)] = selected_row.model_copy(
            update={
                "body": InstanceBody(
                    fields={
                        **selected_row.body.fields,
                        "body": structured.encode(),
                    }
                )
            }
        )
        emphasized = await prepare_pleading(self.store, selection)
        self.assertIn("établies.||D|1|-||", emphasized.variables["body"])
        self.assertNotEqual(emphasized.proofs[0].key, target.key)
        self.store.rows[uid(3)] = selected_row
        identity = ProofReview(key=target.key, result="identity_unresolved")
        self.assertIn(
            "evidence.identity_unresolved",
            (await review(identity)).review_issues,
        )
        file("La publication est établie [p1].")
        self.assertIn(
            "evidence.stale_review", (await review(depends)).review_issues
        )
        fresh = await prepare_pleading(self.store, selection)
        verified = ProofReview(
            key=fresh.proofs[0].key,
            result="supported",
            documents=target.documents,
        )
        for issue in ("pending", "internal", "duty_unresolved", "overstated"):
            withheld = await review(
                verified.model_copy(update={"publication": issue})
            )
            self.assertIn("publication." + issue, withheld.review_issues)
            with self.assertRaisesRegex(ValueError, "publication"):
                await reviewed_pleading(self.store, withheld, self.bindings)
        verified = verified.model_copy(update={"publication": "suitable"})
        checked = await review(verified)
        self.assertFalse(checked.review_issues)
        self.assertNotIn(
            verified.key,
            str(await reviewed_pleading(self.store, checked, self.bindings)),
        )
        with self.assertRaises(ValueError):
            ProofReview(key=target.key, result="supported")
        self.store.revoked.add(target.documents[0])
        with self.assertRaises(PermissionError):
            await reviewed_pleading(self.store, checked, self.bindings)

    def setUp(self) -> None:
        self.store = Records()
        self.selection = Selection(
            case_id=uid(1),
            proceeding_id=uid(2),
            filing_id=uid(3),
            author_id=uid(5),
            signed_on=date(2026, 1, 10),
        )
        self.bindings = LetterBindings(
            activation_revision=uid(90),
            template_id="a" * 32,
            template_version="b" * 64,
            party_name=VaultReference(
                reference="00000000-0000-4000-8000-000000000001", revision=1
            ),
            party_address=VaultReference(
                reference="00000000-0000-4000-8000-000000000002", revision=1
            ),
        )

    async def test_preparatory_findings_expire_with_their_case(self) -> None:
        from galadril_plugins.contentieux_administratif.litigation.inquiry import (
            Inquiry,
        )
        from galadril_plugins.contentieux_administratif.litigation.research_graph import (
            record_inquiry,
        )

        ids = iter(range(100, 300))
        active = peak = 0

        class Writer:
            def __init__(self) -> None:
                self.saved: list[Instance] = []

            def branch(self) -> "Writer":
                return Writer()

            async def entity(
                self,
                symbol: str,
                *,
                documents: tuple[str, ...] = (),
                **fields: JsonValue,
            ) -> Instance:
                nonlocal active, peak
                active += 1
                peak = max(active, peak)
                try:
                    await asyncio.sleep(
                        0.005 if fields.get("grounds") == "venue" else 0
                    )
                finally:
                    active -= 1
                row = record(next(ids), symbol)
                row = row.model_copy(
                    update={
                        "body": InstanceBody(fields=fields, documents=documents)
                    }
                )
                self.saved.append(row)
                return row

            async def link(
                self, symbol: str, **roles: Instance | tuple[Instance, ...]
            ) -> None:
                self.saved.append(
                    record(
                        next(ids),
                        symbol,
                        {
                            key: tuple(
                                item.instance_id
                                for item in (
                                    value
                                    if isinstance(value, tuple)
                                    else (value,)
                                )
                            )
                            for key, value in roles.items()
                        },
                    )
                )

        inquiry = Inquiry.model_validate(
            {
                "issues": [
                    dict(
                        topic=topic,
                        rule="Condition de renouvellement",
                        conditions="Durée du stage",
                        on=date(2025, 1, 1),
                        support=["D01"],
                        against=["D02"],
                        objection="Interruption",
                        gap="Une attestation manque",
                        authorities=[],
                    )
                    for topic in ("venue", "admissibility", "power", "merits")
                ],
                "versions": [],
            }
        )
        case = await self.store.get(uid(1))
        for aliases, reason in (
            ({"D01": "a" * 32}, "missing_original"),
            ({"D01": "a" * 32, "D02": "a" * 32}, "ambiguous_original"),
            ({"D01": "a" * 32, "D02": "b" * 32}, "stale_scope"),
        ):
            writer = Writer()
            if reason == "stale_scope":
                writer.saved.append(case)
            before = tuple(writer.saved)
            with self.assertRaisesRegex(ValueError, reason):
                await record_inquiry(
                    writer,
                    case=case,
                    proceeding=await self.store.get(uid(2)),
                    claimant=await self.store.get(uid(5)),
                    aliases=aliases,
                    inquiry=inquiry,
                    observed=inquiry.evidence(),
                    consulted={},
                    day=date(2025, 1, 2),
                )
            self.assertEqual(tuple(writer.saved), before)
        from datetime import UTC, datetime

        from galadril_plugins.contentieux_administratif.litigation.research_graph import (
            assessment_scope,
        )
        from galadril_plugins.contentieux_administratif.research.applicability import (
            Assessment,
            Check,
        )

        cutoff = datetime(2025, 1, 2, tzinfo=UTC)
        owner = assessment_scope(
            case,
            await self.store.get(uid(2)),
            await self.store.get(uid(5)),
            cutoff,
        )
        audit = Assessment(
            identifier="LEGIARTI000000000321",
            scope=owner,
            passage="b" * 64,
            question=1,
            proposition=inquiry.issues[0].rule,
            on=inquiry.issues[0].on,
            start=date(2020, 1, 1),
            published=None,
            open_end=True,
            available_at=cutoff,
            access_proof="d" * 64,
            checked_at=datetime(2026, 1, 1, tzinfo=UTC),
            reason="Source consultée",
            impact="secret temporel",
            checks=(
                Check(
                    kind="chronology",
                    identifier="LEGIARTI000000000321",
                    outcome="matched",
                    digest="b" * 64,
                ),
            ),
            uncertainty="none",
            indispensable=True,
        )
        for replacement in (
            {"scope": "c" * 64},
            {"available_at": None},
            {"proposition": "Autre question"},
        ):
            rejected = Writer()
            with self.assertRaisesRegex(ValueError, "invalid_receipt"):
                await record_inquiry(
                    rejected,
                    case=case,
                    proceeding=await self.store.get(uid(2)),
                    claimant=await self.store.get(uid(5)),
                    aliases={"D01": "a" * 32, "D02": "b" * 32},
                    inquiry=inquiry,
                    observed=inquiry.evidence(),
                    consulted={},
                    day=cutoff.date(),
                    cutoff=cutoff,
                    assessments=(audit.model_copy(update=replacement),),
                )
            self.assertFalse(rejected.saved)
        writer = Writer()
        graph = await record_inquiry(
            writer,
            cutoff=cutoff,
            assessments=(audit,),
            case=case,
            proceeding=await self.store.get(uid(2)),
            claimant=await self.store.get(uid(5)),
            aliases={"D01": "a" * 32, "D02": "b" * 32},
            inquiry=inquiry,
            observed=inquiry.evidence(),
            consulted={},
            day=date(2025, 1, 2),
        )
        self.store.rows.update({row.instance_id: row for row in graph.records})
        self.assertEqual(peak, 4)
        self.assertEqual(active, 0)
        self.assertEqual(graph.records, tuple(writer.saved))
        self.assertEqual(
            [q.topic for q in graph.questions],
            [issue.topic for issue in inquiry.issues],
        )
        for question in graph.questions:
            own = [
                r.body.fields["grounds"]
                for r in question.participants
                if r.definition.symbol == "Position"
            ]
            self.assertEqual(own, [question.topic])
        self.assertFalse(graph.labels)
        assessments = [
            row
            for row in graph.records
            if row.definition.symbol == "FactAssessment"
        ]
        self.assertEqual(len(assessments), 12)
        self.assertEqual(assessments[1].body.documents, ("b" * 32,))
        await graph.recheck(self.store)
        self.assertEqual(len(graph.questions), 4)
        self.assertNotIn("Une attestation manque", repr(graph.questions))
        note = await graph.recall(self.store, "q1")
        self.assertIn("priority_review", json.dumps(note))
        self.assertNotIn("secret temporel", json.dumps(note))
        private = [
            row
            for row in graph.records
            if row.definition.symbol == "ResearchNote"
        ]
        self.assertEqual(len(private), 1)
        self.assertIn(
            "secret temporel", str(private[0].body.fields["hypothesis"])
        )
        self.assertIn("publication", str(private[0].body.fields["analysis"]))
        self.assertEqual(note["authorities"], [])
        self.assertEqual(note["support"], ["D01"])
        self.assertEqual(note["against"], ["D02"])
        self.assertEqual(note["gap"], "Une attestation manque")
        self.assertNotIn("a" * 32, json.dumps(note))
        self.assertNotIn("Secret title", json.dumps(note))
        self.assertNotIn("merits", json.dumps(note))

        class Meter:
            def __init__(self, source: Records) -> None:
                self.source = source
                self.reads: list[str] = []

            async def get(self, identifier: str, /) -> Instance:
                self.reads.append(identifier)
                return await self.source.get(identifier)

        meter = Meter(self.store)
        first, second, third, fourth = graph.questions
        shared = first.participants[-1]
        pair = replace(
            graph,
            questions=(
                first,
                replace(second, participants=(*second.participants, shared)),
                third,
                fourth,
            ),
        )
        expected = {"q1": note, "q2": await graph.recall(self.store, "q2")}
        for keys in permutations(expected):
            meter.reads.clear()
            reports = await pair.recall_many(meter, keys)
            self.assertEqual(reports, tuple(expected[key] for key in keys))
            self.assertEqual(meter.reads.count(shared.instance_id), 1)
            self.assertEqual(
                set(meter.reads),
                {
                    row.instance_id
                    for row in (
                        *graph.anchors,
                        *first.participants,
                        *second.participants,
                    )
                },
            )

        class ChangedDuringRead(Meter):
            async def get(self, identifier: str, /) -> Instance:
                if identifier == shared.instance_id:
                    self.source.rows[case.instance_id] = case.model_copy(
                        update={"revision": 2}
                    )
                return await super().get(identifier)

        with self.assertRaises(ValueError):
            await pair.recall_many(ChangedDuringRead(self.store), ("q1", "q2"))
        self.store.rows[case.instance_id] = case
        for invalid in ((), ("q1", "q1"), ("q1", "unknown")):
            with self.assertRaises(ValueError):
                await pair.recall_many(meter, invalid)
        conflicting = replace(
            pair,
            questions=(
                first,
                replace(
                    second,
                    participants=(
                        *second.participants,
                        shared.model_copy(update={"revision": 2}),
                    ),
                ),
            ),
        )
        with self.assertRaises(ValueError):
            await conflicting.recall_many(meter, ("q1", "q2"))
        self.store.revoked.add("b" * 32)
        with self.assertRaises(PermissionError):
            await pair.recall_many(meter, ("q1", "q2"))
        self.store.revoked.clear()
        with self.assertRaises(ValueError):
            await graph.recall(self.store, "absent")
        self.store.revoked.add("b" * 32)
        with self.assertRaises(PermissionError):
            await graph.recall(self.store, "q1")
        self.store.revoked.clear()
        self.store.rows[uid(1)] = case.model_copy(update={"revision": 2})
        with self.assertRaises(ValueError):
            await graph.recheck(self.store)

    async def test_ordered_operations_join_siblings_after_denial(self) -> None:
        from galadril_plugins.contentieux_administratif.litigation.reads import (
            ordered_map,
        )

        started: list[int] = []
        ended: list[int] = []

        async def submit(n: int) -> int:
            started.append(n)
            try:
                await asyncio.sleep(0)
                if n == 2:
                    raise PermissionError
                await asyncio.Event().wait()
                return n
            finally:
                ended.append(n)

        with self.assertRaises(PermissionError):
            await ordered_map(tuple(range(12)), submit)
        self.assertEqual(started, list(range(4)))
        self.assertCountEqual(ended, started)

    async def test_knowledge_graph_rechecks_every_evidence_endpoint(
        self,
    ) -> None:
        from galadril_plugins.contentieux_administratif.litigation.research_graph import (
            WorkingRecord,
        )

        exhibit = await self.store.get(uid(11))
        authority = await self.store.get(uid(14))
        graph = WorkingRecord(
            (authority, exhibit),
            {},
            {},
            {},
            (
                await self.store.get(uid(1)),
                await self.store.get(uid(2)),
                await self.store.get(uid(5)),
            ),
        )
        await graph.recheck(self.store)
        self.store.revoked.update(exhibit.body.documents)
        with self.assertRaises(PermissionError):
            await graph.recheck(self.store)
        self.store.revoked.clear()
        self.store.rows[uid(14)] = authority.model_copy(update={"revision": 2})
        with self.assertRaises(ValueError):
            await graph.recheck(self.store)

    async def test_linked_inventory_requires_explicit_reviewed_production(
        self,
    ) -> None:
        from datetime import UTC, datetime

        from galadril_plugins.law.links import ExhibitReference, ProceedingLink

        now = datetime(2026, 1, 7, tzinfo=UTC)
        other = record(41, "Proceeding", number="2026-2")
        case = record(42, "Case", title="Other docket")
        original = record(
            43,
            "Exhibit",
            number="B3",
            title="Tableau statistique",
            author="Service",
            document_date="2026-01-05",
            page_count="7",
            fingerprint="a" * 64,
            restrictions="private",
        )
        link = ProceedingLink(
            source=uid(2),
            target=uid(41),
            kind="evidentiary_dependency",
            origin="manual",
            reason="manual_review",
            author="owner",
            position=uid(13),
            certainty="high",
            recorded_at=now,
        ).review("confirmed", "owner", now)
        ref = ExhibitReference(
            source=uid(2),
            target=uid(41),
            link=uid(44),
            source_exhibit=uid(43),
            document_id=original.body.documents[0],
            fingerprint="a" * 64,
            source_revision="1",
            author="Service",
            document_date="2026-01-05",
            page_start=1,
            page_end=4,
            source_communication="unknown",
            restrictions="private",
            selected_at=now,
            selected_by="owner",
        )
        for row in (
            other,
            case,
            original,
            record(44, "ProceedingLink").model_copy(
                update={"body": link.body()}
            ),
            record(45, "ExhibitReference").model_copy(
                update={"body": ref.body()}
            ),
            edge(46, "CaseExhibits", source=42, proceeding=41, target=43),
            edge(47, "CaseProceedings", source=42, target=41),
        ):
            self.store.rows[row.instance_id] = row
        plan = self.selection.model_copy(
            update={"linked_productions": (uid(45),)}
        )
        with self.assertRaises(ValueError):
            await prepare_pleading(self.store, plan)
        produced = ref.produce(
            "owner", now, "4", "receipt", frozenset({"1", "2", "3"})
        )
        self.store.rows[uid(45)] = record(45, "ExhibitReference").model_copy(
            update={"body": produced.body()}
        )
        previous = await prepare_pleading(self.store, self.selection)
        self.assertNotIn("Tableau", previous.variables["exhibits"])
        preview = await prepare_pleading(self.store, plan)
        self.assertIn(
            "4|2026-01-07. Tableau statistique", preview.variables["exhibits"]
        )
        self.assertNotIn("B3", preview.variables["exhibits"])
        self.assertTrue(
            {uid(x) for x in (41, 43, 44, 45, 46)}
            <= {p.instance_id for p in preview.sources}
        )
        self.assertEqual(self.store.rows[uid(43)], original)
        self.store.revoked.add(original.body.documents[0])
        with self.assertRaises(PermissionError):
            await prepare_pleading(self.store, plan)

    async def test_only_approved_public_draft_or_local_copy_can_be_printed(
        self,
    ) -> None:
        from datetime import UTC, datetime

        from galadril_plugins.contentieux_administratif.pleadings.linked import (
            Appendix,
        )
        from galadril_plugins.law.proceedings import WorkDocument

        at = datetime(2026, 1, 7, tzinfo=UTC)
        work = WorkDocument(
            proceeding=uid(2),
            party=uid(5),
            document_id="d" * 32,
            fingerprint="a" * 64,
            title="Private assessment",
            purpose="adverse",
            registered_at=at,
            registered_by="owner",
        )
        selected = work.consult("owner", at).select(
            "owner", at, "private reason"
        )
        appendix = Appendix(
            record=uid(41), revision=1, title="Tableau statistique"
        )
        plan = self.selection.model_copy(update={"appendices": (appendix,)})
        self.store.rows[uid(41)] = record(41, "WorkDocument").model_copy(
            update={"body": selected.body()}
        )
        with self.assertRaises(ValueError):
            await prepare_pleading(self.store, plan)
        draft = selected.draft("owner", at, "4", frozenset({"1", "2", "3"}))
        self.store.rows[uid(41)] = record(41, "WorkDocument").model_copy(
            update={"body": draft.body()}
        )
        self.assertNotIn(
            "Tableau",
            (await prepare_pleading(self.store, self.selection)).variables[
                "exhibits"
            ],
        )
        preview = await prepare_pleading(self.store, plan)
        self.assertIn("4. Tableau statistique", preview.variables["exhibits"])
        self.assertNotIn("Private assessment", str(preview.variables))
        self.assertNotIn("private reason", str(preview.variables))
        produced = draft.produce(
            "owner", at, "test-only", uid(42), "e" * 32, "Tableau statistique"
        )
        self.store.rows[uid(42)] = record(42, "Exhibit").model_copy(
            update={"body": produced.copy_body()}
        )
        self.store.revoked.add(work.document_id)
        with self.assertRaises(PermissionError):
            await prepare_pleading(self.store, plan)
        retained = self.selection.model_copy(
            update={"appendices": (Appendix(record=uid(42), revision=1),)}
        )
        rendered = await prepare_pleading(self.store, retained)
        self.assertIn(
            "4|2026-01-07. Tableau statistique", rendered.variables["exhibits"]
        )
        self.assertNotIn(uid(41), {s.instance_id for s in rendered.sources})

    async def test_authorized_joinder_is_paired_and_private(self) -> None:
        from datetime import UTC, datetime

        from galadril_plugins.contentieux_administratif.pleadings.joinder import (
            JoinderRequest,
        )
        from galadril_plugins.law.links import ProceedingLink
        from galadril_plugins.law.proceedings import JoinderReview

        now = datetime(2026, 1, 7, tzinfo=UTC)
        link = ProceedingLink(
            source=uid(2),
            target=uid(41),
            kind="connected_to",
            origin="manual",
            reason="manual_review",
            author="owner",
            certainty="high",
            recorded_at=now,
        ).review("confirmed", "owner", now)
        review = JoinderReview(
            source=uid(2),
            target=uid(41),
            link=uid(44),
            actor="owner",
            recorded_at=now,
            rationale="Private tactics",
            same_case=True,
            same_parties=True,
            same_capacities=True,
            jurisdiction=True,
            procedures=True,
            stages=True,
            common_subject=True,
            common_issues=True,
            proper_administration=True,
            strategy=True,
            client_interest=True,
            deadlines=True,
            urgency=True,
        )
        for row in (
            record(
                2,
                "Proceeding",
                number="260001",
                procedure="exces_pouvoir",
                status="pending",
            ),
            record(
                41,
                "Proceeding",
                number="260002",
                status="pending",
                procedure="exces_pouvoir",
            ),
            edge(42, "CaseProceedings", source=1, target=41),
            edge(43, "ProceedingCourt", source=41, target=4),
            record(44, "ProceedingLink").model_copy(
                update={"body": link.body()}
            ),
            record(45, "JoinderReview").model_copy(
                update={"body": review.body()}
            ),
            edge(46, "ProceedingClaimants", source=41, target=(5, 15)),
            edge(47, "ProceedingDefendants", source=41, target=6),
            edge(48, "Appearance", proceeding=41, participant=5, capacity=7),
            edge(49, "Appearance", proceeding=41, participant=6, capacity=8),
            edge(50, "Appearance", proceeding=41, participant=15, capacity=16),
        ):
            self.store.rows[row.instance_id] = row
        request = JoinderRequest(
            review=uid(45),
            revision=1,
            authorization="owner-authorization",
            common_issue=(
                "Les deux recours portent sur des délibérations adoptées au cours de la même séance. "
                "Pour chacune, il faut déterminer si le président a signé le texte effectivement "
                "soumis au vote ou s’il en a modifié la portée."
            ),
            explanation=(
                "La réponse suppose de rapprocher les deux actes des mentions du même procès-verbal. "
                "Un examen commun permettrait de reconstituer une seule fois le déroulement de la séance "
                "et de distinguer, pour chaque texte, ce qui a été voté de ce qui a été signé. "
                "Chacun des recours conserverait ainsi son objet propre."
            ),
        )
        selection = self.selection.model_copy(update={"joinder": request})
        with self.assertRaises(ValueError):
            await prepare_pleading(self.store, selection)
        recommended = review.review(
            "recommended", "owner", now, "Private tactics"
        )
        self.store.rows[uid(45)] = record(45, "JoinderReview").model_copy(
            update={"body": recommended.body()}
        )
        draft = await prepare_pleading(self.store, selection)
        self.assertTrue(draft.variables["body"].startswith("[jonction]"))
        discussion = draft.variables["body"]
        self.assertIn(
            "||Q|dans l’intérêt d’une bonne administration de la justice||",
            discussion,
        )
        self.assertIn(
            f"{request.common_issue}\n\n{request.explanation}", discussion
        )
        self.assertNotIn("sans en retarder", discussion)
        for issue in (
            "",
            request.explanation,
            "Private tactics",
            r"\input{file}",
        ):
            with self.subTest(issue=issue), self.assertRaises(ValueError):
                invalid = request.model_copy(update={"common_issue": issue})
                await prepare_pleading(
                    self.store,
                    selection.model_copy(update={"joinder": invalid}),
                )
        self.assertIn("CETATEXT000031360879", draft.variables["body"])
        self.assertIn("Joindre les instances", draft.variables["relief"])
        self.assertNotIn("Private tactics", str(draft.variables))
        self.assertNotIn("owner-authorization", str(draft.variables))
        prior = await prepare_pleading(self.store, self.selection)
        self.assertNotIn("[jonction]", prior.variables["body"])
        self.store.rows[uid(47)] = edge(
            47, "ProceedingDefendants", source=41, target=5
        )
        with self.assertRaises(ValueError):
            await prepare_pleading(self.store, selection)

    async def test_signing_city_is_explicit_and_optional(self) -> None:
        draft = await prepare_pleading(self.store, self.selection)
        self.assertEqual(draft.variables["signature_city"], "")
        fields = self.selection.model_dump()
        fields["signature_city"] = "La Roche-sur-Yon"
        selected = Selection.model_validate(fields)
        located = await prepare_pleading(self.store, selected)
        self.assertEqual(
            located.variables["signature_city"], "La Roche-sur-Yon"
        )
        self.assertEqual(located.sources, draft.sources)
        for invalid in ("  ", "Nantes\nBrest", "x" * 129, r"\input{file}"):
            with self.assertRaises(ValueError):
                Selection.model_validate({**fields, "signature_city": invalid})

    async def test_brief_number_is_independent_of_filing_revision(self) -> None:
        for number in (None, "1", "4", "9999"):
            self.store.rows[uid(3)] = record(
                3,
                "Filing",
                title="Complément",
                kind="complementaire",
                revision_number="17",
                brief_number=number,
                body="Motifs",
            )
            draft = await prepare_pleading(self.store, self.selection)
            self.assertEqual(draft.variables["brief_number"], number or "")
            self.assertEqual(draft.variables["nature"], "memoire")
            self.assertEqual(draft.variables["brief"], "complementaire")
            self.assertNotIn("Never disclose", str(draft.variables))

    async def test_invalid_or_inapplicable_numbers_are_rejected(self) -> None:
        for kind, number in (
            ("requete", "1"),
            ("note_delibere", "1"),
            ("replique", "0"),
            ("replique", "004"),
            ("replique", "10000"),
            ("replique", 1),
            ("replique", "٣"),
            ("replique", r"\input{private}"),
        ):
            self.store.rows[uid(3)] = record(
                3,
                "Filing",
                title="Demande",
                kind=kind,
                revision_number="2",
                brief_number=number,
                body="Motifs",
            )
            with (
                self.subTest(kind=kind, number=number),
                self.assertRaises(ValueError) as failure,
            ):
                await prepare_pleading(self.store, self.selection)
            self.assertNotIn("private", str(failure.exception))

    async def test_distinct_summary_proceedings_and_post_hearing_note(
        self,
    ) -> None:
        self.store.rows[uid(3)] = record(
            3,
            "Filing",
            title="Observations",
            kind="note_delibere",
            revision_number="3",
            body="Éléments complémentaires",
        )
        for procedure in ("constat", "expertise", "provision"):
            self.store.rows[uid(2)] = record(
                2, "Proceeding", procedure=f"refere_{procedure}"
            )
            draft = await prepare_pleading(self.store, self.selection)
            self.assertEqual(draft.variables["nature"], "note-delibere")
            self.assertEqual(draft.variables["brief"], "")
            self.assertEqual(draft.variables["brief_number"], "")
            self.assertEqual(draft.variables["number"], "")
            self.assertEqual(draft.variables["procedure"], procedure)

    async def test_note_permits_observations_without_new_relief(self) -> None:
        del self.store.rows[uid(29)]
        for kind in ("requete", "complementaire"):
            self.store.rows[uid(3)] = record(
                3,
                "Filing",
                title="Motifs",
                kind=kind,
                revision_number="2",
                body="Observations.",
            )
            with self.assertRaisesRegex(ValueError, "Missing author relief"):
                await prepare_pleading(self.store, self.selection)
        self.store.rows[uid(3)] = record(
            3,
            "Filing",
            title="Motifs",
            kind="note_delibere",
            revision_number="2",
            body="Observations.",
        )
        draft = await prepare_pleading(self.store, self.selection)
        self.assertEqual(draft.variables["relief"], "")
        self.assertEqual(draft.variables["references"], "")
        self.assertEqual(draft.variables["body"], "Observations.")
        self.store.rows[uid(29)] = edge(
            29,
            "CasePositions",
            source=1,
            proceeding=2,
            filing=3,
            party=5,
            target=13,
        )
        with self.assertRaisesRegex(ValueError, "Review updated"):
            await reviewed_pleading(self.store, draft, self.bindings)
        updated = await prepare_pleading(self.store, self.selection)
        self.assertEqual(updated.variables["relief"], "Annuler l’arrêté.")

    async def test_production_date_is_explicit_scoped_and_rechecked(
        self,
    ) -> None:
        for index in (10, 11):
            self.store.rows[uid(index)] = record(
                index,
                "Exhibit",
                number=str(index - 9),
                produced_on="2026-01-08",
                title=f"Annexe {index}",
            )
        draft = await prepare_pleading(self.store, self.selection)
        self.assertEqual(
            draft.variables["exhibits"],
            "1|2026-01-08. Annexe 10\n\n2|2026-01-08. Annexe 11\n\n3. Courrier",
        )
        self.store.rows[uid(10)] = record(
            10,
            "Exhibit",
            number="1",
            produced_on="2026-01-07",
            title="Annexe 10",
        )
        with self.assertRaisesRegex(ValueError, "Review updated"):
            await reviewed_pleading(self.store, draft, self.bindings)
        for invalid in (
            "2026-02-29",
            "20260108",
            "2026-01-11",
            "private",
            "2026-01-01. Secret",
        ):
            self.store.rows[uid(10)] = record(
                10,
                "Exhibit",
                number="1",
                produced_on=invalid,
                title="Annexe",
            )
            with (
                self.subTest(invalid=invalid),
                self.assertRaises(ValueError) as failure,
            ):
                await prepare_pleading(self.store, self.selection)
            self.assertNotIn(invalid, str(failure.exception))

    async def test_filing_purpose_is_not_the_proceeding_or_brief_type(
        self,
    ) -> None:
        for kind, purpose in (
            ("replique", "Observations sur les nouvelles pièces"),
            ("complementaire", "Production du procès-verbal"),
            ("observations", "Observations sur la mesure d’instruction"),
        ):
            self.store.rows[uid(3)] = record(
                3,
                "Filing",
                title=purpose,
                kind=kind,
                revision_number="1",
                body="Débat.",
            )
            draft = await prepare_pleading(self.store, self.selection)
            self.assertEqual(draft.variables["subject"], purpose)
            self.assertEqual(draft.variables["brief"], kind)
            self.assertEqual(
                draft.variables["contested"], "Arrêté fictif du 3 janvier 2026"
            )
            self.assertEqual(
                draft.variables["document_date"], "10 janvier 2026"
            )
            self.assertNotIn("opponents.postal_address", draft.review_issues)
            self.assertNotIn("coparties.postal_address", draft.review_issues)
            self.store.rows[uid(6)] = record(
                6,
                "Party",
                name="Commune fictive",
                public_postal_address="1 rue du Test",
            )
            later = await prepare_pleading(self.store, self.selection)
            self.assertNotIn("1 rue du Test", later.variables["opponents"])

    async def test_ordered_instruction_requests_are_not_public_strategy(
        self,
    ) -> None:
        from galadril_plugins.contentieux_administratif.litigation.incidents import (
            InstructionPlan,
        )
        from galadril_plugins.contentieux_administratif.pleadings import (
            Dossier,
            Submission,
            record_draft,
        )
        from galadril_plugins.law.strategy import Assessment, SelectionReview
        from galadril_plugins.law.writing import Ground, Passage

        plan = InstructionPlan(
            measures=("formal_notice", "production"),
            reason="Stratégie confidentielle",
            checks="Revoir le dernier avis",
        )
        review = SelectionReview(
            assessments=(
                Assessment(
                    key="retard",
                    change="initial",
                    use="support",
                    reason="Contrôle interne",
                    ground=Ground(
                        heading="Analyse du retard",
                        paragraphs=(
                            Passage(text="Le délai imparti paraît expiré."),
                            Passage(text="Une prorogation reste possible."),
                        ),
                    ),
                ),
            )
        )
        submission = Submission(
            advice=advice("retard"),
            kind="demande_instruction",
            subject="Communication du registre et calendrier",
            review=review,
        )
        writer = MemoryWriter(self.store)
        requests = (
            "Je sollicite une mise en demeure.",
            "Je sollicite également la production du registre.",
        )
        dossier = Dossier(
            case=self.store.rows[uid(1)],
            proceeding=self.store.rows[uid(2)],
            author=self.store.rows[uid(5)],
            requests=requests,
            approved_support=frozenset({"retard"}),
            instruction=plan,
        )
        for invalid in (
            replace(dossier, requests=()),
            replace(dossier, requests=requests[:1]),
            replace(dossier, instruction=None),
        ):
            with self.assertRaises(ValueError):
                await record_draft(writer, submission, invalid, served={})
        self.assertEqual(writer.sequence, 100)
        row = await record_draft(writer, submission, dossier, served={})
        result = await prepare_pleading(
            self.store,
            self.selection.model_copy(update={"filing_id": row.instance_id}),
        )
        self.assertEqual(result.variables["nature"], "demande-instruction")
        self.assertEqual(result.variables["relief"], "\n\n".join(requests))
        self.assertEqual(
            result.variables["body"],
            "Le délai imparti paraît expiré.\n\nUne prorogation reste possible.",
        )
        self.assertNotIn(plan.reason, str(result.variables))
        self.assertTrue(
            any(
                plan.reason in str(r.body.fields)
                for r in self.store.rows.values()
            )
        )
        self.assertNotIn("Analyse du retard", result.variables["body"])
        self.assertEqual(
            row.body.fields["requested_measures"], list(plan.measures)
        )
        for changed in (
            [],
            ["production"],
            ["production", "production"],
            ["production", "unknown"],
        ):
            self.store.rows[row.instance_id].body.fields[
                "requested_measures"
            ] = list(changed)
            with self.assertRaises(ValueError):
                await prepare_pleading(
                    self.store,
                    self.selection.model_copy(
                        update={"filing_id": row.instance_id}
                    ),
                )

    async def test_unconsulted_page_refused_before_any_gol_write(self) -> None:
        from galadril_plugins.contentieux_administratif.pleadings import (
            Dossier,
            Submission,
            record_draft,
        )
        from galadril_plugins.law.strategy import Assessment, SelectionReview
        from galadril_plugins.law.writing import Ground, Page, Passage

        claimed = Page(exhibit=uid(10), page=2)
        paragraph = Passage(
            text="Le service précise les horaires [p1].", pages=(claimed,)
        )
        request = Assessment(
            key="point",
            change="initial",
            use="support",
            reason="Utile",
            ground=Ground(heading="Horaires", paragraphs=(paragraph,)),
        )
        submission = Submission(
            advice=advice("point"),
            kind="requete",
            subject="Annulation du refus",
            review=SelectionReview(assessments=(request,)),
        )
        writer = MemoryWriter(self.store)
        dossier = Dossier(
            case=self.store.rows[uid(1)],
            proceeding=self.store.rows[uid(2)],
            author=self.store.rows[uid(5)],
            requests=("d’annuler le refus.",),
            exhibits=(self.store.rows[uid(10)],),
            approved_support=frozenset({"point"}),
        )
        with self.assertRaisesRegex(ValueError, "Unconsulted"):
            await record_draft(writer, submission, dossier, served={})
        self.assertEqual(writer.sequence, 100)
        with self.assertRaises(ValueError):
            Submission.model_validate(
                {
                    **submission.model_dump(),
                    "consulted_pages": frozenset({claimed}),
                }
            )
        approved = replace(dossier, consulted_pages=frozenset({claimed}))
        row = await record_draft(writer, submission, approved, served={})
        self.assertEqual(row.definition.symbol, "Filing")

    async def test_owner_records_the_audit_outside_the_published_scope(
        self,
    ) -> None:
        from galadril_plugins.contentieux_administratif.pleadings import (
            Dossier,
            Submission,
            record_draft,
        )
        from galadril_plugins.law.strategy import Assessment, SelectionReview
        from galadril_plugins.law.writing import Ground, Passage

        proposal = Submission(
            advice=advice("risk"),
            kind="replique",
            subject="Observations sur la réponse du service",
            review=SelectionReview(
                assessments=(
                    Assessment(
                        key="risk",
                        change="initial",
                        use="internal",
                        reason="Audit privé.",
                        alternative="Étudier un accord.",
                    ),
                    Assessment(
                        key="support",
                        change="initial",
                        use="support",
                        reason="Intérêt du client.",
                        ground=Ground(
                            heading="Sur la réponse",
                            paragraphs=(
                                Passage(text="Le service reconnaît la remise."),
                                Passage(text="Reste à en établir la date."),
                            ),
                        ),
                    ),
                )
            ),
        )
        with self.assertRaises(ValueError):
            Submission(
                kind="replique",
                subject="Réplique – conclusions",
                advice=proposal.advice,
                review=proposal.review,
            )
        from galadril_plugins.contentieux_administratif.pleadings import (
            AdviceBindings,
            advice_request,
        )

        for bad in (advice("support"), advice("nonexistent")):
            with self.assertRaises(ValueError):
                Submission.model_validate(
                    {**proposal.model_dump(), "advice": bad}
                )
        with self.assertRaises(ValueError):
            Submission.model_validate(proposal.model_dump(exclude={"advice"}))
        note = proposal.review.confidential_note()
        self.assertIn("Audit privé.", note)
        self.assertIn("Étudier un accord.", note)
        with self.assertRaises(ValueError):
            proposal.advice.check_public(
                "Texte public. Réserve strictement interne."
            )
        writer = MemoryWriter(self.store)
        dossier = Dossier(
            case=self.store.rows[uid(1)],
            proceeding=self.store.rows[uid(2)],
            author=self.store.rows[uid(5)],
            requests=("d’annuler le refus.", "d’ordonner un réexamen."),
            approved_support=frozenset({"support"}),
        )
        for bad in (
            replace(dossier, unresolved=frozenset({"support"})),
            replace(dossier, requests=()),
            replace(dossier, approved_support=frozenset()),
            replace(
                dossier,
                author=dossier.author.model_copy(update={"tenant_id": "other"}),
            ),
        ):
            with self.assertRaises(ValueError):
                await record_draft(writer, proposal, bad, served={})
            self.assertEqual(writer.sequence, 100)
        row = await record_draft(
            writer,
            Submission.model_validate_json(proposal.model_dump_json()),
            dossier,
            served={},
        )
        selected = self.selection.model_copy(
            update={"filing_id": row.instance_id}
        )
        draft = await prepare_pleading(self.store, selected)
        self.assertIn("Audit privé", str(self.store.rows[uid(100)].body.fields))
        self.assertIn(note, self.store.rows[uid(102)].body.fields.values())
        self.assertNotIn("Audit privé", str(draft.variables))
        self.assertNotIn("CONFIDENTIEL", str(draft.variables))
        self.assertNotIn("Étudier", str(row.body.fields))
        self.assertEqual(draft.variables["subject"], proposal.subject)
        self.assertIn("remise.\n\nReste", draft.variables["body"])
        self.assertEqual(
            draft.variables["relief"], "\n\n".join(dossier.requests)
        )
        self.assertEqual(draft, await prepare_pleading(self.store, selected))
        self.assertNotIn("Réserve strictement interne", str(draft.variables))
        position = self.store.rows[uid(103)]
        binding = AdviceBindings(
            activation_revision=self.bindings.activation_revision,
            template_id=self.bindings.template_id,
            template_version=self.bindings.template_version,
            tenant_name=self.bindings.party_name,
        )

        async def letter(tenant: str) -> dict[str, JsonValue]:
            return await advice_request(
                self.store,
                binding,
                tenant_id=tenant,
                case_id=uid(1),
                proceeding_id=uid(2),
                party_id=uid(5),
                position_id=position.instance_id,
            )

        payload = await letter("test")
        doc = payload["document"]
        assert isinstance(doc, dict)
        self.assertEqual(
            doc["variables"],
            {
                "advice_subject": proposal.advice.subject,
                "advice_body": "Réserve strictement interne.",
                "recommendation": proposal.advice.recommendation,
            },
        )
        self.assertIn("tenant_name", str(doc["bindings"]))
        self.assertNotIn("party_address", str(doc["bindings"]))
        self.assertNotIn("Audit privé", str(doc))
        with self.assertRaises(ValueError):
            await letter("other")
        self.store.revoked.add("revoked")
        self.store.rows[uid(103)] = position.model_copy(
            update={
                "body": position.body.model_copy(
                    update={"documents": ("revoked",)}
                )
            }
        )
        with self.assertRaises(PermissionError):
            await letter("test")
        self.store.rows[uid(103)] = position
        for label in (
            "Réplique",
            "Mémoire en réplique",
            "Mémoire en réplique — Dossier",
            "Duplique — travaux",
            "REPLIQUE – Observations sur les travaux",
            "Mémoire n° 2 : réponse",
            "Annulation de l’arrêté fictif du 3 janvier 2026",
            "Secret title",
        ):
            bad_title = row.model_copy(
                update={
                    "body": InstanceBody(
                        fields={**row.body.fields, "title": label}
                    )
                }
            )
            self.store.rows[row.instance_id] = bad_title
            preview = await prepare_pleading(self.store, selected)
            self.assertIn("filing.specific_purpose", preview.review_issues)
            self.assertNotEqual(preview.variables["subject"], label)

    async def test_public_tribunal_reference_survives_reload(self) -> None:
        from galadril_plugins.law.writing import FilingText, Ground, Passage

        key = "TA75-DTA-2300123-20230418"
        label = "TA Paris, 18 avril 2023, n° 2300123"
        self.store.rows[uid(14)] = record(
            14,
            "ResearchNote",
            question="Q",
            analysis="Secret",
            source_kind="case_law",
            source_id=key,
            source_version="2023-04-18 | " + label,
            applicable_on="2026-01-03",
            verified_on="2026-01-07",
        )
        prose = FilingText(
            grounds=(
                Ground(
                    heading="Portée",
                    paragraphs=(
                        Passage(
                            text="Selon [i1], la condition est remplie.",
                            authorities=(key,),
                        ),
                    ),
                ),
            )
        )
        self.store.rows[uid(3)] = record(
            3,
            "Filing",
            title="Observations après expertise",
            kind="replique",
            revision_number="1",
            body=prose.encode(),
        )
        draft = await prepare_pleading(self.store, self.selection)
        self.assertIn(
            f"Selon ||A|{key}|{label}||, la condition", draft.variables["body"]
        )
        self.assertEqual(
            draft, await prepare_pleading(self.store, self.selection)
        )
        self.assertNotIn("Secret", str(draft.variables))

    async def test_public_paragraphs_and_source_pins_survive_reload(
        self,
    ) -> None:
        from galadril_plugins.law.writing import (
            FilingText,
            Ground,
            Narrative,
            Page,
            Passage,
        )

        event = record(
            40,
            "TimelineEntry",
            kind="notification",
            occurred_on="2026-01-03",
            description="Chronologie privée.",
        )
        self.store.rows[uid(40)] = event.model_copy(
            update={
                "body": event.body.model_copy(
                    update={
                        "documents": self.store.rows[uid(10)].body.documents
                    }
                )
            }
        )
        self.store.rows[uid(41)] = edge(
            41, "CaseTimeline", source=1, proceeding=2, filing=3, target=40
        )
        note = record(
            14,
            "ResearchNote",
            question="Q",
            analysis="Secret",
            source_kind="case_law",
            source_id="CETATEXT000000000123",
            source_version="2018-03-01 | CE, Sect., 1er mars 2018, Exemple, n° 123",
            applicable_on="2026-01-03",
            verified_on="2026-01-07",
        )
        self.store.rows[uid(14)] = note
        self.store.rows[uid(32)] = edge(
            32, "AuthorityTreatment", research=14, jurisdiction=33, citation=34
        )
        self.store.rows[uid(33)] = record(
            33, "LegalOrder", identifier="TEST", name="Fictif", traditions=[]
        )
        self.store.rows[uid(34)] = record(
            34,
            "AuthorityCitation",
            citation="CE, Sect., 1er mars 2018, Exemple, n° 123",
            locator="pt 7",
            assessed_on="2026-01-08",
            treatment="applied",
            weight="persuasive",
            proposition="Q",
            rationale="Hidden",
        )
        exhibit = Page(exhibit=uid(10), page=2)
        prose = FilingText(
            narrative=(
                Narrative(
                    text="Après le refus, la requérante a saisi le service [p1].",
                    events=(uid(40),),
                    pages=(exhibit,),
                ),
            ),
            grounds=(
                Ground(
                    heading="Portée de l’acte",
                    paragraphs=(
                        Passage(
                            text="La règle vaut à cette date.[a1]",
                            locators=("pt 7",),
                            authorities=("CETATEXT000000000123",),
                        ),
                        Passage(
                            text="Certes, le rapport mentionne « la réserve » [p1].",
                            pages=(exhibit,),
                        ),
                        Passage(
                            text="Toutefois, cette réserve est sans incidence."
                        ),
                    ),
                ),
            ),
        )
        self.store.rows[uid(3)] = record(
            3,
            "Filing",
            title="Observations après expertise",
            kind="replique",
            revision_number="1",
            body=prose.encode(),
        )
        draft = await prepare_pleading(self.store, self.selection)
        self.assertEqual(
            draft.variables["facts"],
            "0|Après le refus, la requérante a saisi le service (||P|1|2||).",
        )
        self.assertIn(
            "||A|CETATEXT000000000123|CE, Sect., 1er mars 2018, Exemple, n° 123, pt 7||).\n\nCertes",
            draft.variables["body"],
        )
        self.assertIn(
            "||Q|la réserve|| (||P|1|2||).\n\nToutefois",
            draft.variables["body"],
        )
        self.assertNotIn("privée", str(draft.variables))
        self.assertEqual(
            draft, await prepare_pleading(self.store, self.selection)
        )
        reviewed = self.store.rows.pop(uid(32))
        with self.assertRaisesRegex(ValueError, "pinpoint"):
            await prepare_pleading(self.store, self.selection)
        self.store.rows[uid(32)] = reviewed
        self.store.rows[uid(40)] = event
        with self.assertRaisesRegex(ValueError, "narrative"):
            await prepare_pleading(self.store, self.selection)

    async def test_prior_inventory_is_scoped_to_author_and_preview(
        self,
    ) -> None:
        from galadril_plugins.contentieux_administratif.pleadings.prose import (
            ExhibitCheck,
        )
        from galadril_plugins.law.writing import (
            FilingText,
            Ground,
            Page,
            Passage,
        )

        class Meter(Records):
            searches = 0

            async def search(
                self, query: InstanceSearch
            ) -> tuple[Instance, ...]:
                if query.related_to == uid(50):
                    self.searches += 1
                return await super().search(query)

        store = Meter()
        pages = tuple(
            Page(exhibit=uid(n), filing=uid(50), page=p)
            for n, p in ((54, 3), (56, 1), (54, 1))
        )
        body = FilingText(
            grounds=(
                Ground(
                    heading="Portée des avis",
                    paragraphs=(
                        Passage(
                            text="Les avis [p1] [p2] concernent deux accès [p3].",
                            pages=pages,
                        ),
                    ),
                ),
            )
        )
        prior = record(
            50, "Filing", title="Défense", kind="defense", revision_number="1"
        )
        for row in (
            record(
                3,
                "Filing",
                title="Observations sur les avis",
                kind="replique",
                revision_number="1",
                body=body.encode(),
            ),
            prior.model_copy(
                update={
                    "body": prior.body.model_copy(
                        update={"documents": (f"{50:032x}",)}
                    )
                }
            ),
            edge(51, "CaseFilings", source=1, proceeding=2, target=50),
            edge(
                52,
                "CasePositions",
                source=1,
                proceeding=2,
                party=6,
                filing=50,
                target=53,
            ),
            record(53, "Position", relief="Rejet", grounds="Interne"),
            record(
                54, "Exhibit", title="Avis", number="2", fingerprint="a" * 64
            ),
            edge(
                55,
                "CaseExhibits",
                source=1,
                proceeding=2,
                filing=50,
                target=(54, 56),
            ),
            record(
                56, "Exhibit", title="Plan", number="3", fingerprint="b" * 64
            ),
        ):
            store.rows[row.instance_id] = row
        first = ExhibitCheck(
            exhibit=uid(54),
            party=uid(6),
            communicated_on=date(2026, 1, 7),
            pages=6,
            fingerprint="a" * 64,
        )
        second = first.model_copy(
            update={"exhibit": uid(56), "fingerprint": "b" * 64}
        )
        selected = self.selection.model_copy(
            update={
                "exhibit_checks": (first, second),
                "consulted_pages": frozenset(pages),
            }
        )
        for expected in (3, 6):
            preview = await prepare_pleading(store, selected)
            self.assertEqual(store.searches, expected)
            self.assertNotIn(
                "exhibits.page_not_consulted", preview.review_issues
            )
            self.assertIn("pièce n° 3, p. 1", preview.variables["body"])
        for alteration in (
            {"party": uid(5)},
            {"communicated_on": date(2026, 1, 11)},
            {"fingerprint": "a" * 64},
        ):
            with self.assertRaises(ValueError):
                await prepare_pleading(
                    store,
                    selected.model_copy(
                        update={
                            "exhibit_checks": (
                                first,
                                second.model_copy(update=alteration),
                            )
                        }
                    ),
                )
        store.revoked.add(f"{56:032x}")
        with self.assertRaises(PermissionError):
            await prepare_pleading(store, selected)
        store.revoked.clear()
        store.rows[uid(55)] = edge(
            55, "CaseExhibits", source=1, proceeding=2, filing=50, target=54
        )
        with self.assertRaises(ValueError):
            await prepare_pleading(store, selected)

    async def test_prior_production_bound_to_role_hash_date_page_and_live_reads(
        self,
    ) -> None:
        from galadril_plugins.contentieux_administratif.pleadings.prose import (
            ExhibitCheck,
        )
        from galadril_plugins.law.writing import (
            FilingText,
            Ground,
            Page,
            Passage,
        )

        previous = record(
            50, "Filing", title="Défense", kind="defense", revision_number="1"
        )
        prior = previous.model_copy(
            update={
                "body": InstanceBody(
                    fields=previous.body.fields, documents=(f"{50:032x}",)
                )
            }
        )
        for row in (
            prior,
            edge(51, "CaseFilings", source=1, proceeding=2, target=50),
            edge(
                52,
                "CasePositions",
                source=1,
                proceeding=2,
                party=6,
                filing=50,
                target=53,
            ),
            record(53, "Position", relief="Rejet", grounds="Interne"),
            record(
                54,
                "Exhibit",
                title="Avis du service",
                number="2",
                fingerprint="a" * 64,
            ),
            edge(
                55, "CaseExhibits", source=1, proceeding=2, filing=50, target=54
            ),
        ):
            self.store.rows[row.instance_id] = row
        body = FilingText(
            grounds=(
                Ground(
                    heading="Portée de l’avis",
                    paragraphs=(
                        Passage(
                            text="Le rapport distingue deux accès [p1].",
                            pages=(
                                Page(exhibit=uid(54), filing=uid(50), page=3),
                            ),
                        ),
                    ),
                ),
            )
        )
        self.store.rows[uid(3)] = record(
            3,
            "Filing",
            title="Observations sur l’avis",
            kind="replique",
            revision_number="1",
            body=body.encode(),
        )
        checked = ExhibitCheck(
            exhibit=uid(54),
            party=uid(6),
            communicated_on=date(2026, 1, 7),
            pages=3,
            fingerprint="a" * 64,
        )
        selected = self.selection.model_copy(
            update={"exhibit_checks": (checked,)}
        )
        draft = await prepare_pleading(self.store, selected)
        self.assertIn("exhibits.page_not_consulted", draft.review_issues)
        with self.assertRaisesRegex(ValueError, "page_not_consulted"):
            await reviewed_pleading(self.store, draft, self.bindings)
        seen = Page(exhibit=uid(54), filing=uid(50), page=3)
        seen_earlier = selected.model_copy(
            update={
                "consulted_pages": frozenset(
                    {seen.model_copy(update={"page": 2})}
                )
            }
        )
        self.assertIn(
            "exhibits.page_not_consulted",
            (await prepare_pleading(self.store, seen_earlier)).review_issues,
        )
        selected = selected.model_copy(
            update={"consulted_pages": frozenset({seen})}
        )
        draft = await prepare_pleading(self.store, selected)
        self.assertNotIn("exhibits.page_not_consulted", draft.review_issues)
        self.assertIn("(Commune fictive, pièce n° 2).", draft.variables["body"])
        earlier = self.store.rows[uid(52)]
        self.store.rows[uid(52)] = edge(
            52,
            "CasePositions",
            source=1,
            proceeding=2,
            party=5,
            filing=50,
            target=53,
        )
        own = selected.model_copy(
            update={
                "exhibit_checks": (
                    checked.model_copy(update={"party": uid(5), "pages": 6}),
                )
            }
        )
        self.assertIn(
            "(pièce n° 2 déjà produite, p. 3).",
            (await prepare_pleading(self.store, own)).variables["body"],
        )
        self.store.rows[uid(52)] = earlier
        self.assertNotIn("Avis du service", draft.variables["exhibits"])
        self.assertNotIn("Interne", str(draft.variables))
        for alteration in (
            {"party": uid(15)},
            {"communicated_on": date(2026, 1, 11)},
            {"fingerprint": "b" * 64},
            {"pages": 2},
        ):
            with self.assertRaises(ValueError):
                await prepare_pleading(
                    self.store,
                    selected.model_copy(
                        update={
                            "exhibit_checks": (
                                checked.model_copy(update=alteration),
                            )
                        }
                    ),
                )
        self.store.revoked.add(f"{54:032x}")
        with self.assertRaises(PermissionError):
            await prepare_pleading(self.store, selected)

    async def test_chronology_is_scoped_to_the_selected_filing(self) -> None:
        entry = record(
            40,
            "TimelineEntry",
            occurred_on="2026-01-03",
            description="L’administration notifie l’acte.",
        )
        self.store.rows[uid(40)] = entry.model_copy(
            update={
                "body": InstanceBody(
                    fields=entry.body.fields, documents=(f"{11:032x}",)
                )
            }
        )
        self.store.rows[uid(41)] = edge(
            41, "CaseTimeline", source=1, proceeding=2, filing=3, target=40
        )
        draft = await prepare_pleading(self.store, self.selection)
        self.assertEqual(
            draft.variables["facts"],
            "2|L’administration notifie l’acte.",
        )
        self.store.rows[uid(41)] = edge(
            41, "CaseTimeline", source=1, proceeding=2, filing=39, target=40
        )
        fresh = await prepare_pleading(self.store, self.selection)
        self.assertEqual(fresh.variables["facts"], "")

    async def test_filing_rejects_working_aliases_before_compilation(
        self,
    ) -> None:
        for index, field, value in (
            (3, "body", "Les courriels M01, M02, M03 montrent une difficulté."),
            (3, "body", "Voir [d04]."),
            (3, "body", "Pièces à vérifier : D02."),
            (3, "title", "Annulation du refus M12"),
            (
                13,
                "relief",
                "de mettre à sa charge une somme au titre des frais",
            ),
            (11, "title", "scan_2024_10_17.pdf"),
        ):
            with self.subTest(field=field, value=value):
                store = Records()
                source = store.rows[uid(index)]
                body = source.body.model_copy(
                    update={"fields": {**source.body.fields, field: value}}
                )
                store.rows[uid(index)] = source.model_copy(
                    update={"body": body}
                )
                with self.assertRaises(ValueError):
                    await prepare_pleading(store, self.selection)

    async def test_party_kind_and_appearance_are_independent(self) -> None:
        for kind, prefix in (
            ("natural_person", "demeurant"),
            ("legal_person", "dont le siège est situé"),
            ("other", ""),
        ):
            self.store.rows[uid(5)] = record(
                5,
                "Party",
                name="Private",
                party_kind=kind,
                public_postal_address="Not the vault",
            )
            draft = await prepare_pleading(self.store, self.selection)
            self.assertEqual(draft.variables["address_intro"], prefix)
            self.assertNotIn("Not the vault", str(draft.variables))
            self.assertNotIn("sans avocat", draft.variables["quality"])
        self.store.rows[uid(5)] = record(
            5, "Party", name="Private", party_kind="natural_person"
        )
        self.store.rows[uid(7)] = record(
            7,
            "Participation",
            quality="requérant",
            representation="self_represented",
        )
        draft = await prepare_pleading(self.store, self.selection)
        self.assertEqual(
            draft.variables["quality"],
            "requérant, agissant en son nom propre, sans avocat",
        )
        self.store.rows[uid(40)] = record(40, "Party", name="Me Exemple")
        self.store.rows[uid(25)] = edge(
            25,
            "Appearance",
            proceeding=2,
            participant=5,
            capacity=7,
            representative=40,
        )
        with self.assertRaises(ValueError):
            await prepare_pleading(self.store, self.selection)
        for mode, word in (
            ("counsel", "avocat"),
            ("agent", "mandataire"),
            ("statutory_representative", "représentant légal"),
        ):
            self.store.rows[uid(7)] = record(
                7, "Participation", quality="requérant", representation=mode
            )
            draft = await prepare_pleading(self.store, self.selection)
            self.assertEqual(
                draft.variables["quality"],
                f"requérant, ayant pour {word} Me Exemple",
            )
            self.assertNotIn("siège", draft.variables["address_intro"])
        self.store.rows[uid(25)] = edge(
            25, "Appearance", proceeding=2, participant=5, capacity=7
        )
        with self.assertRaises(ValueError):
            await prepare_pleading(self.store, self.selection)

    async def test_missing_legal_address_dispatches_the_directory_before_review(
        self,
    ) -> None:
        import httpx
        from galadril_plugins.contentieux_administratif.research.identities import (
            DirectorySpecialist,
        )

        self.store.rows[uid(6)] = record(
            6,
            "Party",
            name="Association témoin",
            party_kind="legal_person",
            official_identifier="W111111111",
        )
        calls: list[str] = []

        def lookup(request: httpx.Request) -> httpx.Response:
            calls.append(request.url.host)
            self.assertNotIn("Association", str(request.url))
            return httpx.Response(
                200,
                json={
                    "total_count": 1,
                    "results": [
                        dict(
                            id="111111111",
                            numero_rna="W111111111",
                            titre="Association témoin",
                            adresse_actuelle="3 rue Témoin",
                            codepostal_actuel="75001",
                            commune_actuelle="Paris",
                        )
                    ],
                },
            )

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(lookup)
        ) as http:
            specialist = DirectorySpecialist(http, {}, True)
            result = await prepare_pleading(
                self.store, self.selection, identify_missing=specialist
            )
            self.assertEqual(calls, ["www.journal-officiel.gouv.fr"])
            lead = dict(result.address_searches)[uid(6)]
            self.assertEqual(lead.address, "3 rue Témoin, 75001 Paris")
            self.assertNotIn("3 rue", result.variables["opponents"])
            del self.store.rows[uid(30)]
            locked = await prepare_pleading(
                self.store,
                self.selection.model_copy(
                    update={"historical": frozenset({"a" * 64})}
                ),
                identify_missing=specialist,
            )
            self.assertEqual(
                dict(locked.address_searches)[uid(6)].status, "closed"
            )
            self.assertEqual(len(calls), 1)

    async def test_private_domicile_is_named_and_never_queried(self) -> None:
        import httpx
        from galadril_plugins.contentieux_administratif.research.identities import (
            identify,
        )

        self.store.rows[uid(6)] = record(
            6, "Party", name="Monsieur X", party_kind="natural_person"
        )

        def refuse(request: httpx.Request) -> httpx.Response:
            self.fail("Forbidden external search")

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(refuse)
        ) as http:
            result = await identify(
                http, self.store.rows[uid(6)], allow_live=True
            )
            self.assertEqual(result.status, "client")
            preview = await prepare_pleading(self.store, self.selection)
            self.assertTrue(
                any(
                    "Monsieur X" in item and "domicile" in item
                    for item in preview.address_alerts
                )
            )
            self.assertIn(
                "[adresse de Monsieur X manquante]",
                preview.variables["opponents"],
            )
            self.assertIn(
                f"party.{uid(6)}.postal_address", preview.review_issues
            )
            denied = await identify(
                http,
                record(
                    7,
                    "Party",
                    name="Cabinet",
                    party_kind="legal_person",
                    official_identifier="W111111111",
                ),
                allow_live=False,
            )
            self.assertEqual(denied.status, "closed")

    async def test_party_addresses_do_not_depend_on_counsel(self) -> None:
        self.store.rows[uid(6)] = record(
            6,
            "Party",
            name="Commune",
            party_kind="legal_person",
            public_postal_address="1 rue du Test",
        )
        self.store.rows[uid(15)] = record(
            15,
            "Party",
            name="Coauteur",
            party_kind="natural_person",
            public_postal_address="2 rue du Test",
        )
        draft = await prepare_pleading(self.store, self.selection)
        self.assertEqual(
            draft.variables["opponents"],
            "Commune, dont le siège est situé 1 rue du Test",
        )
        self.assertIn("demeurant 2 rue du Test", draft.variables["coparties"])
        self.assertEqual(draft.variables["opponent_names"], "Commune")
        self.assertEqual(draft.variables["coparty_names"], "Coauteur")
        self.assertEqual(draft.variables["address_intro"], "")

    async def test_state_and_beneficiary_have_distinct_appearances(
        self,
    ) -> None:
        from galadril_plugins.contentieux_administratif.pleadings.opening import (
            PartyCheck,
        )

        self._complete_public_addresses()
        opening = self.selection.opening
        assert opening is not None
        self.store.rows[uid(24)] = edge(
            24, "ProceedingDefendants", source=2, target=(6, 17)
        )
        self.store.rows[uid(26)] = edge(
            26,
            "Appearance",
            proceeding=2,
            participant=6,
            capacity=8,
            representative=33,
        )
        self.store.rows[uid(32)] = edge(
            32,
            "Appearance",
            proceeding=2,
            participant=17,
            capacity=18,
            representative=19,
        )
        for n, name in ((33, "le préfet"), (19, "sa présidente")):
            self.store.rows[uid(n)] = record(n, "Party", name=name)
        for n, quality in ((8, "défendeur"), (18, "bénéficiaire")):
            self.store.rows[uid(n)] = record(
                n,
                "Participation",
                quality=quality,
                representation="statutory_representative",
            )
        for n, name in ((6, "État"), (17, "Entreprise")):
            self.store.rows[uid(n)] = record(
                n,
                "Party",
                name=name,
                party_kind="legal_person",
                public_postal_address=f"{n} voie de test",
            )
        state = PartyCheck(
            party=uid(6),
            revision=1,
            identity="confirmed",
            nature="state",
            address_kind="administrative",
            checked_on=self.selection.signed_on,
            source="record:acte",
        )
        company = state.model_copy(
            update={
                "party": uid(17),
                "nature": "private",
                "address_kind": "registered",
            }
        )
        checks = tuple(c for c in opening.parties if c.party != uid(6)) + (
            state,
            company,
        )
        selected = self.selection.model_copy(
            update={"opening": opening.model_copy(update={"parties": checks})}
        )
        draft = await prepare_pleading(self.store, selected)
        self.assertEqual(
            draft.variables["opponents"].splitlines()[0],
            "État, adresse administrative 6 voie de test, représenté par le préfet",
        )
        self.assertIn(
            "\n\nEntreprise, bénéficiaire, dont le siège social est situé 17 voie de test, représentée par sa présidente",
            draft.variables["opponents"],
        )

    async def test_statutory_representation_and_dated_subject(self) -> None:
        self.store.rows[uid(6)] = record(
            6,
            "Party",
            name="Commune fictive",
            party_kind="legal_person",
            public_postal_address="1 rue du Test",
        )
        self.store.rows[uid(8)] = record(
            8,
            "Participation",
            quality="défenderesse",
            representation="statutory_representative",
        )
        self.store.rows[uid(40)] = record(
            40, "Party", name="son maire en exercice"
        )
        self.store.rows[uid(26)] = edge(
            26,
            "Appearance",
            proceeding=2,
            participant=6,
            capacity=8,
            representative=40,
        )
        self.store.rows[uid(9)] = record(
            9,
            "ContestedAct",
            title="Refus du 3 janvier 2026 de délivrer le titre",
            date="2026-01-03",
        )
        self.store.rows[uid(3)] = record(
            3,
            "Filing",
            title="Annulation du refus du 3 janvier 2026 de délivrer le titre",
            kind="requete",
            revision_number="1",
            body="Argument",
        )
        draft = await prepare_pleading(self.store, self.selection)
        self.assertEqual(
            draft.variables["subject"],
            "Annulation du refus du 3 janvier 2026 de délivrer le titre",
        )
        self.assertEqual(
            draft.variables["opponents"],
            "Commune fictive, dont le siège est situé 1 rue du Test, représentée par son maire en exercice",
        )

    async def test_subject_never_repeats_a_linked_act_to_add_its_date(
        self,
    ) -> None:
        self.store.rows[uid(9)] = record(
            9,
            "ContestedAct",
            title="du refus d’autorisation notifié le 5 janvier 2026",
            date="2026-01-03",
        )
        self.store.rows[uid(3)] = record(
            3,
            "Filing",
            title="Annulation du refus d’autorisation notifié le 5 janvier 2026",
            kind="requete",
            revision_number="1",
            body="Argument",
        )
        draft = await prepare_pleading(self.store, self.selection)
        self.assertEqual(draft.variables["subject"].count("refus"), 1)
        self.assertIn("3 janvier 2026", draft.variables["subject"])
        self.assertIn("5 janvier 2026", draft.variables["subject"])

    async def test_numbered_inventory_is_order_independent(self) -> None:
        for order in permutations((10, 11, 12)):
            self.store.rows[uid(28)] = edge(
                28,
                "CaseExhibits",
                source=1,
                proceeding=2,
                filing=3,
                target=order,
            )
            self.store.rows = dict(reversed(self.store.rows.items()))
            draft = await prepare_pleading(self.store, self.selection)
            self.assertEqual(
                draft.variables["exhibits"],
                "1. Arrêté\n\n2. Reçu\n\n3. Courrier",
            )
            self.assertEqual(draft.variables["procedure"], "rep")
            self.assertEqual(draft.variables["quality"], "requérante")
            self.assertIn("Association fictive", draft.variables["coparties"])
            self.assertIn("Commune fictive", draft.variables["opponents"])
            self.assertIn("Arrêté fictif", draft.variables["contested"])
            self.assertNotIn("défenderesse", draft.variables["opponents"])
            self.assertEqual(
                draft.variables["subject"],
                "Annulation — Arrêté fictif du 3 janvier 2026",
            )
            self.assertIn("Règle fictive", draft.variables["references"])
            self.assertEqual(draft.variables["relief"], "Annuler l’arrêté.")
            self.assertNotIn("Tribunal", repr(draft))

    async def test_incomplete_party_addresses_block_only_final_submission(
        self,
    ) -> None:
        preview = await prepare_pleading(self.store, self.selection)
        self.assertIn("opponents.postal_address", preview.review_issues)
        self.assertNotIn("postal_address", preview.variables["opponents"])
        self.assertIn(
            "[adresse de Commune fictive manquante]",
            preview.variables["opponents"],
        )
        with self.assertRaisesRegex(ValueError, "postal_address"):
            await reviewed_pleading(self.store, preview, self.bindings)

    def test_scoped_print_references_and_dates(self) -> None:
        from galadril_plugins.contentieux_administratif.pleadings.details import (
            chronology,
            print_paragraphs,
        )

        def dated(description: str) -> str:
            entry = record(
                40,
                "TimelineEntry",
                occurred_on="2025-01-04",
                description=description,
            )
            body = InstanceBody(
                fields=entry.body.fields, documents=(f"{11:032x}",)
            )
            return chronology(
                (entry.model_copy(update={"body": body}),),
                (record(11, "Exhibit", number="2"),),
            )

        for sentence in (
            "Le 4 janvier, elle agit.",
            "Réunie le 4 janvier, elle vote.",
        ):
            self.assertEqual(dated(sentence), "2|" + sentence)
        self.assertEqual(
            dated("Le 4 janvier 2024, elle agit."),
            "2|Le 4 janvier 2024, elle agit.",
        )
        self.assertEqual(
            dated("Réunie en séance, elle vote."),
            "2|Réunie en séance, elle vote.",
        )
        with self.assertRaises(ValueError):
            dated("Texte ||P|2|3||")
        labels = {"art. R. 10 du CJA": "LEGIARTI000000000123"}
        text = print_paragraphs(
            "Le plan [piece:2:4] (art. R. 10 du CJA).", labels, {"2"}
        )
        self.assertEqual(
            print_paragraphs("[piece:2]", labels, {"2"}), "||P|2|-||"
        )
        self.assertIn("||P|2|4||", text)
        self.assertEqual(
            print_paragraphs("[moyen]Sur « le plan »", labels, set()),
            "[moyen]Sur « le plan »",
        )
        self.assertEqual(
            print_paragraphs("« (art. R. 10 du CJA) »", labels, set()),
            "||Q|(art. R. 10 du CJA)||",
        )
        self.assertIn("||N|LEGIARTI000000000123|art. R. 10 du CJA||", text)
        long_quote = "Le rapport en atteste. " * 16
        self.assertEqual(
            print_paragraphs(f"« {long_quote} » [piece:2:4]", labels, {"2"}),
            f"||C|2|4|{long_quote.strip()}||",
        )
        self.assertEqual(
            print_paragraphs(f"« {long_quote} » [piece:2]", labels, {"2"}),
            f"||C|2|-|{long_quote.strip()}||",
        )
        with self.assertRaises(ValueError):
            print_paragraphs(f"« {long_quote} » [piece:3:4]", labels, {"2"})
        combined = print_paragraphs(
            "(art. R. 10 du CJA) (art. R. 11 du CJA)",
            {**labels, "art. R. 11 du CJA": "LEGIARTI000000000124"},
            set(),
        )
        self.assertEqual(
            combined,
            "(||N|LEGIARTI000000000123|art. R. 10|| et ||N|LEGIARTI000000000124|R. 11 du CJA||)",
        )
        for bad in (
            "||P|2|4||",
            "[piece:3:4]",
            "[piece:2:0]",
            "[piece:D08]",
            "[piece:2:NaN]",
        ):
            with self.assertRaises(ValueError):
                print_paragraphs(bad, labels, {"2"})

    async def test_unverified_domicile_and_venue_cannot_leave_the_owner(
        self,
    ) -> None:
        self._complete_public_addresses()
        initial = await prepare_pleading(self.store, self.selection)
        self.assertFalse(initial.review_issues)
        opening = self.selection.opening
        assert opening is not None
        for changes in (
            {"identity": "fictional"},
            {"identity": "ambiguous"},
            {"address_kind": "correspondence"},
            {"address_kind": "secondary"},
            {"revision": 2},
        ):
            entries = list(opening.parties)
            entries[1] = entries[1].model_copy(update=changes)
            bad = self.selection.model_copy(
                update={
                    "opening": opening.model_copy(
                        update={"parties": tuple(entries)}
                    )
                }
            )
            preview = await prepare_pleading(self.store, bad)
            self.assertIn("opponents.identity", preview.review_issues)
            self.assertNotIn("1 rue du Test", preview.variables["opponents"])
            with self.assertRaisesRegex(ValueError, "identity"):
                await reviewed_pleading(self.store, preview, self.bindings)
        self.store.rows[uid(4)] = record(
            4,
            "Court",
            name="Tribunal administratif de Nantes",
            postal_address="Greffe",
        )
        preview = await prepare_pleading(self.store, self.selection)
        self.assertIn("court.review_required", preview.review_issues)
        self.assertNotIn("Nantes", preview.variables["court"])

    async def test_seats_require_the_actual_legal_form_and_are_private_by_revision(
        self,
    ) -> None:
        self._complete_public_addresses()
        opening = self.selection.opening
        assert opening is not None
        self.store.rows[uid(6)] = record(
            6,
            "Party",
            name="Partie",
            party_kind="legal_person",
            public_postal_address="1 rue du Test",
        )
        self.store.rows[uid(50)] = record(50, "Party", name="son représentant")
        self.store.rows[uid(8)] = record(
            8,
            "Participation",
            quality="défenderesse",
            representation="statutory_representative",
        )
        self.store.rows[uid(26)] = edge(
            26,
            "Appearance",
            proceeding=2,
            participant=6,
            capacity=8,
            representative=50,
        )
        for nature in (
            "private",
            "municipality",
            "public_body",
            "administration",
        ):
            private = nature == "private"
            items = list(opening.parties)
            items[1] = items[1].model_copy(
                update={
                    "nature": nature,
                    "address_kind": "registered"
                    if private
                    else "administrative",
                }
            )
            control = opening.model_copy(update={"parties": tuple(items)})
            selection = self.selection.model_copy(update={"opening": control})
            draft = await prepare_pleading(self.store, selection)
            self.assertFalse(draft.review_issues)
            self.assertIn(
                "siège social" if private else "siège administratif",
                draft.variables["opponents"],
            )
            payload = await reviewed_pleading(self.store, draft, self.bindings)
            self.assertNotIn("record:original", str(payload))
            self.assertIn("record:original", control.audit())
            self.assertNotIn(
                "00000000-0000-4000-8000-000000000001", control.audit()
            )
            stale = self.bindings.model_copy(
                update={"party_name": self.bindings.party_address}
            )
            with self.assertRaisesRegex(ValueError, "signatory"):
                await reviewed_pleading(self.store, draft, stale)

    def _complete_public_addresses(self) -> None:
        from galadril_plugins.contentieux_administratif.litigation.venue import (
            Orientation,
        )
        from galadril_plugins.contentieux_administratif.pleadings.opening import (
            Opening,
            PartyCheck,
        )

        self.store.rows[uid(4)] = record(
            4,
            "Court",
            name="Tribunal administratif de Toulouse",
            postal_address="Greffe",
        )
        self.store.rows[uid(5)] = record(
            5, "Party", name="Signer", party_kind="natural_person"
        )
        for number in (6, 15):
            self.store.rows[uid(number)] = record(
                number,
                "Party",
                name="Partie",
                party_kind="natural_person",
                public_postal_address="1 rue du Test",
            )
        opening = Opening(
            parties=tuple(
                PartyCheck(
                    party=uid(n),
                    revision=1,
                    identity="confirmed",
                    nature="individual",
                    address_kind="domicile",
                    checked_on=self.selection.signed_on,
                    source="record:original",
                )
                for n in (5, 6, 15)
            ),
            party_name=self.bindings.party_name,
            party_address=self.bindings.party_address,
            court=uid(4),
            revision=1,
            checked_on=self.selection.signed_on,
            assessment=Orientation(
                rule="seat", location="31555", exceptions_checked=True
            ),
            reason="Siège de l’autorité établi par l’acte, aucune exception applicable.",
        )
        self.selection = self.selection.model_copy(update={"opening": opening})

    async def test_legal_label_requires_the_current_case_link(self) -> None:
        self.store.rows[uid(14)] = record(
            14,
            "ResearchNote",
            question="Q",
            analysis="Internal",
            source_kind="legislation",
            source_id="LEGIARTI000000000123",
            source_version="2020-01-01 | art. R. 10 du CJA",
            applicable_on="2026-01-03",
            verified_on="2026-01-07",
        )
        self.store.rows[uid(3)] = record(
            3,
            "Filing",
            title="Annulation",
            kind="requete",
            revision_number="1",
            body="Voir « un constat » [piece:2:4] (art. R. 10 du CJA).",
        )
        preview = await prepare_pleading(self.store, self.selection)
        body = preview.variables["body"]
        self.assertIn("||N|LEGIARTI000000000123|art. R. 10 du CJA||", body)
        self.assertIn("||P|2|4||", body)
        self.assertIn("||Q|un constat||", body)
        self.assertIn(
            "exhibits.check_locators_against_originals", preview.review_issues
        )
        del self.store.rows[uid(30)]
        refreshed = await prepare_pleading(self.store, self.selection)
        self.assertNotIn("LEGIARTI", refreshed.variables["body"])
        with self.assertRaisesRegex(ValueError, "Review updated"):
            await reviewed_pleading(self.store, preview, self.bindings)

    async def test_compiler_accepts_only_text_and_vault_references(
        self,
    ) -> None:
        self._complete_public_addresses()
        draft = await prepare_pleading(self.store, self.selection)
        request = await reviewed_pleading(self.store, draft, self.bindings)
        doc = request["document"]
        assert isinstance(doc, dict)
        self.assertEqual(doc["variables"], draft.variables)
        self.assertEqual(
            doc["sources"],
            [
                {"instance_id": key, "instance_revision": row.revision}
                for key, row in sorted(self.store.rows.items())
            ],
        )
        self.assertNotIn(f"{10:032x}", json.dumps(request))
        self.assertNotIn("source", doc)
        self.assertNotIn("Never disclose", json.dumps(request))
        self.assertNotIn("Secret", json.dumps(request))
        self.assertNotIn("Not for export", json.dumps(request))
        self.assertIn(self.bindings.party_name.reference, str(doc["bindings"]))
        template = files("galadril_plugins.contentieux_administratif").joinpath(
            "pleadings.json"
        )
        packaged = TypeAdapter(dict[str, JsonValue]).validate_json(
            template.read_bytes()
        )
        variables = packaged["variables"]
        assert isinstance(variables, dict)
        self.assertEqual(
            set(variables),
            set(draft.variables)
            | {
                "vault_party_name",
                "vault_party_address",
                "vault_number_paragraphs",
            },
        )

        self.assertEqual(
            variables["vault_number_paragraphs"],
            {"kind": "text", "required": False},
        )
        self.assertNotIn("number_paragraphs", str(doc["bindings"]))
        option = VaultReference(
            reference="00000000-0000-4000-8000-000000000003", revision=2
        )
        configured = self.bindings.model_copy(
            update={"number_paragraphs": option}
        )
        numbered = await reviewed_pleading(self.store, draft, configured)
        configured_doc = numbered["document"]
        assert isinstance(configured_doc, dict)
        self.assertEqual(configured_doc["variables"], doc["variables"])
        self.assertNotIn(option.reference, str(draft.variables))
        self.assertIn(option.reference, str(configured_doc["bindings"]))

    async def test_unlinked_exhibit_cannot_enter_the_inventory(self) -> None:
        item = self.store.rows[uid(10)]
        self.store.rows[uid(10)] = item.model_copy(
            update={"body": InstanceBody(fields=item.body.fields)}
        )
        with self.assertRaisesRegex(ValueError, "Library"):
            await prepare_pleading(self.store, self.selection)

    async def test_revoked_file_blocks_reviewed_inventory(self) -> None:
        draft = await prepare_pleading(self.store, self.selection)
        self.store.revoked.add(f"{10:032x}")
        with self.assertRaises(PermissionError):
            await reviewed_pleading(self.store, draft, self.bindings)

    async def test_relinked_document_or_stale_scope_requires_review(
        self,
    ) -> None:
        draft = await prepare_pleading(self.store, self.selection)
        for stale in (
            replace(draft, workspace_id=uid(88)),
            replace(draft, installation_id=uid(89)),
            replace(
                draft,
                selection=self.selection.model_copy(
                    update={"signed_on": date(2026, 1, 11)}
                ),
            ),
            replace(draft, sources=draft.sources[:-1]),
        ):
            with self.assertRaises(ValueError):
                await reviewed_pleading(self.store, stale, self.bindings)
        item = self.store.rows[uid(10)]
        body = InstanceBody(fields=item.body.fields, documents=("f" * 32,))
        self.store.rows[uid(10)] = item.model_copy(update={"body": body})
        with self.assertRaises(ValueError):
            await reviewed_pleading(self.store, draft, self.bindings)

    async def test_incomplete_or_inconsistent_graph_fails_closed(self) -> None:
        for replacement in (
            edge(21, "CaseFilings", source=1, proceeding=91, target=3),
            edge(25, "Appearance", proceeding=2, participant=6, capacity=7),
            edge(27, "ProceedingContestedActs", source=90, target=9),
            edge(
                28, "CaseExhibits", source=90, proceeding=2, filing=3, target=10
            ),
            edge(
                30,
                "CaseResearch",
                source=90,
                proceeding=2,
                position=13,
                target=14,
            ),
            record(
                3, "Filing", title="Annulation", kind="defense", body="Argument"
            ),
            record(2, "Proceeding", procedure="unknown"),
            edge(
                29,
                "CasePositions",
                source=90,
                proceeding=2,
                filing=3,
                party=5,
                target=13,
            ),
            edge(32, "ProceedingCourt", source=2, target=4),
            record(11, "Exhibit", number="1", title="Duplicate"),
            record(11, "Exhibit", number="4", title="Gap"),
            record(11, "Exhibit", number="02", title="Noncanonical"),
            record(
                14,
                "ResearchNote",
                source_id="Rule",
                source_version="A",
                applicable_on="2026-01-01",
                verified_on="2026-01-11",
            ),
            self.store.rows[uid(11)].model_copy(
                update={"tenant_id": "foreign"}
            ),
            self.store.rows[uid(11)].model_copy(update={"state": "retired"}),
        ):
            with self.subTest(row=replacement.instance_id):
                store = Records()
                store.rows[replacement.instance_id] = replacement
                with self.assertRaises(ValueError):
                    await prepare_pleading(store, self.selection)

    async def test_defence_and_reply_keep_continuous_existing_numbers(
        self,
    ) -> None:
        for kind, author, position in (
            ("defense", 6, "defendeur"),
            ("replique", 5, "requerant"),
        ):
            store = Records()
            store.rows[uid(3)] = record(
                3,
                "Filing",
                title="Réponse",
                kind=kind,
                body="Observations",
                revision_number="2",
            )
            store.rows[uid(28)] = edge(
                28,
                "CaseExhibits",
                source=1,
                proceeding=2,
                filing=3,
                target=(11, 12),
            )
            store.rows[uid(29)] = edge(
                29,
                "CasePositions",
                source=1,
                proceeding=2,
                filing=3,
                party=author,
                target=13,
            )
            choice = self.selection.model_copy(
                update={"author_id": uid(author)}
            )
            draft = await prepare_pleading(store, choice)
            self.assertEqual(draft.variables["brief"], kind)
            self.assertEqual(draft.variables["position"], position)
            self.assertEqual(
                draft.variables["exhibits"], "2. Reçu\n\n3. Courrier"
            )

    async def test_citations_and_locators_are_derived_from_reviewed_sources(
        self,
    ) -> None:
        self.store.rows[uid(32)] = edge(
            32, "AuthorityTreatment", research=14, jurisdiction=33, citation=34
        )
        self.store.rows[uid(33)] = record(
            33, "LegalOrder", identifier="TEST", name="Fictif", traditions=[]
        )
        self.store.rows[uid(34)] = record(
            34,
            "AuthorityCitation",
            citation="Autorité fictive",
            locator="§ 8",
            assessed_on="2026-01-08",
            treatment="applied",
            weight="persuasive",
            proposition="Q",
            rationale="Hidden",
        )
        draft = await prepare_pleading(self.store, self.selection)
        self.assertIn("Autorité fictive, § 8", draft.variables["references"])
        self.assertNotIn("Hidden", draft.variables["references"])
        del self.store.rows[uid(32)]
        with self.assertRaises(ValueError):
            await reviewed_pleading(self.store, draft, self.bindings)

    async def test_authority_queries_are_bounded_and_fresh(self) -> None:
        class Meter(Records):
            active = 0
            peak = 0
            denied: str | None = None

            def __init__(self) -> None:
                super().__init__()
                self.requests: list[str] = []

            async def search(
                self, query: InstanceSearch
            ) -> tuple[Instance, ...]:
                if query.symbol != "AuthorityTreatment":
                    return await super().search(query)
                assert query.related_to
                self.requests.append(query.related_to)
                self.active += 1
                self.peak = max(self.peak, self.active)
                try:
                    await asyncio.sleep(0)
                    if self.denied == query.related_to:
                        raise PermissionError("Changed authority access")
                    return await super().search(query)
                finally:
                    self.active -= 1

        store = Meter()
        ids = tuple(range(101, 110))
        for key in ids:
            store.rows[uid(key)] = record(
                key,
                "ResearchNote",
                source_id=f"Source {key}",
                source_version="A",
                verified_on="2026-01-07",
                applicable_on="2026-01-03",
            )
        store.rows[uid(30)] = edge(
            30,
            "CaseResearch",
            source=1,
            proceeding=2,
            position=13,
            target=tuple(reversed(ids)),
        )
        draft = await prepare_pleading(store, self.selection)
        self.assertEqual(store.peak, 4)
        self.assertCountEqual(store.requests, map(uid, ids))
        self.assertEqual(
            [
                line.split(" (")[0]
                for line in draft.variables["references"].splitlines()
                if line
            ],
            [f"Source {i}" for i in ids],
        )
        store.requests.clear()
        store.denied = uid(102)
        with self.assertRaises(PermissionError):
            await reviewed_pleading(store, draft, self.bindings)
        self.assertEqual(store.active, 0)
        self.assertIn(store.denied, store.requests)
        self.assertLessEqual(len(store.requests), 4)

    async def test_invalid_date_is_redacted(self) -> None:
        self.store.rows[uid(9)] = record(
            9, "ContestedAct", title="Arrêté", date="Confidential"
        )
        with self.assertRaises(ValueError) as raised:
            await prepare_pleading(self.store, self.selection)
        self.assertNotIn("Confidential", str(raised.exception))

    async def test_independent_links_share_a_bounded_read_phase(self) -> None:
        class Readers(Records):
            active = 0
            peak = 0
            deny: str | None = None

            def __init__(self) -> None:
                super().__init__()
                self.opened: list[str] = []
                self.batches: list[list[str]] = []

            async def touch(self, label: str) -> None:
                if not self.active:
                    self.batches.append([])
                self.batches[-1].append(label)
                self.active += 1
                self.peak = max(self.active, self.peak)
                try:
                    await asyncio.sleep(0)
                    if label == self.deny:
                        raise PermissionError("Changed membership")
                finally:
                    self.active -= 1

            async def get(self, instance_id: str) -> Instance:
                self.opened.append(instance_id)
                await self.touch(self.rows[instance_id].definition.symbol)
                return await super().get(instance_id)

            async def search(
                self, query: InstanceSearch
            ) -> tuple[Instance, ...]:
                await self.touch(query.symbol)
                return await super().search(query)

        readers = Readers()
        baseline = await prepare_pleading(self.store, self.selection)
        self.assertEqual(
            await prepare_pleading(readers, self.selection), baseline
        )
        self.assertEqual(readers.peak, 4)
        self.assertIn(["Proceeding", "Filing"], readers.batches)
        self.assertIn(
            [
                "ProceedingCourt",
                "ProceedingClaimants",
                "ProceedingDefendants",
                "ProceedingContestedActs",
            ],
            readers.batches,
        )
        self.assertIn(["CaseExhibits", "CasePositions"], readers.batches)
        self.assertEqual(len(readers.opened), len(set(readers.opened)))
        self.assertEqual(readers.active, 0)
        readers.opened.clear()
        readers.deny = "ProceedingDefendants"
        with self.assertRaises(PermissionError):
            await reviewed_pleading(readers, baseline, self.bindings)
        self.assertCountEqual(readers.opened, [uid(1), uid(2), uid(3)])
        self.assertEqual(readers.active, 0)
        readers.deny = "Participation"
        readers.rows[uid(40)] = record(40, "Party", name="Mandataire")
        readers.rows[uid(25)] = edge(
            25,
            "Appearance",
            proceeding=2,
            participant=5,
            capacity=7,
            representative=40,
        )
        readers.opened.clear()
        with self.assertRaises(PermissionError):
            await prepare_pleading(readers, self.selection)
        self.assertNotIn(uid(40), readers.opened)
        self.assertEqual(readers.active, 0)
        readers.deny = None
        readers.rows[uid(24)] = edge(
            24, "ProceedingDefendants", source=2, target=4
        )
        with self.assertRaisesRegex(
            ValueError, "conflicting|Invalid|Ambiguous"
        ):
            await prepare_pleading(readers, self.selection)

    async def test_target_reads_are_bounded_ordered_and_reauthorized(
        self,
    ) -> None:
        from galadril_plugins.contentieux_administratif.pleadings.graph import (
            Evidence,
        )

        class Concurrent(Records):
            active = 0
            maximum = 0

            async def get(self, instance_id: str) -> Instance:
                self.active += 1
                self.maximum = max(self.maximum, self.active)
                try:
                    await asyncio.sleep(0)
                    return await super().get(instance_id)
                finally:
                    self.active -= 1

        store = Concurrent()
        ids = tuple(range(201, 214))
        store.rows[uid(200)] = edge(
            200, "CaseExhibits", source=199, target=tuple(reversed(ids))
        )
        for identifier in ids:
            store.rows[uid(identifier)] = record(identifier, "Exhibit")
        evidence = Evidence(store)
        rows = await evidence.targets(
            "CaseExhibits", "Exhibit", source=uid(199)
        )
        self.assertEqual([row.instance_id for row in rows], list(map(uid, ids)))
        self.assertEqual(store.maximum, 4)
        store.maximum = 0
        await evidence.refresh()
        self.assertEqual(store.maximum, 4)
        store.revoked.update(rows[1].body.documents)
        with self.assertRaises(PermissionError):
            await evidence.refresh()
        self.assertEqual(store.active, 0)
        denied = Evidence(store)
        with self.assertRaises(PermissionError):
            await denied.targets("CaseExhibits", "Exhibit", source=uid(199))
        self.assertEqual(store.active, 0)
        self.assertEqual(len(denied.sources()), 1)
        store.revoked.clear()
        store.rows[uid(202)] = rows[1].model_copy(update={"revision": 2})
        with self.assertRaisesRegex(ValueError, "Source changed"):
            await evidence.refresh()

    async def test_revision_checks_refill_only_independent_reads(self) -> None:
        from galadril_plugins.contentieux_administratif.litigation.reads import (
            revisions_match,
        )

        pins = tuple(self.store.rows.values())[:9]
        entered = asyncio.Event()
        release = asyncio.Event()
        calls: list[str] = []

        class Reader:
            async def get(self, identifier: str, /) -> Instance:
                calls.append(identifier)
                if identifier == pins[0].instance_id:
                    await release.wait()
                elif identifier == pins[4].instance_id:
                    entered.set()
                await asyncio.sleep(0)
                return records.rows[identifier]

        records = self.store
        attempt = asyncio.create_task(revisions_match(Reader(), pins))
        try:
            await asyncio.wait_for(entered.wait(), 1)
        finally:
            release.set()
            result = await attempt
        self.assertTrue(result)
        self.assertCountEqual(calls, [p.instance_id for p in pins])

        for index, pin in enumerate(pins):
            records.rows[pin.instance_id] = pin.model_copy(
                update={"revision": 2}
            )
            with self.subTest(index=index):
                self.assertFalse(await revisions_match(Reader(), pins))
            records.rows[pin.instance_id] = pin

    async def test_cancelled_evidence_load_joins_all_reads_without_caching(
        self,
    ) -> None:
        from galadril_plugins.contentieux_administratif.litigation.reads import (
            revisions_match,
        )

        started = asyncio.Event()
        stopped = asyncio.Event()
        pending: set[str] = set()

        class Suspended(Records):
            async def get(self, instance_id: str) -> Instance:
                pending.add(instance_id)
                if len(pending) == 4:
                    started.set()
                try:
                    await stopped.wait()
                    return await super().get(instance_id)
                finally:
                    pending.remove(instance_id)

        store = Suspended()
        pins = tuple(store.rows.values())
        task = asyncio.create_task(revisions_match(store, pins))
        try:
            async with asyncio.timeout(3):
                await started.wait()
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task
            self.assertFalse(pending)
        finally:
            stopped.set()
            await asyncio.gather(task, return_exceptions=True)
        self.assertTrue(await revisions_match(store, pins))
        store.rows[pins[0].instance_id] = pins[1]
        with self.assertRaisesRegex(ValueError, "Mismatched"):
            await revisions_match(store, pins)

    async def test_preview_source_limit_counts_distinct_records(self) -> None:
        from galadril_plugins.contentieux_administratif.pleadings.graph import (
            Evidence,
        )

        evidence = Evidence(self.store)
        for index in range(101, 358):
            self.store.rows[uid(index)] = record(index, "Exhibit")
        for index in range(101, 357):
            await evidence.entity(uid(index), "Exhibit")
        await evidence.entity(uid(356), "Exhibit")
        with self.assertRaisesRegex(
            ValueError, "Too many pleading preview sources"
        ):
            await evidence.entity(uid(357), "Exhibit")
        self.assertEqual(len(evidence.sources()), 256)

    async def test_request_pagination_preserves_count_scope_and_size_limit(
        self,
    ) -> None:
        from galadril_plugins.contentieux_administratif.litigation.correspondence import (
            Source,
        )
        from galadril_plugins.contentieux_administratif.litigation.letter_request import (
            document_request,
        )

        root = self.store.rows[uid(1)]
        rows = tuple(
            Source(uid(i), i, root.definition, ()) for i in range(1, 258)
        )

        async def send(
            pins: tuple[Source, ...], body: str = ""
        ) -> dict[str, JsonValue]:
            return await document_request(
                root.instance_id,
                pins,
                root.workspace_id,
                {"body": body},
                self.bindings,
            )

        for count in (64, 65, 86, 128, 129, 256):
            submitted = await send(tuple(reversed(rows[:count])))
            doc = submitted["document"]
            assert isinstance(doc, dict)
            sources = doc["sources"]
            if count == 64:
                self.assertIsInstance(sources, list)
                continue
            self.assertEqual(
                sources,
                {
                    "count": count,
                    "pages": [
                        [
                            [pin.instance_id, pin.revision]
                            for pin in rows[start : min(count, start + 64)]
                        ]
                        for start in range(0, count, 64)
                    ],
                },
            )
        for invalid in (rows, rows[1:], (*rows[:65], rows[0])):
            with self.assertRaisesRegex(
                ValueError, "Invalid reviewed source set"
            ):
                await send(invalid)
        with self.assertRaisesRegex(ValueError, "vault request limit"):
            await send(rows[:256], "é" * 12000)

    async def test_preview_keeps_all_pins_across_context_pages(self) -> None:
        for number in (6, 15):
            self.store.rows[uid(number)] = record(
                number,
                "Party",
                name="Partie",
                public_postal_address="1 rue du Test",
            )
        self._complete_public_addresses()
        for index in range(4, 55):
            self.store.rows[uid(100 + index)] = record(
                100 + index,
                "Exhibit",
                number=str(index),
                title=f"Document fictif {index}",
            )
        self.store.rows[uid(28)] = edge(
            28,
            "CaseExhibits",
            source=1,
            proceeding=2,
            filing=3,
            target=(10, 11, 12, *range(104, 155)),
        )
        draft = await prepare_pleading(self.store, self.selection)
        pins = [source.instance_id for source in draft.sources]
        self.assertGreater(len(pins), 64)
        self.assertEqual(pins, sorted(self.store.rows))
        wire = await reviewed_pleading(self.store, draft, self.bindings)
        doc = wire["document"]
        assert isinstance(doc, dict)
        expected = [[key, self.store.rows[key].revision] for key in pins]
        self.assertEqual(
            doc["sources"],
            {"count": len(pins), "pages": [expected[:64], expected[64:]]},
        )
        self.assertEqual(doc["variables"], draft.variables)

        late = self.store.rows[uid(154)]
        self.store.rows[uid(154)] = late.model_copy(update={"revision": 2})
        with self.assertRaisesRegex(ValueError, "Review updated"):
            await reviewed_pleading(self.store, draft, self.bindings)
        self.store.rows[uid(154)] = late.model_copy(
            update={"tenant_id": "other"}
        )
        with self.assertRaises(ValueError):
            await prepare_pleading(self.store, self.selection)
        self.store.rows[uid(154)] = late
        self.store.revoked.update(late.body.documents)
        with self.assertRaises(PermissionError):
            await reviewed_pleading(self.store, draft, self.bindings)

    async def test_reauthorize_every_relation_and_entity_after_review(
        self,
    ) -> None:
        draft = await prepare_pleading(self.store, self.selection)
        for key, row in self.store.rows.items():
            with self.subTest(symbol=row.definition.symbol):
                store = Records()
                store.rows[key] = row.model_copy(update={"revision": 2})
                with self.assertRaises(ValueError):
                    await reviewed_pleading(store, draft, self.bindings)


class MonitoringTest(unittest.IsolatedAsyncioTestCase):
    def test_native_receipt_vocabulary(self) -> None:
        from typing import get_args

        from galadril_plugins.contentieux_administratif.litigation.calendar import (
            Kind,
            Measure,
        )

        schema = (
            files("galadril_plugins.law")
            .joinpath("ontologies/core.gol")
            .read_text()
        )

        def codes(name: str) -> set[str]:
            return set(
                schema.split("enum " + name + " {", 1)[1]
                .split("}", 1)[0]
                .replace(",", " ")
                .split()
            )

        self.assertEqual(codes("ProceduralStep"), {k.value for k in Kind})
        self.assertEqual(codes("InstructionMeasure"), set(get_args(Measure)))
        self.assertTrue(
            {"expertise", "site_visit", "witness_inquiry", "technical_opinion"}
            <= codes("InstructionMeasure")
        )

    def test_known_documents_do_not_starve_strong_attachment_leads(
        self,
    ) -> None:
        from galadril_plugins.contentieux_administratif.litigation.inquiry import (
            attachment_leads,
        )

        known = frozenset(f"prior-{i}" for i in range(24))
        queues = [
            [(f"prior-{n}", "known"), (f"prior-{n + 12}", "known")]
            + [("prior-0", "repeat")] * 3
            + [(f"new-{n}", "hit"), ("too-deep", "tail")]
            for n in range(12)
        ]
        leads = attachment_leads(queues, known)
        self.assertEqual(list(leads), [f"new-{n}" for n in range(12)])
        self.assertEqual(
            attachment_leads(
                [[("a", "hit")] * 8 + [("b", "tail")]], frozenset()
            ),
            {"a": ["hit"], "b": ["tail"]},
        )
        self.assertEqual(len(attachment_leads(queues, frozenset())), 24)
        with self.assertRaises(ValueError):
            attachment_leads(queues * 2, known)

    def test_follow_up_questions_have_distinct_slots_without_implied_reads(
        self,
    ) -> None:
        from galadril_plugins.contentieux_administratif.litigation.inquiry import (
            complementary_passages,
            passage_key,
        )

        first = ("a", "initial")
        other = ("a", "appendix")
        same = ("b", "initial")
        shared = ("c", "both")
        ledgers = frozenset({passage_key(*first)})
        queues = (
            (first, shared, ("x", "less relevant")),
            (first, shared, shared, other),
            (first, same),
        )
        result = complementary_passages(queues, ledgers, limit=3)
        self.assertEqual(list(result), ["c", "a", "b"])
        self.assertEqual(result["a"], ["appendix"])
        self.assertEqual(result["b"], ["initial"])
        self.assertEqual(complementary_passages(((first,),), ledgers), {})
        self.assertEqual(
            complementary_passages(((first,),), frozenset()), {"a": ["initial"]}
        )
        self.assertEqual(ledgers, {passage_key(*first)})
        self.assertEqual(
            complementary_passages(
                ((first, other, ("a", "third"), same),), frozenset(), limit=1
            ),
            {"a": ["initial", "appendix"]},
        )
        for limit in (0, 25):
            with self.assertRaises(ValueError):
                complementary_passages(queues, ledgers, limit=limit)
        with self.assertRaises(ValueError):
            complementary_passages(queues * 5, ledgers)

    def test_attachment_leads_are_not_transmission_or_support(self) -> None:
        from galadril_plugins.contentieux_administratif.litigation.inquiry import (
            AttachmentDirectory,
            PreparationRejected,
        )

        mail = ("a", "b", "c")
        docs = ("x", "y", "z", "w")
        links = {
            "x": {"a", "b"},
            "y": {"a", "foreign"},
            "z": {"foreign"},
            "private": {"b"},
            "w": {"a"},
        }
        index = AttachmentDirectory.scoped(mail, docs, links)
        self.assertEqual(index.leads({"M01"}), {"M01": ["D01", "D02", "D04"]})
        self.assertEqual(index.leads({"M02", "M03"}), {"M02": ["D01"]})
        self.assertEqual(index.leads({"D02"}), {})
        delivered = {"M01", "M03", "D01", "D04"}
        before = set(delivered)
        self.assertEqual(
            index.review({"M01", "M03"}, delivered, {"D04"}),
            {
                "M01": {
                    "D01": "delivered_only",
                    "D02": "unread",
                    "D04": "listed",
                },
                "M03": {},
            },
        )
        self.assertEqual(delivered, before)
        with self.assertRaises(PreparationRejected):
            index.review({"M02"}, delivered, set())
        with self.assertRaises(PreparationRejected):
            index.review({"M01"}, delivered, {"D02"})
        for invalid in (("a", "a"), ("x",)):
            with self.assertRaises(PreparationRejected):
                AttachmentDirectory.scoped(invalid, docs, links)

    def test_partial_production_requires_distinct_receipts(self) -> None:
        from datetime import UTC, datetime, timedelta

        from galadril_plugins.contentieux_administratif.litigation.calendar import (
            Act,
            Kind,
            detect,
            production_progress,
        )

        at = datetime(2026, 1, 1, tzinfo=UTC)
        due = at + timedelta(days=7)
        order = Act(
            event=uid(22),
            digest="a" * 64,
            kind=Kind.INQUIRY,
            at=at,
            available=at,
            due=due,
            measures=("production",),
            items=("Registre", "Annexe"),
        )
        first = Act(
            event=uid(23),
            digest="b" * 64,
            kind=Kind.RESPONSE,
            at=due,
            available=due,
            request=order.event,
            measures=("production",),
            items=("Registre",),
        )
        refused = first.model_copy(
            update={
                "kind": Kind.REFUSAL,
                "event": uid(24),
                "items": ("Annexe",),
            }
        )
        prefix = (order, first, refused)
        status = production_progress(prefix, order.event)
        self.assertEqual(status.reported, ("Registre",))
        self.assertEqual(status.refused, ("Annexe",))
        self.assertEqual(status.outstanding, ("Annexe",))
        self.assertIn(order.event, detect(prefix, due).deadlines)
        for act in (
            first,
            refused,
            first.model_copy(update={"items": ("Autre",)}),
            first.model_copy(update={"request": None, "items": order.items}),
            first.model_copy(
                update={"kind": Kind.HEARING, "request": None, "measures": ()}
            ),
        ):
            with self.assertRaises(ValueError):
                detect(
                    (
                        order,
                        act.model_copy(update={"satisfies": (order.event,)}),
                    ),
                    due,
                )
        last = first.model_copy(update={"event": uid(25), "items": ("Annexe",)})
        self.assertIn(order.event, detect((*prefix, last), due).deadlines)
        complete = last.model_copy(update={"satisfies": (order.event,)})
        self.assertFalse(detect((*prefix, complete), due).deadlines)
        self.assertEqual(
            production_progress((*prefix, complete), order.event).refused,
            ("Annexe",),
        )
        self.assertEqual(
            production_progress((*prefix, complete), order.event).outstanding,
            (),
        )

    async def test_judgment_review_pins_the_decision_and_released_passages(
        self,
    ) -> None:
        from dataclasses import replace
        from datetime import UTC, datetime

        from galadril_plugins.contentieux_administratif.litigation.calendar import (
            JudgmentSections,
            Kind,
            Notice,
            detect,
        )
        from galadril_plugins.contentieux_administratif.litigation.conditions import (
            Source,
        )
        from galadril_plugins.contentieux_administratif.litigation.exchange import (
            identifier,
        )
        from galadril_plugins.contentieux_administratif.litigation.incidents import (
            Acknowledgment,
            Alert,
            Decision,
            Finding,
            JudgmentReview,
            Revision,
        )
        from galadril_plugins.contentieux_administratif.litigation.monitor import (
            CabinetScope,
            Incoming,
            admit,
            restore_history,
        )

        at = datetime(2026, 5, 1, tzinfo=UTC)
        scope = CabinetScope(
            case=uid(1), proceeding=uid(2), party=uid(5), side="claimant"
        )
        store = Records()
        writer = MemoryWriter(store)
        store.rows[uid(90)] = record(
            90,
            "JudicialDecision",
            kind="judgment",
            date="2026-04-29",
            disposition="Article 1er. Rejet.",
        )
        store.rows[uid(91)] = edge(
            91, "ProceedingDecisions", source=2, target=90
        )
        sections = JudgmentSections(
            visas="Vu la requête.",
            reasons="Le refus est fondé.",
            disposition="Article 1er. Rejet.",
        )
        notice = Notice(
            kind=Kind.JUDGMENT,
            at=at,
            available=at,
            decision=uid(90),
            judgment_sections=sections,
        )
        item = Incoming(
            reference="r1",
            notice=notice,
            projection="Vu la requête. Le refus est fondé. Article 1er. Rejet.",
        )
        for bad in (
            "Le refus est fondé. Article 1er. Rejet.",
            "Le refus est fondé. Vu la requête. Article 1er. Rejet.",
        ):
            with self.assertRaises(ValueError):
                await admit(
                    store, writer, scope, replace(item, projection=bad), at
                )
        with self.assertRaises(ValueError):
            alt = sections.model_copy(update={"disposition": "Annulation."})
            await admit(
                store,
                writer,
                scope,
                replace(
                    item,
                    notice=notice.model_copy(update={"judgment_sections": alt}),
                    projection="Vu la requête. Le refus est fondé. Annulation.",
                ),
                at,
            )
        self.assertEqual(writer.sequence, 100)
        receipt = await admit(store, writer, scope, item, at)
        self.assertEqual(receipt.act.decision_revision, 1)
        law = Source(
            identifier="TEST-001",
            version="2025-01-02",
            passage="pt 2",
            kind="judgment",
            verification="checked",
            scope="relevant",
            position="supports",
        )
        finding = Finding(
            status="regular",
            rule="Règle",
            conditions="Conditions",
            facts="Actes",
            uncertainty="Limites",
            benefit="Réponse",
            risk="Contrôle",
            action="Examiner",
            authorities=(law,),
            judgment=JudgmentReview(
                visas="Vus",
                reasons="Réponse",
                operative_part="Rejet",
                relief="Rejet",
                operative_grounds="Réponse",
                branches_and_arguments="Motif",
                procedural_objections="Aucune",
                merits="Vérifier",
                response_to_appeal="Soutenir",
            ),
        )
        finding.verify(receipt.act, frozenset((law,)), has_previous=True)
        short = receipt.act.model_copy(
            update={
                "judgment_sections": JudgmentSections(
                    disposition="Article 1er. Rejet."
                )
            }
        )
        with self.assertRaises(ValueError):
            finding.verify(short, frozenset((law,)), has_previous=True)
        finding.model_copy(update={"status": "potential"}).verify(
            short, frozenset((law,)), has_previous=True
        )
        revision = Revision(
            trigger=receipt.act,
            prior=(),
            submitted=(),
            finding=finding,
            history_digest=identifier(
                "instance/history/1", "", receipt.act.model_dump(mode="json")
            ),
            calendar=detect((receipt.act,), at),
            decision=Decision(
                strategy="Relecture",
                alerts=(Alert(role="appel", message="Examiner"),),
            ),
            acknowledgments=(Acknowledgment(impact="Contrôle"),),
            tasks=("audit",),
        )
        store.rows[uid(93)] = record(
            93,
            "Position",
            relief="Suivi privé",
            argument=revision.model_dump_json(),
        )
        store.rows[uid(94)] = edge(
            94, "CasePositions", source=1, target=93, party=5, proceeding=2
        )
        self.assertEqual(
            await restore_history(store, scope, (uid(93),), at), (receipt.act,)
        )
        store.rows[uid(90)] = store.rows[uid(90)].model_copy(
            update={"revision": 2}
        )
        with self.assertRaises(ValueError):
            await restore_history(store, scope, (uid(93),), at)

    async def test_native_procedural_receipts_and_decision_are_distinct(
        self,
    ) -> None:
        from datetime import UTC, datetime, timedelta

        from galadril_plugins.contentieux_administratif.litigation.calendar import (
            Kind,
            Notice,
        )
        from galadril_plugins.contentieux_administratif.litigation.monitor import (
            CabinetScope,
            Incoming,
            admit,
        )

        store = Records()
        writer = MemoryWriter(store)
        scope = CabinetScope(
            case=uid(1), proceeding=uid(2), party=uid(5), side="claimant"
        )
        base = datetime(2026, 1, 1, 10, tzinfo=UTC)
        listed = base + timedelta(days=20)
        held = listed + timedelta(days=7)
        now = held + timedelta(days=9)
        store.rows[uid(90)] = record(
            90,
            "JudicialDecision",
            kind="judgment",
            date="2026-02-05",
            disposition="Article 1er. Rejet.",
        )
        store.rows[uid(91)] = edge(
            91, "ProceedingDecisions", source=2, target=90
        )
        entries = (
            Notice(
                kind=Kind.MOTION,
                at=base,
                available=base,
                measures=("production",),
                items=("Registre",),
            ),
            Notice(
                kind=Kind.INQUIRY,
                at=base,
                available=base,
                due=listed,
                measures=("production",),
                items=("Registre",),
            ),
            Notice(kind=Kind.SUMMONS, at=base, available=base, hearing=listed),
            Notice(
                kind=Kind.POSTPONE,
                at=base,
                available=base,
                previous_hearing=listed,
                hearing=held,
            ),
            Notice(
                kind=Kind.OPINION_NOTICE,
                at=listed,
                available=listed,
                hearing=held,
                rapporteur_direction="Annulation proposée",
            ),
            Notice(kind=Kind.HEARING, at=held, available=held),
            Notice(
                kind=Kind.OPINION,
                at=held,
                available=held,
                rapporteur_summary="Motif de procédure",
                rapporteur_proposal="Annulation et réexamen",
            ),
            Notice(kind=Kind.JUDGMENT, at=now, available=now, decision=uid(90)),
        )
        saved: list[dict[str, JsonValue]] = []
        incoming = tuple(
            Incoming(reference=str(i), notice=n, projection="Acte vérifié")
            for i, n in enumerate(entries)
        )
        events: list[str] = []
        for item in incoming:
            received = await admit(store, writer, scope, item, now)
            self.assertEqual(
                await admit(store, writer, scope, item, now), received
            )
            events.append(received.act.event)
            saved.append(dict(store.rows[received.act.event].body.fields))
        self.assertEqual(saved[0]["step"], "motion")
        self.assertEqual(saved[1]["measures"], ["production"])
        self.assertEqual(saved[1]["items"], ["Registre"])
        self.assertNotIn("deadline_at", saved[0])
        self.assertEqual(saved[1]["deadline_at"], listed.isoformat())
        self.assertEqual(saved[2]["hearing_at"], listed.isoformat())
        self.assertEqual(saved[3]["previous_hearing_at"], listed.isoformat())
        self.assertEqual(saved[3]["hearing_at"], held.isoformat())
        self.assertEqual(saved[5]["hearing_state"], "held")
        self.assertEqual(saved[5]["hearing_at"], held.isoformat())
        self.assertEqual(
            saved[4]["rapporteur_direction"], "Annulation proposée"
        )
        self.assertNotIn("rapporteur_summary", saved[4])
        self.assertEqual(saved[6]["rapporteur_summary"], "Motif de procédure")
        self.assertEqual(
            saved[6]["rapporteur_proposal"], "Annulation et réexamen"
        )
        self.assertNotIn("disposition", saved[6])
        self.assertTrue(
            any(
                r.body.roles.get("decision") == (uid(90),)
                and r.body.roles.get("target") == (events[-1],)
                for r in store.rows.values()
            )
        )
        with self.assertRaises(ValueError):
            await admit(
                store,
                writer,
                scope,
                Incoming(
                    reference="2",
                    notice=entries[2].model_copy(update={"hearing": held}),
                    projection="Acte vérifié",
                ),
                now,
            )
        with self.assertRaises(ValueError):
            Notice(
                kind=Kind.MOTION,
                at=base,
                available=base,
                due=held,
                measures=("formal_notice",),
            )
        with self.assertRaises(ValueError):
            Notice(
                kind=Kind.OPINION_NOTICE,
                at=base,
                available=base,
                rapporteur_summary="Prématuré",
            )
        with self.assertRaises(ValueError):
            Notice(
                kind=Kind.OPINION_WAIVER,
                at=base,
                available=base,
                rapporteur_direction="Rejet",
            )
        reply = Notice(
            kind=Kind.RESPONSE,
            at=now,
            available=now,
            request=events[1],
            measures=("production",),
            items=("Registre",),
        )
        answer = Incoming(
            reference="response", notice=reply, projection="Registre produit"
        )
        replied = await admit(store, writer, scope, answer, now)
        self.assertEqual(
            await admit(store, writer, scope, answer, now), replied
        )
        self.assertEqual(
            (await admit(store, writer, scope, incoming[1], now)).act.event,
            events[1],
        )
        self.assertTrue(
            any(
                r.body.roles.get("request") == (events[1],)
                and r.body.roles.get("target") == (replied.act.event,)
                for r in store.rows.values()
            )
        )
        for invalid in (events[2], events[6], uid(90)):
            with self.assertRaises(ValueError):
                await admit(
                    store,
                    writer,
                    scope,
                    Incoming(
                        reference="invalid",
                        notice=reply.model_copy(update={"request": invalid}),
                        projection="Réponse",
                    ),
                    now,
                )
        del store.rows[uid(91)]
        with self.assertRaises(ValueError):
            await admit(store, writer, scope, incoming[-1], now)

    async def test_receipt_not_drafting_triggers_private_review_and_reuse(
        self,
    ) -> None:
        from datetime import UTC, datetime
        from hashlib import sha256

        from galadril_plugin_sdk.scribe import (
            Question,
            TaskGraph,
            TaskResult,
            TaskSpec,
        )
        from galadril_plugins.contentieux_administratif.litigation.calendar import (
            Act,
            Kind,
        )
        from galadril_plugins.contentieux_administratif.litigation.incidents import (
            Acknowledgment,
            Alert,
            Decision,
            Finding,
        )
        from galadril_plugins.contentieux_administratif.litigation.monitor import (
            CabinetScope,
            Receipt,
        )

        class Revocable(Records):
            revoke_cached = False

            def revoke_trigger(self) -> None:
                self.rows[uid(71)] = self.rows[uid(71)].model_copy(
                    update={"state": "revoked"}
                )

            async def search(
                self, query: InstanceSearch
            ) -> tuple[Instance, ...]:
                rows = await super().search(query)
                if self.revoke_cached and query.symbol == "Position" and rows:
                    self.revoke_trigger()
                return rows

        store = Revocable()
        writer = MemoryWriter(store)
        at = datetime(2026, 1, 1, tzinfo=UTC)
        scope = CabinetScope(
            case=uid(1), proceeding=uid(2), party=uid(5), side="claimant"
        )
        act = Act(
            event=uid(71),
            at=at,
            available=at,
            kind=Kind.REGULARIZE,
            digest=sha256(b"Invitation").hexdigest(),
        )
        store.rows[uid(71)] = record(
            71,
            "TimelineEntry",
            kind="notification",
            description="Invitation",
            occurred_on="2026-01-01",
            receipt_on="2026-01-01",
        )
        store.rows[uid(72)] = edge(
            72, "CaseTimeline", source=1, target=71, recipient=5, proceeding=2
        )
        receipt = Receipt(act=act, projection="Invitation")
        calls: list[TaskSpec] = []
        from galadril_plugins.contentieux_administratif.litigation.incidents import (
            InstructionPlan,
        )

        plan = InstructionPlan(
            measures=("production", "hearing_schedule"),
            reason="Analyse privée du suivi",
            checks="Délai et pièces à confirmer",
        )
        alternative = InstructionPlan(
            measures=("hearing_list",),
            reason="Vérifier le rôle",
            checks="Audience concernée",
        )
        with self.assertRaises(ValueError):
            InstructionPlan(
                measures=("formal_notice", "formal_notice"),
                reason="Sans doublon",
                checks="Compétence",
            )
        finding = Finding(
            initiative=plan,
            status="potential",
            rule="À vérifier",
            conditions="Notification",
            facts="Acte reçu",
            uncertainty="Annexe inconnue",
            benefit="Compléter",
            risk="Rejet",
            action="Vérifier le mandat",
        )
        decision = Decision(
            strategy="Obtenir le mandat",
            alerts=(Alert(role="faits", message="Localiser le mandat"),),
        )

        revoke_after = ""
        malformed = False

        async def run(spec: TaskSpec) -> TaskResult:
            calls.append(spec)
            if spec.role == revoke_after:
                store.revoke_trigger()
                if malformed:
                    return TaskResult(id=spec.id, content="invalid")
            value = (
                finding
                if spec.role == "suivi-instance"
                else decision
                if spec.role == "coordination"
                else Acknowledgment(impact="Vérifier", initiative=alternative)
            )
            return TaskResult(id=spec.id, content=value.model_dump_json())

        class Graph:
            @property
            def results(self) -> dict[str, TaskResult]:
                return {}

            @property
            def waiting(self) -> dict[str, float]:
                return {}

            async def run(self, spec: TaskSpec) -> TaskResult:
                return await run(spec)

            async def run_many(
                self, specs: tuple[TaskSpec, ...]
            ) -> tuple[TaskResult, ...]:
                raise AssertionError

            async def investigate(
                self,
                questions: tuple[Question, ...],
                workers: dict[str, tuple[str, ...]],
                *,
                coordinator_calls: int = 0,
            ) -> tuple[TaskResult, ...]:
                raise AssertionError

        from galadril_plugins.contentieux_administratif.litigation.tools import (
            tools,
        )

        cabinet = tools()
        graph: TaskGraph = Graph()

        async def follow(r: Receipt = receipt) -> Instance:
            return await cabinet.on_receipt(graph, store, writer, scope, r, at)

        with self.assertRaises(ValueError):
            await follow(replace(receipt, projection="Analyse adverse"))
        self.assertFalse(calls)
        filings = {
            key
            for key, row in store.rows.items()
            if row.definition.symbol == "Filing"
        }
        trigger = store.rows[uid(71)]
        dispatch = ("suivi-instance", "coordination", "faits")
        for index, revoke_after in enumerate(dispatch):
            for malformed in (False, True):
                with self.subTest(stage=revoke_after, retry=malformed):
                    with self.assertRaisesRegex(ValueError, "Source changed"):
                        await follow()
                    self.assertEqual(
                        tuple(call.role for call in calls),
                        dispatch[: index + 1],
                    )
                    self.assertEqual(writer.sequence, 100)
                store.rows[uid(71)] = trigger
                calls.clear()
        revoke_after = ""
        result = await follow()
        self.assertEqual(result.definition.symbol, "Position")
        self.assertEqual(await follow(), result)
        store.revoke_cached = True
        with self.assertRaisesRegex(ValueError, "Source changed"):
            await follow()
        store.rows[uid(71)] = trigger
        store.revoke_cached = False
        # Replaying a receipt must not suppress a filing role, even on a cache hit.
        original = store.rows[uid(72)]
        store.rows[uid(72)] = edge(
            72,
            "CaseTimeline",
            source=1,
            target=71,
            recipient=5,
            proceeding=2,
            filing=3,
        )
        with self.assertRaises(ValueError):
            await follow()
        store.rows[uid(73)] = original
        with self.assertRaises(ValueError):
            await follow()
        del store.rows[uid(73)]
        store.rows[uid(72)] = original
        options = await cabinet.instruction_options(
            store, scope, result.instance_id, at
        )
        self.assertEqual(
            options, {"suivi-instance": plan, "faits": alternative}
        )
        with self.assertRaises(ValueError):
            await cabinet.instruction_options(
                store,
                scope.model_copy(update={"party": uid(6), "side": "defendant"}),
                result.instance_id,
                at,
            )
        self.assertEqual(
            filings,
            {
                key
                for key, row in store.rows.items()
                if row.definition.symbol == "Filing"
            },
        )
        self.assertEqual(
            [s.role for s in calls], ["suivi-instance", "coordination", "faits"]
        )
        self.assertNotIn("Secret title", calls[0].prompt)
        self.assertNotIn("Secret analysis", calls[0].prompt)
        self.assertEqual(
            calls[0].skill_ids.count(
                "contentieux_administratif.skill.suivi-instance"
            ),
            1,
        )
        store.rows[uid(71)] = store.rows[uid(71)].model_copy(
            update={"state": "revoked"}
        )
        with self.assertRaises((ValueError, PermissionError)):
            await follow()
        with self.assertRaises((ValueError, PermissionError)):
            await cabinet.instruction_options(
                store, scope, result.instance_id, at
            )
        self.assertEqual(len(calls), 3)
        from galadril_plugins.contentieux_administratif.litigation.calendar import (
            Notice,
        )
        from galadril_plugins.contentieux_administratif.litigation.monitor import (
            Incoming,
        )

        packet = Incoming(
            notice=Notice(kind=Kind.INQUIRY, at=at, available=at),
            projection="Demande de précision",
            reference="ref-1",
        )

        async def deliver(item: Incoming) -> Instance:
            return await cabinet.accept(graph, store, writer, scope, item, at)

        with self.assertRaises(ValueError):
            await deliver(
                replace(
                    packet,
                    notice=Notice(
                        kind=Kind.INQUIRY, at=at, available=at.replace(day=2)
                    ),
                )
            )
        initial = await deliver(packet)
        self.assertEqual(initial, await deliver(packet))
        with self.assertRaises(ValueError):
            await deliver(replace(packet, projection="Altération"))
        self.assertEqual(len(calls), 6)
        issued = replace(
            packet,
            reference="ref-2",
            notice=Notice(
                kind=Kind.INQUIRY,
                at=at,
                available=at,
                due=at.replace(day=4),
                measures=("production",),
            ),
        )
        order = await deliver(issued)
        prefix = await cabinet.restore_history(
            store, scope, (order.instance_id,), at
        )
        self.assertEqual(prefix[0].due, at.replace(day=4))
        response = replace(
            packet,
            reference="ref-3",
            projection="Registre produit",
            history=prefix,
            notice=Notice(
                kind=Kind.RESPONSE,
                at=at,
                available=at,
                request=prefix[0].event,
                satisfies=(prefix[0].event,),
                measures=("production",),
            ),
        )
        answered = await deliver(response)
        keys = (order.instance_id, answered.instance_id)
        restored = await cabinet.restore_history(store, scope, keys, at)
        self.assertEqual(restored[1].satisfies, (prefix[0].event,))
        for wrong in (keys[::-1], keys[1:], keys + keys):
            with self.assertRaises(ValueError):
                await cabinet.restore_history(store, scope, wrong, at)
        with self.assertRaises(ValueError):
            await cabinet.restore_history(
                store, scope, keys, at.replace(year=2025)
            )
        first = await cabinet.restore_history(
            store, scope, (initial.instance_id,), at
        )
        unrelated = await deliver(
            replace(packet, reference="ref-4", history=first)
        )
        ordered = (initial.instance_id, unrelated.instance_id)
        self.assertEqual(
            len(await cabinet.restore_history(store, scope, ordered, at)), 2
        )
        for missing in (ordered[1:], ordered[::-1]):
            with self.assertRaises(ValueError):
                await cabinet.restore_history(store, scope, missing, at)
        store.rows[prefix[0].event] = store.rows[prefix[0].event].model_copy(
            update={"state": "revoked"}
        )
        with self.assertRaises((ValueError, PermissionError)):
            await cabinet.restore_history(store, scope, keys, at)
        self.assertEqual(len(calls), 15)

        class Clerk(MemoryWriter):
            async def entity(
                self,
                symbol: str,
                *,
                documents: tuple[str, ...] = (),
                **fields: JsonValue,
            ) -> Instance:
                if symbol != "TimelineEntry":
                    return await super().entity(
                        symbol, documents=documents, **fields
                    )
                return self.append(
                    record(self.sequence, symbol).model_copy(
                        update={
                            "body": InstanceBody(
                                fields=fields, documents=documents
                            )
                        }
                    )
                )

        from galadril_plugins.contentieux_administratif.litigation.monitor import (
            admit,
        )

        writer = Clerk(store)
        writer.sequence = max(UUID(k).int for k in store.rows) + 1
        filing = store.rows[uid(3)]
        stored = filing.model_copy(
            update={
                "revision": 4,
                "body": InstanceBody(
                    fields=filing.body.fields, documents=("a" * 32,)
                ),
            }
        )
        store.rows[uid(3)] = stored
        lodged = Incoming(
            notice=Notice(
                kind=Kind.COMMUNICATION, at=at, available=at, court_copy=uid(3)
            ),
            projection="Copie communiquée",
            reference="ref-5",
        )
        issued_copy = await admit(store, writer, scope, lodged, at)
        assessment = await deliver(lodged)
        self.assertEqual(await follow(issued_copy), assessment)
        selection = (assessment.instance_id,)
        self.assertEqual(
            await cabinet.restore_history(store, scope, selection, at),
            (issued_copy.act,),
        )
        self.assertEqual(issued_copy.act.court_copy_revision, 4)
        self.assertNotIn("court_copy_revision", act.model_dump())
        invoked = len(calls)
        unpinned = issued_copy.act.model_copy(
            update={"court_copy_revision": None}
        )
        with self.assertRaises(ValueError):
            await follow(replace(issued_copy, act=unpinned))
        store.rows[uid(3)] = stored.model_copy(update={"revision": 5})
        with self.assertRaises(ValueError):
            await cabinet.restore_history(store, scope, selection, at)
        with self.assertRaises(ValueError):
            await follow(issued_copy)
        with self.assertRaises(ValueError):
            await cabinet.instruction_options(
                store, scope, assessment.instance_id, at
            )
        self.assertEqual(len(calls), invoked)
        fresh = await deliver(lodged)
        self.assertNotEqual(fresh.instance_id, assessment.instance_id)
        self.assertGreater(len(calls), invoked)
        store.revoked.add("a" * 32)
        with self.assertRaises(PermissionError):
            await cabinet.restore_history(
                store, scope, (fresh.instance_id,), at
            )


if __name__ == "__main__":
    unittest.main()
