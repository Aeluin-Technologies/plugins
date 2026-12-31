"""Only the current authorized and delivered intersection may reach synthesis."""

import unittest

from galadril_plugins.law.consultations import (
    Reading,
    admitted_pages,
    closed_preference,
)


class Shape(unittest.TestCase):
    def test_intersection_and_no_reuse(self) -> None:
        shape = 'application/json\n{"facts":[{"source":"code:D"},1,10],"arguments":[{"sources":["code:D",1,5]},0,3],"other":"date"}'
        first = closed_preference(
            shape, "D", frozenset({"D11", "D12"}), frozenset({"D11", "D13"})
        )
        self.assertEqual(first.count("enum:D11"), 2)
        self.assertNotIn("D12", first)
        self.assertNotIn("D13", first)
        self.assertIn('"other":"date"', first)
        second = closed_preference(
            shape, "D", frozenset({"D11", "D12"}), frozenset({"D12"})
        )
        self.assertNotIn("D11", second)
        self.assertEqual(second.count("enum:D12"), 2)

    def test_empty_ambiguous_malformed_or_oversized_is_never_an_open_choice(
        self,
    ):
        shape = 'application/json\n{"source":"code:M"}'
        for values in (
            frozenset[str](),
            frozenset({"M12|M13"}),
            frozenset({"M11", "Q12"}),
            frozenset(f"M{i:02d}" for i in range(33)),
        ):
            with self.assertRaises(ValueError):
                closed_preference(shape, "M", values, values)
        with self.assertRaises(ValueError):
            closed_preference(
                shape, "M", frozenset({"M12"}), frozenset({"M17"})
            )


class ReceiptTest(unittest.TestCase):
    def test_only_authorized_fresh_bindings_reach_the_closing_contract(
        self,
    ) -> None:
        from galadril_plugins.law.consultations import declaration

        aliases = frozenset({"D01", "D02"})
        self.assertEqual(
            declaration(aliases, frozenset({"D02"}), {"a" * 64: "D01"}),
            "@sources D01=" + "a" * 24 + " D02=direct",
        )
        with self.assertRaises(ValueError):
            declaration(aliases, frozenset({"D03"}), {})
        with self.assertRaises(ValueError):
            declaration(
                aliases, frozenset(), {"a" * 64: "D01", "a" * 63 + "b": "D02"}
            )

    def test_exact_owner_read_and_current_authorization_are_both_required(
        self,
    ) -> None:
        from dataclasses import replace
        from uuid import UUID

        from galadril_plugins.law.writing import Page

        page = Page(exhibit=str(UUID(int=5)), page=1)
        read = Reading(scope="case1", page=page, sha256="b" * 64)
        for changed in (
            replace(read, scope="case2"),
            replace(read, sha256="c" * 64),
            replace(read, page=Page(exhibit=page.exhibit, page=2)),
            replace(
                read,
                page=Page(
                    exhibit=page.exhibit, page=1, filing=str(UUID(int=3))
                ),
            ),
        ):
            self.assertFalse(admitted_pages("case1", (read,), (changed,)))
        self.assertEqual(
            admitted_pages("case1", (read,), (read,)), frozenset({page})
        )
        self.assertFalse(admitted_pages("case2", (read,), (read,)))

    def test_all_consultations_need_a_placement_or_private_reason(self) -> None:
        from datetime import date

        from galadril_plugins.contentieux_administratif.pleadings.consultations import (
            Omission,
            ResearchReview,
        )
        from galadril_plugins.contentieux_administratif.research.piste_references import (
            OfficialVersion,
        )

        day = date(2026, 1, 1)
        first = OfficialVersion(
            identifier="LEGIARTI000000000001",
            label="Article A",
            start=day,
            end=None,
        )
        second = OfficialVersion(
            identifier="LEGIARTI000000000002",
            label="Article B",
            start=day,
            end=None,
        )
        review = ResearchReview(
            day=day,
            versions=(first, second),
            receipts=frozenset({first.fingerprint(), second.fingerprint()}),
        )
        cited = {first.identifier}
        why = Omission(
            identifier=second.identifier,
            reason="Ne vise que les personnes physiques.",
        )
        for invalid in [
            (),
            (why, why),
            (why.model_copy(update={"identifier": first.identifier}),),
        ]:
            with self.assertRaises(ValueError):
                review.reconcile(cited, invalid)
        review.reconcile(cited, (why,))
        with self.assertRaises(ValueError):
            review.model_copy(update={"receipts": frozenset()}).reconcile(
                cited, (why,)
            )
        with self.assertRaises(ValueError):
            review.reconcile({"LEGIARTI000000000003"}, (why,))


if __name__ == "__main__":
    unittest.main()
