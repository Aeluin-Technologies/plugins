"""Reject altered references and verify the analytical equilibrium gate."""

import unittest

from replication import (
    area_rate,
    check_log,
    check_roots,
    french_responses,
    quest_steady,
    verified_prefix,
    verify_gm_edition,
)


class ReferenceTest(unittest.TestCase):
    def test_area_rate(self) -> None:
        flat = (100.0, 100.0, 100.0, 100.0)
        self.assertAlmostEqual(
            area_rate(0.005, flat, flat, flat, flat, 0.0, -0.0025), 0.0025
        )
        higher = (101.0, 101.0, 101.0, 101.0)
        self.assertGreater(
            area_rate(0.005, higher, flat, flat, flat, 0.0, 0.0), 0.005
        )
        with self.assertRaises(ValueError):
            area_rate(0.005, (0.0, 0.0, 0.0, 0.0), flat, flat, flat, 0.0, 0.0)

    def test_wrong_archive(self) -> None:
        with self.assertRaises(ValueError):
            check_roots("")
        with self.assertRaises(ValueError):
            verify_gm_edition(b"")

    def test_bad_inputs(self) -> None:
        for payload in (b"", b"z" * 72101):
            with self.assertRaises(ValueError):
                verified_prefix(payload)
            with self.assertRaises(ValueError):
                french_responses(payload)

    def test_fixed_point(self) -> None:
        values = quest_steady()
        self.assertAlmostEqual(values["E_INOM"] - values["E_R"], 0.005)
        self.assertAlmostEqual(values["E_INOM"], 0.00901606)
        check_log("E_R 0.00401606", {"E_R": values["E_R"]})
        for row in (
            "E_R 0.00401607",
            "E_R nan",
            "E_R 0.00401606\nE_R 0.00401606",
            "",
        ):
            with self.assertRaises(ValueError):
                check_log(row, {"E_R": values["E_R"]})


if __name__ == "__main__":
    unittest.main()
