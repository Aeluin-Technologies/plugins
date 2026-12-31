"""Accounting and analytical transmission across household specifications."""

from unittest import TestCase, main

from galadril_plugins.economics.heterogeneity import (
    Family,
    Parameters,
    simulate,
)


class FiscalTransmission(TestCase):
    """Check observable restrictions in the normalized closed economy."""

    def test_consumption_and_prices(self) -> None:
        levy = (0.01,) + (0.0,) * 7
        for family in Family:
            response = simulate(family, levy)
            future = 0.0
            for t in reversed(range(len(levy))):
                y = response.output[t]
                self.assertAlmostEqual(
                    y - response.consumption[t], levy[t], delta=1e-10
                )
                pi = 0.96 * future + 0.08 * y
                self.assertAlmostEqual(response.inflation[t], pi, delta=1e-10)
                self.assertAlmostEqual(
                    response.rate[t],
                    max(-0.01, 1.5 * pi + 0.25 * y),
                    delta=1e-10,
                )
                future = pi

    def test_hand_to_mouth(self) -> None:
        for share in (0.0, 0.2, 0.35, 0.6, 0.9):
            response = simulate(
                Family.TANK, (0.01,), Parameters(hand_to_mouth=share)
            )
            saving = 1 - share
            expected = 0.01 * saving / (1 + 0.37 * saving)
            self.assertAlmostEqual(response.output[0], expected, delta=1e-10)
            if share == 0:
                self.assertAlmostEqual(
                    simulate(Family.RANK, (0.01,)).output[0],
                    expected,
                    delta=1e-10,
                )


if __name__ == "__main__":
    main()
