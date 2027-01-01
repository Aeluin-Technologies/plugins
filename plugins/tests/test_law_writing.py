"""Preserve private argument reviews and concise public filings across revisions."""

import unittest

from galadril_plugins.law.strategy import (
    Assessment,
    Objection,
    Prior,
    SelectionReview,
)
from galadril_plugins.law.writing import FilingText, Ground, Passage


def ground(text: str) -> Ground:
    return Ground(heading="Accès à la salle", paragraphs=(Passage(text=text),))


class ReviewTest(unittest.TestCase):
    def test_risk_register_is_complete_and_stays_out_of_public_prose(
        self,
    ) -> None:
        from galadril_plugins.law.strategy import Risk

        adverse = Risk(
            finding="La copie disponible est incomplète.",
            evidence=("Original du registre, p. 6",),
            impact="Le dépôt reste incertain.",
            communication="Aucune demande du juge constatée.",
        )
        item = Assessment(
            key="copy",
            change="initial",
            use="internal",
            reason="Contrôler le registre.",
            risk=adverse,
        )
        point = Assessment(
            key="public",
            change="initial",
            use="support",
            reason="Réponse ciblée.",
            ground=ground("Le reçu identifie l’envoi."),
        )
        plan = SelectionReview(assessments=(item, point))
        options = frozenset({"public"})
        for value in (
            adverse.finding,
            *adverse.evidence,
            adverse.impact,
            adverse.communication,
        ):
            self.assertIn(value, plan.confidential_note())
            self.assertNotIn(
                value,
                plan.select(
                    (), {}, recapitulate=False, approved_support=options
                ).encode(),
            )
        for requested in (frozenset({"other"}), frozenset({"copy", "other"})):
            with self.assertRaises(ValueError):
                plan.select(
                    (),
                    {},
                    recapitulate=False,
                    approved_support=options,
                    known_risks=requested,
                )
        leak = point.model_copy(update={"ground": ground(adverse.finding)})
        with self.assertRaises(ValueError):
            SelectionReview(assessments=(item, leak)).select(
                (), {}, recapitulate=False, approved_support=options
            )
        with self.assertRaises(ValueError):
            Assessment(
                key="risk",
                change="initial",
                use="support",
                risk=adverse,
                reason="Utile",
                ground=ground("Texte."),
            )
        reply = Assessment(
            key="copy",
            change="initial",
            use="duty",
            risk=adverse,
            reason="Répondre à la mesure demandée.",
            procedure="Production ordonnée au dossier.",
            ground=ground(adverse.finding),
        )
        required = SelectionReview(assessments=(reply,))
        with self.assertRaises(ValueError):
            required.select((), {}, recapitulate=False)
        self.assertIn(
            adverse.finding,
            required.select(
                (),
                {},
                recapitulate=False,
                known_risks=frozenset({"copy"}),
                approved_duties=frozenset({"copy"}),
            ).encode(),
        )

    def test_writer_cannot_unilaterally_declare_a_duty(self) -> None:
        plan = SelectionReview(
            assessments=(
                Assessment(
                    key="order",
                    change="initial",
                    use="duty",
                    procedure="Injonction à vérifier.",
                    reason="Point à traiter.",
                    ground=ground("Réponse."),
                ),
            )
        )
        with self.assertRaises(ValueError):
            plan.select((), {}, recapitulate=False)
        self.assertEqual(
            len(
                plan.select(
                    (),
                    {},
                    recapitulate=False,
                    approved_duties=frozenset({"order"}),
                ).grounds
            ),
            1,
        )

    def test_new_response_is_not_an_independent_ground(self) -> None:
        reply = ground("Réponse à la demande nouvellement formulée.")

        def answer(text: Ground) -> Assessment:
            return Assessment(
                key="reply",
                change="new",
                use="answer",
                objection=Objection(filing="brief", page=2),
                reason="Demande absente de la requête.",
                procedure="Réponse aux seules conclusions adverses.",
                ground=text,
            )

        pending = SelectionReview(assessments=(answer(reply),))
        public = pending.select((), {"brief": 2}, recapitulate=False)
        self.assertFalse(public.grounds[0].new)
        self.assertEqual(pending.private_positions()[0]["relief"], "new")
        with self.assertRaisesRegex(ValueError, "new ground"):
            answer(reply.model_copy(update={"new": True}))

    def test_authorized_inventory_does_not_establish_page_delivery(
        self,
    ) -> None:
        from uuid import UUID

        from galadril_plugins.law.writing import Narrative, Page

        own = Page(exhibit=str(UUID(int=1)), page=2)
        previous = Page(
            exhibit=str(UUID(int=2)), filing=str(UUID(int=3)), page=1
        )
        fact = Narrative(
            text="Le courrier a été reçu [p1].",
            pages=(own,),
            events=(str(UUID(int=4)),),
        )
        proof = Passage(
            text="La réserve porte sur la réception [p1].", pages=(previous,)
        )
        public = FilingText(
            narrative=(fact,),
            grounds=(Ground(heading="Portée", paragraphs=(proof,)),),
        )
        self.assertEqual(
            public.unconsulted(frozenset()), frozenset({own, previous})
        )
        self.assertFalse(public.unconsulted(frozenset({own, previous})))
        for missing in (own, previous):
            for substitute in (
                missing.model_copy(update={"page": 5}),
                missing.model_copy(update={"filing": str(UUID(int=9))}),
                missing.model_copy(update={"exhibit": str(UUID(int=7))}),
            ):
                receipts = frozenset({own, previous, substitute}) - {missing}
                self.assertEqual(
                    public.unconsulted(receipts), frozenset({missing})
                )

    def test_preserve_unchanged_points_without_reprinting_in_a_reply(
        self,
    ) -> None:
        previous = Prior(
            key="old", ground=ground("Premier développement."), revision=3
        )
        response = ground("Le nouvel horaire demeure insuffisant.")
        hidden = Assessment(
            key="risk",
            change="initial",
            use="internal",
            reason="Faiblesse non invoquée. Étudier un nouvel examen.",
        )
        keep = Assessment(
            key="old",
            change="maintain",
            use="support",
            reason="Aucune prémisse touchée.",
            revision=3,
        )
        reply = Assessment(
            key="later",
            change="initial",
            use="answer",
            reason="Horaire modifié.",
            objection=Objection(filing="brief", page=4),
            ground=response,
        )
        proposal = SelectionReview(assessments=(hidden, keep, reply))
        public = proposal.select((previous,), {"brief": 4}, recapitulate=False)
        self.assertEqual(public.grounds, (response,))
        self.assertNotIn("Faiblesse", public.encode())
        self.assertEqual(FilingText.decode(public.encode()), public)
        self.assertEqual(
            proposal.select(
                (previous,), {"brief": 4}, recapitulate=True
            ).grounds,
            (previous.ground, response),
        )
        self.assertIn(
            "Faiblesse", proposal.private_positions()[0]["counterargument"]
        )
        for earlier, served in (
            ((), {"brief": 4}),
            ((previous,), {}),
            ((previous,), {"brief": 3}),
        ):
            with self.assertRaises(ValueError):
                proposal.select(earlier, served, recapitulate=False)
        with self.assertRaises(ValueError):
            proposal.select(
                (previous.model_copy(update={"revision": 4}),),
                {"brief": 4},
                recapitulate=False,
            )

    def test_confidential_concession_never_becomes_a_public_answer(
        self,
    ) -> None:
        for use in ("answer", "internal"):
            with self.assertRaises(ValueError):
                Assessment(
                    key="risk",
                    change="initial",
                    use=use,
                    reason="Vérifier",
                    ground=ground("Grief jamais soulevé."),
                )
        for change in ("withdraw", "new", "reformulate"):
            with self.assertRaises(ValueError):
                Assessment(
                    key="a",
                    change=change,
                    use="support",
                    reason="Vérifier",
                    ground=ground("Assertion."),
                )
        with self.assertRaises(ValueError):
            SelectionReview(
                assessments=(
                    Assessment(
                        key="other",
                        change="initial",
                        use="support",
                        reason="Utile",
                        ground=ground("Réponse."),
                    ),
                )
            ).select(
                (Prior(key="old", ground=ground("Ancien."), revision=1),),
                {},
                recapitulate=False,
            )

    def test_withdrawal_and_defence_support_require_positive_choices(
        self,
    ) -> None:
        before = Prior(key="old", ground=ground("Projet."), revision=2)
        drop = Assessment(
            key="old",
            change="withdraw",
            use="internal",
            reason="Preuve contraire.",
            procedure="Après accord.",
            revision=2,
        )
        support = Assessment(
            key="law",
            change="new",
            use="support",
            reason="Argument utile.",
            procedure="Recevabilité vérifiée.",
            ground=Ground(
                heading="Portée",
                new=True,
                paragraphs=(Passage(text="Discussion."),),
            ),
        )
        proposal = SelectionReview(assessments=(drop, support))
        with self.assertRaises(ValueError):
            proposal.select((before,), {}, recapitulate=False)
        with self.assertRaises(ValueError):
            proposal.select(
                (before,),
                {},
                recapitulate=False,
                confirmed_withdrawals=frozenset({"old"}),
                approved_support=frozenset(),
            )
        chosen = proposal.select(
            (before,),
            {},
            recapitulate=False,
            confirmed_withdrawals=frozenset({"old"}),
            approved_support=frozenset({"law"}),
        )
        self.assertEqual(chosen.grounds, (support.ground,))

    def test_no_lost_or_injected_anchor_and_no_framework_code(self) -> None:
        for text in (
            "Vague [a1].",
            "||A|123||",
            "[moyen]Texte",
            r"\input{other}",
            "Texte\n\nsuite",
        ):
            with self.assertRaises(ValueError):
                Passage(text=text)
        with self.assertRaises(ValueError):
            Passage(text="Sans appui.", authorities=("CETATEXT000000000123",))
        with self.assertRaises(ValueError):
            FilingText.decode('{"format":"law.prose/1","private":"secret"}')


