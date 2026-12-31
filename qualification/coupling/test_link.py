"""Rejections and accounting properties at the two-engine boundary."""

from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from unittest import TestCase, main
from unittest.mock import patch

from galadril_plugins.economics.networks.demography import PopulationPath
from generate import verify_runtime
from link import Case, Ledger, Request, reply, run, verify_plan


class CouplingTest(TestCase):
    def test_schedule_substitution(self) -> None:
        raw = Path(__file__).with_name("plan.json").read_bytes()
        verify_plan(raw)
        for previous, replacement in (
            (
                b'"order":["pensions.fund","economics.rollover"]',
                b'"order":["economics.rollover","pensions.fund"]',
            ),
            (b'"shift":-1', b'"shift":0'),
            (b"pensions.fund", b"economics.rollover"),
            (b'"op":"add"', b'"op":"sub"'),
        ):
            self.assertIn(previous, raw)
            with self.assertRaises(ValueError):
                verify_plan(raw.replace(previous, replacement))

        with patch("link.recipe", return_value=b"changed native source"):
            with self.assertRaisesRegex(ValueError, "Unreviewed program"):
                verify_plan(raw)

    def test_runtime_substitution(self) -> None:
        with self.assertRaisesRegex(ValueError, "runtime"):
            verify_runtime(Path(__file__))

    def test_transfer_clock_and_receipt(self) -> None:
        row = Request(2025, Ledger.start().receipt, 0.3, 0.05, 1.126)
        self.assertEqual(reply(row, f"2025 {row.receipt} 0.001"), 0.001)
        for line in (
            "",
            "2024 " + row.receipt + " 0.01",
            "2025 unrelated 0.01",
            "2025 " + row.receipt + " nan",
            "2025 " + row.receipt + " 1.0 extra",
        ):
            with self.assertRaises(ValueError):
                reply(row, line)

    def test_wrong_transfer_or_history(self) -> None:
        case = Case(PopulationPath.BASELINE, 0.03, 0.05)

        def forbidden(_: Request) -> float:
            raise AssertionError("Fund called on a forged history")

        for initial in (
            replace(Ledger.start(), debt=1.1),
            replace(Ledger.start(), receipt="0" * 64),
            replace(Ledger.start(), year=2025),
        ):
            with self.assertRaisesRegex(ValueError, "pinned stock"):
                run(case, forbidden, initial)

        with self.assertRaisesRegex(ValueError, "Nominal budget"):
            run(case, lambda _: 0.0, Ledger.start())
        with self.assertRaises(ValueError):
            run(case, lambda _: float("nan"))

    def test_full_path(self) -> None:
        for path in PopulationPath:
            for rate in (0.03, 0.04):
                for response in (0.0, 0.05):
                    case = Case(path, rate, response)
                    result = run(
                        case,
                        lambda row: (
                            0.55
                            * (
                                row.required
                                - (0.27 + row.response * (row.debt - 1.126))
                            )
                        ),
                    )
                    self.assertEqual(len(result), 31)
                    self.assertEqual(result[-1].year, 2055)
                    self.assertLess(
                        max(v.error for v in result), Decimal("1e-11")
                    )
                    self.assertEqual(len({v.receipt for v in result}), 31)


if __name__ == "__main__":
    main()
