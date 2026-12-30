"""Exercise monetary models with independently reconstructed residuals."""

from statistics import fmean
from unittest import TestCase, main

from galadril_plugins.economics.qpm import (
    QpmParameters,
    Shock,
    new_keynesian,
    quarterly_projection,
)


class MonetaryEquilibrium(TestCase):
    """Check policy impulses, sign, anticipation and steady state."""

    def test_nk_impact(self) -> None:
        for impulse in (-0.25, 0.0, 0.25):
            impact = new_keynesian((Shock(policy=impulse),)).path[0]
            x = -impulse / (4 + 1.5 * 0.4 + 0.5)
            self.assertAlmostEqual(impact.output_gap, x, delta=1e-10)
            self.assertAlmostEqual(impact.policy, -4 * x, delta=1e-10)
            self.assertAlmostEqual(impact.inflation, 0.4 * x, delta=1e-10)

    def test_announced_path(self) -> None:
        for response in (1.5, 2.0):
            parameters = QpmParameters(inflation_response=response)
            first = (Shock(policy=0.25),) + (Shock(),) * 31
            second = (
                (Shock(),) * 3
                + (Shock(demand=0.15, supply=-0.2),)
                + (Shock(),) * 28
            )
            both = first[:1] + second[1:]
            paths = [
                quarterly_projection(s, parameters=parameters).path
                for s in (first, second, both, (Shock(),) * 32)
            ]
            a, b, c, z = paths
            self.assertLess(a[1].output_gap, 0.0)
            for i in range(28):
                self.assertAlmostEqual(
                    c[i].output_gap,
                    a[i].output_gap + b[i].output_gap,
                    delta=1e-10,
                )
                self.assertEqual(z[i].output_gap, 0.0)
                lag = c[i - 1] if i else z[0]
                real = lag.policy - c[i].inflation if i else 0.0
                pi = sum(q.inflation for q in c[max(0, i - 3) : i + 1]) / 4
                future = fmean(q.inflation for q in c[i + 1 : i + 5])
                residuals = (
                    c[i].output_gap
                    - 0.1 * c[i + 1].output_gap
                    - 0.85 * lag.output_gap
                    + 0.1 * real
                    - both[i].demand,
                    c[i].inflation
                    - 0.2 * c[i + 4].inflation
                    - 0.8 * lag.inflation
                    - 0.3 * lag.output_gap
                    - both[i].supply,
                    c[i].policy
                    - 0.5 * lag.policy
                    - 0.5 * (pi + response * future + 0.5 * c[i].output_gap)
                    - both[i].policy,
                )
                for value in residuals:
                    self.assertLessEqual(abs(value), 1e-10)


if __name__ == "__main__":
    main()
