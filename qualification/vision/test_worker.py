"""Private cross-repository replay. The economics wheel must already be installed."""

import csv
import json
import os
from pathlib import Path
from unittest import IsolatedAsyncioTestCase, main

from galadril_execution_adapter.qualification import QualificationDenied
from galadril_plugins.economics.abm.proposals import (
    RuleProposal,
    ScenarioProposal,
)
from galadril_plugins.economics.energy import experiment
from galadril_plugins.economics.energy.proposals import ComparisonProposal
from galadril_plugins.economics.handlers import (
    FiscalPath,
    Forecast,
    MonetaryPath,
)
from galadril_plugins.economics.networks.figaro import FIGARO_SHA256
from galadril_plugins.economics.networks.proposals import Impact
from galadril_plugins.economics.nowcast import Nowcast
from prospective import inputs
from pydantic import JsonValue
from worker import ARTIFACT, Decision, Receipt, Supervisor, digest


class WorkerTest(IsolatedAsyncioTestCase):
    async def test_revocation(self) -> None:
        host = Supervisor()
        for decision in (Decision.REVOKE_BEFORE_EXECUTION, Decision.WITHHOLD):
            with self.assertRaises(QualificationDenied):
                await host.invoke(
                    "monetary",
                    {"shock_bp": 25, "quarters": 8, "model": "sw03"},
                    MonetaryPath,
                    decision,
                )
        self.assertEqual(host.decisions, [(2, 0), (2, 1)])
        self.assertEqual(host.receipts, [])

    async def test_distribution(self) -> None:
        host = Supervisor()
        y, p = experiment()
        raw = json.dumps(
            [
                (f"{1946 + i // 4}-Q{i % 4 + 1}", a, b)
                for i, (a, b) in enumerate(zip(y, p, strict=True))
            ]
        )
        data: dict[str, JsonValue] = dict(
            contributor="c" * 64,
            sha256=digest(raw.encode()),
            train=240,
            snapshot=raw,
            acquired_at="2026-01-01T00:00:00Z",
            as_of="2026-01-02T00:00:00Z",
        )
        with self.assertRaises(QualificationDenied):
            await host.invoke(
                "energy", {**data, "artifact": ARTIFACT}, ComparisonProposal
            )
        self.assertEqual(host.decisions, [(0, 0)])
        result = await host.invoke(
            "energy",
            {**data, "model_artifact_sha256": ARTIFACT},
            ComparisonProposal,
        )
        self.assertEqual(result.holdout, 80)
        self.assertEqual(result.model_artifact_sha256, ARTIFACT)
        rule = await host.invoke(
            "algorithm.beforeit_rule", {"response_bps": 2500}, RuleProposal
        )
        job = await host.invoke(
            "algorithm.beforeit_scenario",
            {
                "country": "FR",
                "denominator": 10000,
                "seed": 1729,
                "quarters": 4,
                "rate_shock_bps": 0,
                "contribution": rule.model_dump(mode="json"),
            },
            ScenarioProposal,
        )
        self.assertEqual(
            job.simulation().arguments(),
            ("FR", "10000", "1729", "4", "2500", "0"),
        )
        impact = await host.invoke(
            "figaro",
            {
                "area": "FR",
                "year": 2023,
                "unit": "MIO_EUR",
                "sha256": FIGARO_SHA256,
                "demand": {"D": 1},
            },
            Impact,
        )
        self.assertAlmostEqual(
            impact.total_output_change, 1.96076304672, delta=1e-10
        )
        for model in ("qpm", "nk", "sw03"):
            await host.invoke(
                "monetary",
                {"shock_bp": 25, "quarters": 8, "model": model},
                MonetaryPath,
            )
        for family in ("rank", "tank", "hank_one", "hank_two"):
            await host.invoke(
                "fiscal",
                {"tax_bp": 25, "quarters": 4, "family": family},
                FiscalPath,
            )
        captures = inputs(Path(os.environ["ECONOMICS_CAPTURES"]))
        for area in ("FR", "EA21"):
            origin: dict[str, JsonValue] = {
                "area": area,
                "as_of": "2026-12-30T22:46:07Z",
            }
            now = await host.invoke("nowcast", {**origin, **captures}, Nowcast)
            quarter = await host.invoke(
                "forecast",
                {**origin, **captures["gdp"], "horizon": 8},
                Forecast,
            )
            self.assertEqual(now.sources.gdp.sha256, quarter.sha256)
            self.assertEqual(now.origin, quarter.origin)
        with (
            Path(__file__).with_name("receipts.csv").open(newline="") as stream
        ):
            expected = [Receipt(**row) for row in csv.DictReader(stream)]
        self.assertEqual(len(expected), 15)
        self.assertEqual(host.receipts, expected)
        self.assertEqual(host.decisions[1:], [(2, 1)] * 15)


if __name__ == "__main__":
    main()
