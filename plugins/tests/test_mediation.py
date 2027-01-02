"""Exercise confidential instructions from a court notice to the public letter."""

import unittest
from datetime import UTC, date, datetime, timedelta

from galadril_plugin_sdk.instances import Instance, InstanceBody
from galadril_plugin_sdk.scribe import Question, TaskResult, TaskSpec
from galadril_plugins.contentieux_administratif.litigation.calendar import (
    Act,
    Kind,
    Notice,
    detect,
    schedule,
)
from galadril_plugins.contentieux_administratif.litigation.incidents import (
    Revision,
)
from galadril_plugins.contentieux_administratif.litigation.mediation import (
    Authorization,
)
from galadril_plugins.contentieux_administratif.litigation.monitor import (
    CabinetScope,
    Incoming,
    admit,
)
from galadril_plugins.contentieux_administratif.litigation.tools import tools
from galadril_plugins.contentieux_administratif.pleadings import (
    Selection,
    prepare_pleading,
)
from pydantic import JsonValue

from plugins.tests.test_pleadings import MemoryWriter, Records, record, uid


class Clerk(MemoryWriter):
    async def entity(
        self,
        symbol: str,
        *,
        documents: tuple[str, ...] = (),
        **fields: JsonValue,
    ) -> Instance:
        return self.append(
            record(self.sequence, symbol).model_copy(
                update={
                    "body": InstanceBody(fields=fields, documents=documents)
                }
            )
        )


AT = datetime(2026, 1, 7, 9, tzinfo=UTC)
SCOPE = CabinetScope(
    case=uid(1), proceeding=uid(2), party=uid(5), side="claimant"
)


class Review:
    """Synthetic confidential findings, deliberately different from the owner's choice."""

    def __init__(self, expected: str = "2026-01-22") -> None:
        self.expected = expected

    @property
    def results(self) -> dict[str, TaskResult]:
        return {}

    @property
    def waiting(self) -> dict[str, float]:
        return {}

    async def run(self, spec: TaskSpec) -> TaskResult:
        if spec.role == "suivi-instance":
            if self.expected not in spec.prompt:
                raise AssertionError("Missing due date")
            answer = """{"status":"potential","rule":"À vérifier","conditions":"Accord","facts":"Proposition","uncertainty":"Coût","benefit":"Délai","risk":"Retard","action":"Consulter","mediation":{"merits":"Faiblesse secrète","evidence":"Preuves faibles","objectives":"Calendrier","judgment":"Injonction incertaine","concessions":"Droits disponibles à vérifier","prospects":"Faibles","outcome":"Réexamen possible","constraints":"Urgence et coût","recommendation":"decline","reason":"Marge de négociation faible"}}"""
        elif spec.role == "coordination":
            answer = '{"strategy":"Consulter","alerts":[{"role":"procedure","message":"Délai"}]}'
        else:
            answer = '{"impact":"Revoir les échéances"}'
        return TaskResult(id=spec.id, content=answer)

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


