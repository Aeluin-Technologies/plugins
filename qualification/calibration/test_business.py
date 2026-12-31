"""Missing-count masks retain observations and distinguish alternative branches."""

import unittest

from business import complete


class MissingCountTests(unittest.TestCase):
    """Distinguish interior interpolation, boundary extrapolation and sparse series."""

    def test_sparse(self) -> None:
        counts, mask = complete(
            "A03", {2011: 17, 2015: 2, 2016: 1}, [90.0] * 14
        )
        self.assertEqual(counts[:3], [30, 17, 30])
        self.assertEqual(mask[:3], "FOF")
        self.assertEqual(mask.count("F"), 11)

    def test_dense(self) -> None:
        counts, mask = complete(
            "K64", {2011: 10, 2013: 15, 2014: 20, 2015: 22}, [300.0] * 14
        )
        self.assertEqual(counts[:6], [8, 10, 12, 15, 20, 22])
        self.assertEqual(mask[:6], "EOIOOO")
        self.assertEqual(counts[-1], 38)
        self.assertEqual(mask[-1], "E")

    def test_complete_zero_retained(self) -> None:
        counts, mask = complete(
            "O", {year: 0 for year in range(2010, 2024)}, [100.0] * 14
        )
        self.assertEqual(counts, [0] * 14)
        self.assertEqual(mask, "O" * 14)


if __name__ == "__main__":
    unittest.main()
