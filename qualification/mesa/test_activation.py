"""Simultaneous firm decisions and deliberately order-sensitive controls."""

from unittest import TestCase, main

from activation import Activation, compare, reference, simulate


class ActivationTests(TestCase):
    def test_exact_simultaneous(self) -> None:
        target = reference()
        self.assertEqual(sum(target[0]), 1000000)
        self.assertEqual(target[0][3], 1000000)
        for mode, seed in (
            (Activation.FORWARD, 17),
            (Activation.REVERSE, 17),
            (Activation.SHUFFLED, 17),
            (Activation.SHUFFLED, 9026),
        ):
            run = simulate(mode, seed)
            self.assertEqual(tuple(step.plans for step in run), target)
            self.assertEqual(simulate(mode, seed), run)
            self.assertEqual(compare(target, run).maximum, 0)

    def test_logged_order_is_the_requested_order(self) -> None:
        labels = "ABCDEFGHIJKLMNOPQRST"
        for mode, expected in (
            (Activation.FORWARD, labels),
            (Activation.REVERSE, labels[::-1]),
        ):
            for event in simulate(mode, 17):
                self.assertEqual(event.decisions, expected)
                self.assertEqual(event.updates, expected)
        orders = {
            seed: tuple(
                r.decisions for r in simulate(Activation.SHUFFLED, seed)
            )
            for seed in (17, 9026)
        }
        self.assertNotEqual(orders[17], orders[9026])
        for sequence in orders.values():
            self.assertGreater(len(set(sequence)), 1)
            for order in sequence:
                self.assertEqual(sorted(order), list(labels))

    def test_immediate_updates_change_decisions(self) -> None:
        f = simulate(Activation.IMMEDIATE, 17)
        r = simulate(Activation.IMMEDIATE_REVERSE, 17)
        self.assertNotEqual(f[0].plans, r[0].plans)
        for path, maximum, mismatches in ((f, 11100, 253), (r, 18384, 239)):
            scores = compare(reference(), path)
            self.assertEqual(scores.maximum, maximum)
            self.assertEqual(scores.mismatches, mismatches)
            self.assertEqual(scores.first, 1)

    def test_invalid_activation(self) -> None:
        with self.assertRaises(ValueError):
            simulate(Activation.FORWARD, -1)
        with self.assertRaises(ValueError):
            compare(reference(), ())


if __name__ == "__main__":
    main()
