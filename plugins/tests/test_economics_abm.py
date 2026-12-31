"""Conformance of the closed BeforeIT workload and quarter observations."""

import unittest
from dataclasses import replace
from itertools import product

from galadril_plugins.economics.abm import (
    Simulation,
    contrast,
    ensemble,
    read_path,
)


class BeforeITContract(unittest.TestCase):
    """Reject substituted jobs, partial paths and compensating imbalances."""

    def setUp(self) -> None:
        self.job = Simulation("FR", 10000, 13, 1)
        self.header = "BeforeIT/0.6.0\tFR\t10000\t13\t1\t0\t0"
        self.row = "100\t1.0\t62\t0.04\t0.1\t0.2\t0\t0\t0\t0\t0\t0\t0\t0"
        self.payload = f"{self.header}\n0\t{self.row}\n1\t{self.row}\n"

    def test_paired_jobs(self) -> None:
        jobs = ensemble(self.job, (13, 14), (10000, 1000), 1500, 25)
        self.assertEqual(len(jobs), 16)
        self.assertEqual(len({j.arguments() for j in jobs}), 16)
        self.assertIn(self.job, jobs)
        for seeds in ((), (13, 13), tuple(range(129))):
            with self.assertRaises(ValueError):
                ensemble(self.job, seeds, (10000,), 1500, 25)

    def test_domain_boundaries(self) -> None:
        for country, denominator, quarters, response in product(
            ("FR", "IT", "../../FR"),
            (10000, 1000, 100, 10, 1, 37),
            (0, 1, 12, 13),
            (-1, 0, 5000, 5001),
        ):
            if (
                country in {"FR", "IT"}
                and denominator != 37
                and 1 <= quarters <= 12
                and 0 <= response <= 5000
            ):
                _ = Simulation(country, denominator, 0, quarters, response)
            else:
                with self.assertRaises(ValueError):
                    _ = Simulation(country, denominator, 0, quarters, response)
        for invalid in (-1, True, 2**32):
            with self.assertRaises(ValueError):
                _ = replace(self.job, seed=invalid)

    def test_scale_effect_is_paired_by_seed_and_country(self) -> None:
        fine = replace(self.job, denominator=1000)
        fine_payload = self.payload.replace("10000", "1000").replace(
            "\n1\t100", "\n1\t105"
        )
        delta = contrast(self.job, self.payload, fine, fine_payload)
        self.assertAlmostEqual(delta.growth, 0.05)
        self.assertEqual(delta.intermediate_hhi, 0)
        with self.assertRaises(ValueError):
            contrast(
                self.job,
                self.payload,
                replace(fine, seed=12),
                fine_payload.replace("\t13\t", "\t12\t"),
            )
        with self.assertRaises(ValueError):
            contrast(self.job, self.payload, self.job, self.payload)

    def test_output_is_bound_to_scenario(self) -> None:
        self.assertEqual(read_path(self.job, self.payload)[1].real_gdp, 100)
        with self.assertRaises(ValueError):
            read_path(replace(self.job, country="IT"), self.payload)
        for payload in (
            self.payload.replace("100\t", "NaN\t"),
            self.payload.replace("100\t", "-1\t"),
            self.payload.replace("\n1\t", "\n0\t"),
            self.payload.replace("\t62\t", "\t0\t"),
            self.payload.replace("\t0\n1", "\t0.1\n1").rstrip()[:-1] + "-0.1",
            self.payload + "extra",
        ):
            with self.assertRaises(ValueError):
                read_path(self.job, payload)


if __name__ == "__main__":
    unittest.main()