class Monitoring(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.store = Records()
        self.writer = Clerk(self.store)

    async def test_dates_and_closure(self) -> None:
        notice = Notice(
            kind=Kind.ORDER, at=AT, available=AT, court_zone="Europe/Paris"
        )
        item = Incoming(
            "order",
            notice,
            "Par ordonnance du 7 janvier 2026, la clôture est fixée au 10 avril 2026 à 12 h 30.",
        )
        result = await admit(self.store, self.writer, SCOPE, item, AT)
        state = detect((result.act,), AT)
        self.assertEqual(
            state.candidate_closure, datetime(2026, 4, 10, 10, 30, tzinfo=UTC)
        )
        self.assertFalse(state.deadlines)
        self.assertEqual(state.scope, "open")
        self.assertEqual(
            schedule((result.act,), datetime(2026, 4, 10, 10, tzinfo=UTC))[
                0
            ].remaining_seconds,
            1800,
        )

    async def test_duration_and_missing_or_ambiguous_evidence(self) -> None:
        for index, (text, start, expected) in enumerate(
            (
                (
                    "Produire ces pièces sous quinze jours.",
                    AT,
                    date(2026, 1, 22),
                ),
                ("Répondre dans un délai de 2 semaines.", None, None),
                ("Au plus tard le 20/01/2026.", None, date(2026, 1, 20)),
                ("Au plus tard le 30 février 2026.", None, None),
                ("Pour le 18/01/2026 ou pour le 21/01/2026.", None, None),
                ("Dans les 3 jours ouvrés.", AT, None),
                ("Production souhaitée.", AT, None),
            )
        ):
            notice = Notice(
                kind=Kind.INQUIRY, at=AT, available=AT, notified_at=start
            )
            receipt = await admit(
                self.store,
                self.writer,
                SCOPE,
                Incoming(str(index), notice, text),
                AT,
            )
            with self.subTest(text=text):
                record = schedule((receipt.act,), AT)[0]
                self.assertEqual(record.day, expected)
                self.assertIsNone(record.remaining_seconds)
                self.assertTrue(record.review)
                self.assertIsNone(receipt.act.due)

    async def test_reminders_use_the_court_day_when_utc_is_still_yesterday(
        self,
    ) -> None:
        from galadril_plugins.contentieux_administratif.litigation.reminders import (
            Preferences,
        )

        release = datetime(2026, 1, 21, 23, 30, tzinfo=UTC)
        cabinet = tools()
        item = Incoming(
            "late",
            Notice(
                kind=Kind.NOTIFICATION,
                mediation="proposal",
                at=release,
                available=release,
                court_zone="Europe/Paris",
                duty="recipient",
            ),
            "Répondre au plus tard le 22 janvier 2026.",
        )
        result = await cabinet.accept(
            Review(), self.store, self.writer, SCOPE, item, release
        )
        alerts = await cabinet.reminders(
            self.store, SCOPE, (result.instance_id,), release, Preferences()
        )
        self.assertEqual({alert.on for alert in alerts}, {date(2026, 1, 22)})

    async def test_extension_requires_fresh_approval_and_keeps_proposal_date(
        self,
    ) -> None:
        cabinet = tools()
        start = Notice(
            kind=Kind.NOTIFICATION, mediation="proposal", at=AT, available=AT
        )
        initial = await cabinet.accept(
            Review(),
            self.store,
            self.writer,
            SCOPE,
            Incoming(
                "offer",
                start,
                "Répondre pour le 22 janvier 2026.",
                documents=("f" * 32,),
            ),
            AT,
        )
        history = await cabinet.restore_history(
            self.store, SCOPE, (initial.instance_id,), AT
        )
        old = Authorization(
            assessment=initial.instance_id,
            revision=initial.revision,
            choice="extend",
        )
        later = AT + timedelta(days=2)
        extension = Notice(
            kind=Kind.NOTIFICATION,
            mediation="proposal",
            at=later,
            available=later,
            replaces=history[0].event,
        )
        current = await cabinet.accept(
            Review("2026-02-03"),
            self.store,
            self.writer,
            SCOPE,
            Incoming(
                "extension",
                extension,
                "Le terme du 22 janvier 2026 est prolongé au 3 février 2026.",
                history=history,
            ),
            later,
        )
        with self.assertRaises(ValueError):
            await cabinet.draft_mediation(
                self.store, self.writer, SCOPE, old, later
            )
        approval = Authorization(
            assessment=current.instance_id,
            revision=current.revision,
            choice="clarify",
        )
        draft = await cabinet.draft_mediation(
            self.store, self.writer, SCOPE, approval, later
        )
        self.assertIn("7 janvier 2026", str(draft.body.fields["body"]))
        self.store.revoked.add("f" * 32)
        with self.assertRaises(PermissionError):
            await cabinet.draft_mediation(
                self.store, self.writer, SCOPE, approval, later
            )

    async def test_private_advice_and_public_choice(self) -> None:
        cabinet = tools()
        item = Incoming(
            "proposal",
            Notice(
                kind=Kind.NOTIFICATION,
                mediation="proposal",
                at=AT,
                available=AT,
                notified_at=AT,
            ),
            "Médiation proposée. Répondre dans un délai de quinze jours à compter de la notification.",
            documents=("f" * 32,),
        )
        assessment = await cabinet.accept(
            Review(), self.store, self.writer, SCOPE, item, AT
        )
        history = await cabinet.restore_history(
            self.store, SCOPE, (assessment.instance_id,), AT
        )
        self.assertEqual(
            schedule(history, AT + timedelta(days=5))[0].remaining_days, 10
        )
        review = Revision.model_validate_json(
            str(assessment.body.fields["argument"])
        )
        self.assertIsNotNone(review.finding.mediation)
        traces = [
            r
            for r in self.store.rows.values()
            if r.definition.symbol == "DeadlineReview"
        ]
        self.assertEqual(len(traces), 1)
        self.assertIn("quinze jours", str(traces[0].body.fields))
        self.assertNotIn("Faiblesse secrète", str(traces[0].body.fields))
        from galadril_plugins.contentieux_administratif.litigation.reminders import (
            Delivery,
            Preferences,
        )

        prefs = Preferences(offsets=(7, 3, 1), preparation_days=5)
        proposals = await cabinet.reminders(
            self.store, SCOPE, (assessment.instance_id,), AT, prefs
        )
        self.assertEqual(
            proposals,
            await cabinet.reminders(
                self.store, SCOPE, (assessment.instance_id,), AT, prefs
            ),
        )
        self.assertEqual(len(proposals), 5)
        self.assertNotIn("médiation", str(proposals))
        delivered = Delivery(key=proposals[0].key, state="delivered", at=AT)
        failed = Delivery(key=proposals[1].key, state="failed", at=AT)
        pending = await cabinet.reminders(
            self.store,
            SCOPE,
            (assessment.instance_id,),
            AT,
            prefs,
            (failed, delivered),
        )
        self.assertEqual(pending, proposals[1:])
        self.store.revoked.add("f" * 32)
        with self.assertRaises(PermissionError):
            await cabinet.reminders(
                self.store, SCOPE, (assessment.instance_id,), AT, prefs
            )
        self.store.revoked.clear()
        for choice, expected in (
            ("accept", "accord"),
            ("clarify", "préciser"),
            ("extend", "prolongation"),
            ("decline", "ne souhaite pas"),
        ):
            approval = Authorization.model_validate(
                dict(
                    assessment=assessment.instance_id,
                    revision=assessment.revision,
                    choice=choice,
                )
            )
            filing = await cabinet.draft_mediation(
                self.store, self.writer, SCOPE, approval, AT
            )
            selection = Selection(
                case_id=uid(1),
                proceeding_id=uid(2),
                filing_id=filing.instance_id,
                author_id=uid(5),
                signed_on=AT.date(),
                mediation=approval,
            )
            projected = await prepare_pleading(self.store, selection)
            self.assertEqual(projected.variables["nature"], "reponse-mediation")
            self.assertIn(expected, projected.variables["relief"])
            if choice == "decline":
                self.store.rows[filing.instance_id] = filing.model_copy(
                    update={
                        "body": filing.body.model_copy(
                            update={"documents": ("e" * 32,)}
                        )
                    }
                )
                reply = Incoming(
                    "reply",
                    Notice(
                        kind=Kind.FILING,
                        mediation="decline",
                        request=history[0].event,
                        satisfies=(history[0].event,),
                        court_copy=filing.instance_id,
                        at=AT,
                        available=AT,
                    ),
                    projected.variables["relief"],
                    history=history,
                )
                answered = await admit(
                    self.store, self.writer, SCOPE, reply, AT
                )
                self.assertFalse(schedule((*history, answered.act), AT))
                with self.assertRaises(ValueError):
                    await cabinet.draft_mediation(
                        self.store, self.writer, SCOPE, approval, AT
                    )
                with self.assertRaises(ValueError):
                    await cabinet.reminders(
                        self.store, SCOPE, (assessment.instance_id,), AT, prefs
                    )
            self.assertNotIn("Faiblesse secrète", str(projected.variables))
            self.assertNotIn("Marge de négociation", str(projected.variables))
            with self.assertRaises(ValueError):
                await prepare_pleading(
                    self.store, selection.model_copy(update={"mediation": None})
                )
            self.store.revoked.add("f" * 32)
            with self.assertRaises(PermissionError):
                await prepare_pleading(self.store, selection)
            self.store.revoked.clear()

    async def test_best_efforts_is_not_a_computed_order(self) -> None:
        earlier = await admit(
            self.store,
            self.writer,
            SCOPE,
            Incoming(
                "close",
                Notice(kind=Kind.ORDER, at=AT, available=AT),
                "Clôture fixée au 16 janvier 2026.",
            ),
            AT,
        )
        new = await admit(
            self.store,
            self.writer,
            SCOPE,
            Incoming(
                "prompt",
                Notice(kind=Kind.INQUIRY, at=AT, available=AT),
                "Communiquez ces pièces dans les meilleurs délais.",
                history=(earlier.act,),
            ),
            AT,
        )
        due = schedule((earlier.act, new.act), AT)[1]
        self.assertIsNone(due.day)
        self.assertEqual(due.review, "prompt_action")
        self.assertEqual(due.context[0].day, date(2026, 1, 16))
        self.assertEqual(due.context[0].purpose, "order")

    async def test_teleprocedure_dual_clock(self) -> None:
        from galadril_plugins.contentieux_administratif.litigation.limits import (
            Regime,
            TeleRecours,
        )

        posted = datetime(2026, 1, 9, 13, tzinfo=UTC)
        now = posted + timedelta(days=7)
        for i, (read, short, expected) in enumerate(
            (
                (9, False, 9),
                (None, False, 14),
                (12, False, 12),
                (15, False, 14),
                (None, True, 9),
                (None, None, None),
            )
        ):
            delivery = TeleRecours(
                posted=posted,
                first_read=posted.replace(day=read) if read else None,
                statutory_month=short,
                closed_days=(date(2026, 1, 13),),
                unread_through=None if read else now,
            )
            item = Incoming(
                str(i),
                Notice(
                    kind=Kind.REGULARIZE,
                    at=posted,
                    available=now,
                    court_zone="Europe/Paris",
                    tele_recours=delivery,
                    regime=Regime(
                        rule="Ordre exprès", version="1", unit="days", count=10
                    ),
                ),
                "Régularisez dans un délai de dix jours.",
            )
            receipt = await admit(self.store, self.writer, SCOPE, item, now)
            reminder = schedule((receipt.act,), now)[0]
            self.assertEqual(reminder.day, date(2026, 1, 19))
            self.assertEqual(reminder.remaining_days, 3)
            self.assertEqual(
                reminder.legal_start,
                date(2026, 1, expected) if expected else None,
            )
            self.assertEqual(
                reminder.legal_day,
                date(2026, 1, expected + 10) if expected else None,
            )

    def test_ambiguous_premises_never_establish_a_due_date(self) -> None:
        from galadril_plugins.contentieux_administratif.litigation.limits import (
            Regime,
            extract,
        )

        rule = Regime(rule="Ordre", version="1", unit="days", count=10)
        for passage in (
            "Répondre sous dix (15) jours.",
            "Répondre sous dix jours à partir de l’audience.",
            "Répondre sous dix jours à compter du dépôt.",
            "Répondre sous dix jours dès la remise du dossier.",
            "À partir de l’audience, répondre sous dix jours.",
            "Dans les dix jours suivant la séance, répondre.",
            "Dès la remise du dossier, répondre sous dix jours.",
        ):
            with self.subTest(passage=passage):
                limit = extract(passage, AT, "Europe/Paris", None, regime=rule)
                self.assertIsNone(limit.legal_day)
                self.assertIsNone(limit.day)
                self.assertIsNone(limit.legal_start)
                if "audience" in passage:
                    self.assertIn(passage, limit.notices)
                self.assertEqual(limit.confidence, "uncertain")
                self.assertTrue(limit.review)
        for passage in (
            "Répondre pour le lundi 10 février 2026 à 12 h 30.",
            "Répondre pour le 10 février 2026 à 12 h 3.",
            "Répondre pour le 10 février 2026 à 12:.",
            "Répondre pour le 10 février 2026 à 12 h 30 UTC.",
        ):
            with self.subTest(passage=passage):
                limit = extract(passage, AT, "Europe/Paris", None)
                self.assertIsNone(limit.instant)
                self.assertIsNone(limit.legal_day)
                self.assertTrue(limit.review)

    def test_calendar_boundaries(self) -> None:
        from galadril_plugins.contentieux_administratif.litigation.limits import (
            Regime,
            compute_day,
        )

        for start, count, unit, expected in (
            (date(2024, 1, 31), 1, "months", date(2024, 2, 29)),
            (date(2025, 1, 31), 1, "months", date(2025, 2, 28)),
            (date(2026, 12, 31), 2, "working", date(2027, 1, 5)),
            (date(2024, 1, 2), 2, "working", date(2024, 1, 4)),
            (date(2024, 1, 3), 2, "working", date(2024, 1, 5)),
            (date(2026, 12, 31), 2, "clear", date(2027, 1, 3)),
        ):
            regime = Regime.model_validate(
                {
                    "rule": "Acte vérifié",
                    "version": "1",
                    "unit": unit,
                    "count": count,
                    "closed_days": (date(2027, 1, 1),),
                }
            )
            self.assertEqual(compute_day(start, regime), expected)
        with self.assertRaises(ValueError):
            Regime(rule="X", version="1", unit="days", count=2, roll=True)

    async def test_extension_and_recap(self) -> None:
        original = await admit(
            self.store,
            self.writer,
            SCOPE,
            Incoming(
                "recap",
                Notice(kind=Kind.RECAP, at=AT, available=AT, notified_at=AT),
                "Produire le mémoire récapitulatif sous un mois. À défaut vous serez réputé vous être désisté.",
            ),
            AT,
        )
        self.assertIn("review_withdrawal", detect((original.act,), AT).checks)
        later = AT + timedelta(days=1)
        extended = await admit(
            self.store,
            self.writer,
            SCOPE,
            Incoming(
                "new",
                Notice(
                    kind=Kind.RECAP,
                    at=later,
                    available=later,
                    replaces=original.act.event,
                ),
                "Délai prolongé au 12 mars 2026.",
                history=(original.act,),
            ),
            later,
        )
        self.assertEqual(
            schedule((original.act,), later)[0].day, date(2026, 2, 7)
        )
        self.assertEqual(
            [x.day for x in schedule((original.act, extended.act), later)],
            [date(2026, 3, 12)],
        )

    async def test_unverified_days_and_summons(self) -> None:
        async def read(key: str, kind: Kind, text: str) -> Act:
            return (
                await admit(
                    self.store,
                    self.writer,
                    SCOPE,
                    Incoming(
                        key,
                        Notice(
                            kind=kind,
                            at=AT,
                            available=AT,
                            notified_at=AT,
                            court_zone="Europe/Paris",
                        ),
                        text,
                    ),
                    AT,
                )
            ).act

        act = await read(
            "no-rule", Kind.REGULARIZE, "Vous disposez de dix jours."
        )
        slot = schedule((act,), AT)[0]
        self.assertIsNone(slot.legal_day)
        self.assertEqual(slot.day, date(2026, 1, 17))
        self.assertIn("verify_regularization_period", detect((act,), AT).checks)
        for day in ("29 mars 2026", "25 octobre 2026"):
            order = await read(
                day, Kind.ORDER, f"Clôture fixée au {day} à 02 h 30."
            )
            self.assertIsNone(order.due)
            self.assertEqual(
                schedule((order,), AT)[0].review, "ambiguous_local_time"
            )
        instant = await read(
            "explicit", Kind.ORDER, "Clôture le 2 février 2026 à 11 h."
        )
        self.assertEqual(instant.due, datetime(2026, 2, 2, 10, tzinfo=UTC))
        later = await read(
            "indicative",
            Kind.FORECAST,
            "Clôture prévisionnelle fixée au 7 mars 2026.",
        )
        self.assertIsNone(schedule((later,), AT)[0].legal_day)
        proposal = await read(
            "condition",
            Kind.INQUIRY,
            "Si vous contestez la mesure, répondre le 15 février 2026 à 11 h.",
        )
        self.assertIsNone(proposal.due)
        summary = await read(
            "other",
            Kind.RECAP,
            "Le défendeur est invité à produire sous quinze jours.",
        )
        self.assertIn("verify_recap_month", detect((summary,), AT).checks)
        summons = await read("hearing", Kind.SUMMONS, "Avis d’audience")
        hearing = summons.model_copy(
            update={"hearing": AT.replace(day=17), "ordinary_notice": True}
        )
        self.assertEqual(schedule((hearing,), AT)[0].day, date(2026, 1, 14))
        postponed = await read("later", Kind.POSTPONE, "Audience reportée.")
        self.assertEqual(schedule((hearing, postponed), AT), ())

    async def test_mediation_does_not_stay_or_discharge_other_deadlines(
        self,
    ) -> None:
        order = await admit(
            self.store,
            self.writer,
            SCOPE,
            Incoming(
                "measure",
                Notice(
                    kind=Kind.INQUIRY,
                    at=AT,
                    available=AT,
                    due=AT + timedelta(days=4),
                ),
                "Communication du registre",
            ),
            AT,
        )
        history: tuple[Act, ...] = (order.act,)
        for i, stage in enumerate(
            ("proposal", "ordered", "ongoing", "failure", "resumed")
        ):
            item = Incoming(
                stage,
                Notice.model_validate(
                    dict(
                        kind=Kind.NOTIFICATION,
                        at=AT,
                        available=AT,
                        mediation=stage,
                    )
                ),
                f"Acte {i}",
                history=history,
            )
            observed = await admit(self.store, self.writer, SCOPE, item, AT)
            history += (observed.act,)
            self.assertIn(order.act.event, detect(history, AT).deadlines)
            self.assertEqual(detect(history, AT).scope, "open")
        proposal = next(a.event for a in history if a.mediation == "proposal")
        with self.assertRaises(ValueError):
            Notice(
                kind=Kind.FILING,
                mediation="extend",
                at=AT,
                available=AT,
                request=proposal,
                satisfies=(proposal,),
            )


if __name__ == "__main__":
    unittest.main()