if __name__ == "__main__":
    unittest.main()


class CompositionTests(unittest.TestCase):
    def test_distinct_named_exhibits_keep_their_own_pages(self) -> None:
        from uuid import UUID

        from galadril_plugins.law.composition import Binder
        from galadril_plugins.law.writing import Narrative, Page

        first = Page(exhibit=str(UUID(int=4)), page=2)
        second = Page(exhibit=str(UUID(int=7)), page=5)
        plain = Page(exhibit=str(UUID(int=8)), page=3)
        event = str(UUID(int=9))
        binder = Binder(
            {("D03", 2): first, ("D07", 5): second, ("D08", 3): plain},
            {p.exhibit: (event,) for p in (first, second, plain)},
        )
        line = "Le plan [p7:5!] et le constat [p3:2!] concordent avec la photo [p8:3]."
        (fact,) = binder.narrate(line)
        self.assertEqual(
            Narrative.model_validate_json(fact.model_dump_json()), fact
        )
        self.assertEqual(fact.featured, (1, 2))
        point = binder.ground("Le plan", line, ())
        self.assertEqual(point.paragraphs[0].pages, (second, first, plain))
        self.assertEqual(point.paragraphs[0].featured, (1, 2))
        for marks in ((1, 1), (2, 4), (0, 1), (), (1,)):
            with self.subTest(marks=marks), self.assertRaises(ValueError):
                Passage(text=fact.text, pages=fact.pages, featured=marks)
        previous = Page(exhibit=first.exhibit, page=2, filing=event)
        with self.assertRaises(ValueError):
            Passage(
                text=fact.text, pages=(second, previous, plain), featured=(1, 2)
            )
        with self.assertRaises(ValueError):
            binder.narrate(line + " Voir aussi [p7:5].")
        with self.assertRaises(ValueError):
            binder.narrate(line + " Page inconnue [p7:6!].")

    def test_missing_trigger_does_not_remove_law_or_imply_certain_merits(
        self,
    ) -> None:
        from galadril_plugins.law.strategy import Inquiry, Reasoning

        key = "LEGIARTI000000000001"
        rule = Passage(
            text="Selon l’article [i1], la condition reste à apprécier.",
            authorities=(key,),
        )
        reasoning = Reasoning(
            applicability="verified",
            evidence="missing",
            operative="conditional",
            merits="reserved",
            qualification="Date non démontrée",
            incidence="Délai non calculable",
            rule=1,
            facts=1,
            proof=1,
            effect=1,
        )
        point = Assessment(
            key="time",
            change="initial",
            use="support",
            strength="serious",
            reason="Point à discuter",
            ground=Ground(heading="Délai", paragraphs=(rule,)),
            instruction_target="Registre de remise",
            reasoning=reasoning,
        )
        review = SelectionReview(assessments=(point,))
        review.check_reasoning({"time": frozenset({key})})
        with self.assertRaises(ValueError):
            review.check_reasoning(
                {"time": frozenset({"LEGIARTI000000000002"})}
            )
        with self.assertRaises(ValueError):
            review.model_copy(
                update={
                    "assessments": (point.model_copy(update={"ground": None}),)
                }
            ).check_reasoning({"time": frozenset({key})})
        with self.assertRaises(ValueError):
            review.model_copy(
                update={
                    "assessments": (
                        point.model_copy(update={"strength": "established"}),
                    )
                }
            ).check_reasoning({})
        request = Ground(
            heading="Sur la mesure d’instruction", paragraphs=(rule,)
        )
        inquiry = Inquiry(
            holder="Service",
            indications="Courrier daté",
            incidence="Date de notification",
            reason="Seul le service détient le registre",
            choice="request",
            request=request,
        )
        proposal = SelectionReview(
            assessments=(point.model_copy(update={"inquiry": inquiry}),)
        )
        with self.assertRaises(ValueError):
            proposal.select(
                (), {}, recapitulate=False, approved_support=frozenset({"time"})
            )
        projected = proposal.select(
            (),
            {},
            recapitulate=False,
            approved_support=frozenset({"time"}),
            approved_inquiries=frozenset({"time"}),
        )
        self.assertEqual(projected.grounds[-1], request)
        self.assertNotIn(inquiry.reason, projected.encode())

    def test_inline_legal_links_suppress_only_the_same_end_references(
        self,
    ) -> None:
        from galadril_plugins.contentieux_administratif.pleadings.prose import (
            project_paragraph,
        )

        labels = {
            "art. R. 10 du CJA": "LEGIARTI000000000001",
            "art. R. 11 du CJA": "LEGIARTI000000000002",
            "CE, 1er juin 2000, Exemple": "CETATEXT000000000003",
        }
        for text in (
            "Aux termes de l’article [i1], « exemple » [a1] [a2] [a3].",
            "Selon [i1] [i2], la condition est remplie [a1] [a2] [a3].",
            "La décision [i3] éclaire les textes ([a3]) [a1] [a2].",
        ):
            passage = Passage(text=text, authorities=tuple(labels.values()))
            body = FilingText(
                grounds=(Ground(heading="Exemple", paragraphs=(passage,)),)
            )
            self.assertEqual(FilingText.decode(body.encode()), body)
            rendered = project_paragraph(passage, {}, labels, set(), set())
            for key in labels.values():
                self.assertEqual(rendered.count(key), 1)
            self.assertNotIn("()", rendered)
            self.assertNotIn(
                " (||",
                rendered.split(", ||Q|")[0]
                .split(" éclaire")[0]
                .split(", la")[0],
            )
        for bad in ("« [i1] »", "Le [i2]", "Selon [i1] et [i1]"):
            with self.assertRaises(ValueError):
                Passage(text=bad, authorities=(next(iter(labels.values())),))

    def test_scoped_anchors_and_paragraph_boundaries(self) -> None:
        from uuid import UUID

        from galadril_plugins.law.composition import Binder
        from galadril_plugins.law.writing import Page

        page = Page(exhibit=str(UUID(int=4)), page=2)
        event = str(UUID(int=9))
        law = "LEGIARTI000000000001"
        binder = Binder({("D03", 2): page}, {page.exhibit: (event,)})
        facts = binder.narrate("Un refus est intervenu [p3:2].")
        self.assertEqual(facts[0].events, (event,))
        point = binder.ground(
            "Le refus",
            "Selon le texte [a1].\n\nLa pièce le confirme [p3:2].",
            (law,),
        )
        self.assertEqual(len(point.paragraphs), 2)
        self.assertEqual(point.paragraphs[1].pages, (page,))
        self.assertEqual(point.paragraphs[0].authorities, (law,))
        (focus,) = binder.narrate("Le registre [p3:2!] l’établit.")
        self.assertEqual(
            (focus.featured, focus.text, focus.pages),
            (1, "Le registre [p1] l’établit.", (page,)),
        )
        with self.assertRaises(ValueError):
            binder.narrate("Page sans reçu [p3:7!].")
        with self.assertRaises(ValueError):
            binder.narrate("Deux appuis [p3:2!] et [p3:2!].")
        with self.assertRaises(ValueError):
            Passage(text="Sans pièce.", featured=1)
        for text in (
            "Sans source.",
            "Autre page [p3:1].",
            "Sans page [p3].",
            "Autre pli [p2:2].",
        ):
            with self.assertRaises(ValueError):
                binder.narrate(text)
        with self.assertRaises(ValueError):
            binder.ground("Le refus", "Sans autorité.", (law,))
