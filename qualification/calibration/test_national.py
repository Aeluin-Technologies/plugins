"""Interpolation controls for the engineering replay."""

import unittest

from national import farm_counts


class FarmTests(unittest.TestCase):
    """Treat absent years separately from observed zeros and verify ties."""

    def test_interpolation(self) -> None:
        self.assertEqual(farm_counts({2010: 2, 2012: 3})[:5], [2, 2, 3, 4, 4])
        self.assertEqual(farm_counts({2011: 2, 2012: 3})[0], 1)
        self.assertEqual(farm_counts({2010: 8, 2011: 0})[-1], 1)

    def test_too_few(self) -> None:
        with self.assertRaises(ValueError):
            _ = farm_counts({2011: 50})


if __name__ == "__main__":
    unittest.main()
