"""Independent restrictions on equilibrium observables."""

from itertools import product
from math import log
from unittest import TestCase, main

from galadril_plugins.economics.energy.equilibrium import Model


class EnergyEquilibrium(TestCase):
    """Check permanent-price comparative statics and transitory shock decay."""

    def test_income_and_dynamics(self) -> None:
        for alpha, eta, beta in product(
            (0.2, 0.33, 0.5), (0.0, 0.05, 0.2), (0.96, 0.99)
        ):
            model = Model(alpha=alpha, eta=eta, beta=beta)
            base = model.steady()
            previous = base.capital
            for period in range(24):
                price = 2.0 if period == 0 else 1.0
                x = model.step(previous, 1.0, price)
                log_change = log(x.output / base.output)
                expected = (
                    -log(2) * eta / (1 - eta) * (alpha / (1 - eta)) ** period
                )
                residuals = (
                    log_change - expected,
                    x.output - x.consumption - x.capital - x.energy * price,
                    x.output
                    - x.wage * x.labor
                    - x.rent * previous
                    - x.energy * price,
                    x.output
                    - previous**alpha
                    * x.labor ** (1 - alpha - eta)
                    * x.energy**eta,
                    x.energy * price - eta * x.output,
                    x.wage * (1 - x.labor) - 2 * x.consumption,
                )
                for residual in residuals:
                    self.assertLessEqual(abs(residual), 1e-10)
                previous = x.capital
            new_base = model.step(base.capital, 1.0, 1.0)
            self.assertAlmostEqual(base.capital, new_base.capital, delta=1e-10)
            self.assertAlmostEqual(base.rent, 1 / beta, delta=1e-10)


if __name__ == "__main__":
    main()
