"""ICIO input identity, normalization and geography invariants."""

import unittest
from io import BytesIO

from icio import checked_table, split_code, units


class IcioInputs(unittest.TestCase):
    def test_hash_gate(self) -> None:
        with self.assertRaises(ValueError):
            checked_table(BytesIO(b"V1,FRA_A01\n"))

    def test_sector_suffix(self) -> None:
        self.assertEqual(split_code("FRA_C17_18"), ("FRA", "C17_18"))
        for bad in ("FRA", "FR_A01", "FRA_"):
            with self.assertRaises(ValueError):
                split_code(bad)

    def test_exact_scale(self) -> None:
        self.assertEqual(units("123.451"), 1234510)
        self.assertEqual(units("-0.0001"), -1)
        for bad in ("nan", "inf", "0.00001", ""):
            with self.assertRaises(ValueError):
                units(bad)


if __name__ == "__main__":
    unittest.main()
