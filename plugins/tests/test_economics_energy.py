"""Independent equilibrium, price and inference checks."""

import math
import random
import unittest
from dataclasses import replace

from galadril_plugins.economics.energy import (
    ImportedEnergy,
    Model,
    case,
    compare,
    experiment,
    gcn,
    specification,
)


class EnergyTests(unittest.TestCase):
    def test_equilibrium_and_shock(self) -> None:
        rng = random.Random(9026)
        for _ in range(200):
            model = Model(
                alpha=rng.uniform(0.15, 0.5),
                eta=rng.uniform(0.01, 0.2),
                chi=rng.uniform(0.5, 4),
                beta=rng.uniform(0.9, 0.999),
            )
            k, a, p = (rng.uniform(0.4, 2) for _ in range(3))
            state = model.step(k, a, p)
            self.assertLess(
                max(map(abs, model.residuals(k, a, p, state))), 1e-10
            )
            self.assertAlmostEqual(
                model.steady().capital,
                model.step(model.steady().capital, 1, 1).capital,
            )
            self.assertAlmostEqual(
                model.step(k, a, 2 * p).output / state.output,
                2 ** (-model.eta / (1 - model.eta)),
            )
            self.assertAlmostEqual(
                model.unit_cost(state.rent, state.wage, 2 * p) / a,
                math.pow(2, model.eta),
            )
            wrong = replace(
                state, consumption=state.consumption - p * state.energy
            )
            self.assertGreater(
                max(map(abs, model.residuals(k, a, p, wrong))), 0.0001
            )
            self.assertLess(model.roots[0], 1)
            self.assertGreater(model.roots[1], 1)

    def test_firm_cost_gradient(self) -> None:
        """Shephard's lemma recovers all conditional factor requirements."""
        for model in (Model(), Model(eta=0.10)):
            k, a, price = 0.8, 1.3, 1.05
            state = model.step(k, a, price)
            prices = (state.rent, state.wage, price)
            demand = (k, state.labor, state.energy)
            for i, quantity in enumerate(demand):
                plus, minus = list(prices), list(prices)
                plus[i] += 1.0e-6
                minus[i] -= 1.0e-6
                diff = model.unit_cost(*plus) - model.unit_cost(*minus)
                self.assertAlmostEqual(
                    quantity, state.output / a * diff / 2.0e-6
                )

    def test_no_import(self) -> None:
        base = Model().steady()
        self.assertEqual(base, Model().step(base.capital, 1, 2))
        self.assertAlmostEqual(base.output, Model(eta=1e-12).steady().output)
        self.assertEqual(base.energy, 0)

    def test_intervention(self) -> None:
        base, extended = Model(), Model(eta=0.1)
        self.assertNotIn("Fuel[]", gcn(base))
        self.assertIn("P[] * Fuel[]", gcn(extended))
        self.assertIn("Fuel[] ^ eta", gcn(extended))
        self.assertIn(
            b"energy.production",
            specification(extended, "a" * 64, "b" * 64, "c" * 64),
        )
        with self.assertRaises(ValueError):
            specification(extended, "a" * 64, "b" * 64)

    def test_protocol(self) -> None:
        y, p = experiment()
        result = compare(y, p, 240)
        self.assertLess(abs(result.candidate.model.alpha - 0.33), 0.10)
        self.assertLess(abs(result.candidate.model.eta - 0.10), 0.03)
        for comparator in (result.baseline.score, result.persistence):
            self.assertLess(result.candidate.score.mae, comparator.mae)
            self.assertLess(result.candidate.score.rmse, comparator.rmse)
        shifted = compare(y[:240] + (0.0,) * 80, p[:240] + (1.0,) * 80, 240)
        self.assertEqual(result.candidate.model, shifted.candidate.model)
        with self.assertRaises(ValueError):
            compare(y, (1.0,) * 320, 240)

    def test_study(self) -> None:
        y, p = experiment()
        study = case(y, ImportedEnergy(p, "c" * 64), 240, "a" * 64, "b" * 64)
        self.assertIn(b"energy.price", study.candidate)
        self.assertIn(b'"relation":"first_order"', study.candidate)
        self.assertIn(b'"relation":"objective"', study.baseline)
        self.assertIn(b'"output":"economics.utility"', study.candidate)
        self.assertNotIn(b"energy.price", study.baseline)
        self.assertIn(
            str(study.comparison.candidate.model.eta).encode(), study.candidate
        )
        alternate = case(
            y, ImportedEnergy(p, "d" * 64), 240, "a" * 64, "b" * 64
        )
        self.assertEqual(study.baseline, alternate.baseline)
        self.assertNotEqual(study.candidate, alternate.candidate)
        with self.assertRaises(ValueError):
            ImportedEnergy(p, "unversioned")
        with self.assertRaises(ValueError):
            ImportedEnergy((math.nan,) * 240, "a" * 64)
        with self.assertRaises(ValueError):
            specification(Model(), "a" * 64, "invalid")

    def test_forecast(self) -> None:
        y, p = experiment()
        result = compare(y, p, 240)
        forecast = result.forecast(y[239], p[239], 20)
        self.assertEqual(len(forecast), 20)
        fit = result.candidate
        self.assertAlmostEqual(forecast[0].sd, fit.forecast_sd)
        self.assertGreater(forecast[-1].sd, forecast[0].sd)
        lag = fit.model.roots[0]
        direct = fit.sd_log_tfp / (1 - fit.model.eta)
        via_price = fit.model.eta / (1 - fit.model.eta) * result.price_sd
        self.assertAlmostEqual(
            forecast[1].sd,
            math.hypot(
                fit.forecast_sd,
                lag * direct,
                (lag + result.price_persistence) * via_price,
            ),
        )
        # The final release cannot affect any earlier forecast.
        last = compare(y, p[:-1] + (p[-1] + 1.0,), 240)
        self.assertEqual(last, result)
        self.assertAlmostEqual(result.candidate.score.coverage90, 73 / 80)
        k = math.exp(y[239]) * fit.model.savings
        price = p[239]
        for point in forecast:
            price = result.price_intercept + result.price_persistence * price
            state = fit.model.step(
                k, math.exp(fit.mean_log_tfp), math.exp(price)
            )
            self.assertAlmostEqual(point.mean, math.log(state.output))
            k = state.capital
        self.assertEqual(
            result.forecast(y[239], 0, 4, imports=False),
            result.forecast(y[239], 1, 4, imports=False),
        )
        with self.assertRaises(ValueError):
            result.forecast(0.0, 0.0, 0)

    def test_units(self) -> None:
        y, p = experiment()
        original = compare(y, p, 240).candidate
        shifted = compare(
            tuple(v + math.log(100) for v in y),
            tuple(v - math.log(1000) for v in p),
            240,
        ).candidate
        self.assertAlmostEqual(original.model.eta, shifted.model.eta)
        self.assertAlmostEqual(original.score.crps, shifted.score.crps)
        with self.assertRaises(ValueError):
            ImportedEnergy((), "a" * 64)

    def test_estimation_failures(self) -> None:
        y, p = experiment()
        for bad in (
            p[:239],
            tuple(-v for v in p),
            (0.0,) + y[:-1],
            tuple(float(i % 2) for i in range(len(p))),
        ):
            with self.assertRaises(ValueError):
                compare(y, bad, 240)
        with self.assertRaises(ValueError):
            compare((1.0,) * len(y), p, 240)
        with self.assertRaises(ValueError):
            gcn(Model(), 1.0)
        with self.assertRaises(ValueError):
            replace(Model().steady(), labor=1.0)

    def test_reject(self) -> None:
        for x in (-1.0, 1.0, math.nan, math.inf):
            with self.assertRaises(ValueError):
                Model(eta=x)
        with self.assertRaises(ValueError):
            Model().step(1, 1, 0)


if __name__ == "__main__":
    unittest.main()
