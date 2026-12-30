"""Regression cases for materialized production and withdrawal evidence."""

import unittest
from pathlib import Path
from unittest.mock import patch

from effective import Certificate, Materialized, evaluate, recipe


class EffectiveTest(unittest.TestCase):
    def test_archive_matches_compiler_output(self) -> None:
        for name in ("baseline", "candidate"):
            raw = Path(__file__).with_name(name + ".cert").read_bytes()
            archived = Certificate.model_validate_json(raw)
            self.assertEqual(
                archived,
                Materialized.model_validate_json(
                    self.fixture(name)
                ).certificate,
            )

    def test_solved_equations(self) -> None:
        for name, count in (("baseline", 4000), ("candidate", 4500)):
            with self.subTest(name=name):
                observed, error = evaluate(name, self.fixture(name))
                self.assertEqual(observed, count)
                self.assertLess(error, 1e-10)

    def test_no_substitution(self) -> None:
        with self.assertRaises(ValueError):
            evaluate("candidate", self.fixture("baseline"))
        with self.assertRaises(ValueError):
            recipe("fallback")

    def test_identity_before_residuals(self) -> None:
        raw = self.fixture("candidate")
        begin = raw.index(
            b'"expression":[', raw.index(b'"output":"economics.y"')
        ) + len(b'"expression":')
        end = raw.index(b"]", begin) + 1
        variants = (
            raw[:begin] + b'[{"ref":"economics.y","shift":0}]' + raw[end:],
            raw.replace(b'"constraint"', b'"objective"', 1),
            raw.replace(b'"obligations":{', b'"obligations":{"foreign":[],', 1),
            raw.replace(b'"sha256":"cf', b'"sha256":"00', 1),
        )
        for changed in variants:
            self.assertNotEqual(changed, raw)
            with self.assertRaises(ValueError):
                evaluate("candidate", changed)
        with patch("effective.specification", return_value=b"{}"):
            with self.assertRaises(ValueError):
                recipe("candidate")
            with self.assertRaises(ValueError):
                evaluate("candidate", raw)

    def test_tampering(self) -> None:
        raw = self.fixture("candidate")
        for initial, modified in (
            (b'"shift":-1', b'"shift":1'),
            (b'"value":0.1}', b'"value":0.2}'),
            (
                b'"energy":["economics.solve","energy.production"]',
                b'"energy":[]',
            ),
            (b'"economics.growth"', b'"energy.solve"'),
            (b'"op":"mul"', b'"op":"div"'),
        ):
            with self.subTest(pattern=initial):
                changed = raw.replace(initial, modified, 1)
                self.assertNotEqual(changed, raw)
                with self.assertRaises(ValueError):
                    evaluate("candidate", changed)

    @staticmethod
    def fixture(name: str) -> bytes:
        return Path(__file__).with_name(name + ".json").read_bytes()


if __name__ == "__main__":
    unittest.main()
