"""One fixed intervention question, shared confounding and separate estimates."""

from fractions import Fraction
from math import isfinite
from unittest import TestCase, main

from study import fit, oracle, validate_versions


class Comparison(TestCase):
    """Prespecified tests for the common contrast and the refusal boundary."""

    def test_exact_confounding(self) -> None:
        self.assertEqual(oracle(), (Fraction(3), Fraction(17, 5)))
        self.assertGreaterEqual(abs(oracle()[0] - oracle()[1]), Fraction(3, 10))

    def test_shared_question(self) -> None:
        validate_versions()
        truth = float(oracle()[0])
        first = fit()
        second = fit()
        for name, estimate in first.items():
            with self.subTest(measure=name):
                print(f"{name},{estimate:.12f},{second[name]:.12f}")
                self.assertTrue(isfinite(estimate))
                self.assertAlmostEqual(estimate, second[name], delta=1e-9)
                expected = 0 if name == "modifier" else truth
                tolerance = 0.08 if name in {"econml", "modifier"} else 1e-9
                self.assertAlmostEqual(estimate, expected, delta=tolerance)
        self.assertEqual(
            set(first), {"dowhy", "econml", "modifier", "doubleml"}
        )


if __name__ == "__main__":
    main()
