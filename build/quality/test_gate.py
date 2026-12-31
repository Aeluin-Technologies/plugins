"""Intentional violations for source identity, coverage and scope selection."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from evidence import capture, open_evidence, source_fingerprint
from gate import affected, blockers
from metrics import findings_for, measure
from mutation import killed


class Gate(unittest.TestCase):
    def test_infrastructure_failure_never_kills_a_mutation(self) -> None:
        failure = "FAIL: test_fields (suite.Test.test_fields)\nAssertionError: expected fields"
        rust = "thread 'policy::tests::origin' (15) panicked at src/policy.rs:82:9:\nassertion failed: capture(...)"
        self.assertTrue(killed(3, rust, "origin"))
        self.assertTrue(killed(3, failure, "test_fields"))
        self.assertFalse(killed(0, failure, "test_fields"))
        self.assertFalse(killed(1, failure, "test_fields"))
        self.assertFalse(killed(3, "test_fields timed out", "test_fields"))
        self.assertFalse(killed(3, failure, "test_other"))

    def test_dependency_expansion(self) -> None:
        self.assertEqual(
            affected(["plugins/economics/src/module.py"]), {"economics"}
        )
        self.assertEqual(
            affected(["plugins/law/src/module.py"]),
            {
                "law",
                "contentieux_administratif",
                "contentieux_judiciaire",
            },
        )
        self.assertEqual(
            affected(["plugins/utils/tracker/src/main.rs"]), {"utils"}
        )
        self.assertEqual(
            len(affected(["plugins/tests/test_host_lifecycle.py"])), 5
        )
        self.assertEqual(len(affected(["uv.lock"])), 5)
        self.assertEqual(len(affected([])), 5)

    def test_missing_and_high_crap_block_delivery(self) -> None:
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "worker.py").write_text(
                "def check(x):\n"
                + "".join(f"    if x == {i}: return True\n" for i in range(7))
                + "    return False\n\ndef unseen():\n    return 0\n",
                encoding="utf-8",
            )
            lcov = "SF:worker.py\nDA:2,0\nend_of_record\n"
            metrics = measure(root, ["worker.py"], lcov, (root,))
            self.assertEqual(
                {f.rule for f in blockers(findings_for(metrics))},
                {"crap-block", "coverage-missing"},
            )

    def test_source_and_report_identity(self) -> None:
        with TemporaryDirectory() as folder:
            root = Path(folder)
            src = root / "worker.py"
            src.write_text("def run(): return 1\n", encoding="utf-8")
            paths = [src.name]
            fingerprint = source_fingerprint(root, paths)
            report = root / "raw.lcov"
            report.write_text(
                "SF:worker.py\nDA:1,1\nend_of_record\n", encoding="utf-8"
            )
            events = (
                '{"started":{"uuid":"00000000-0000-4000-8000-000000000001","command":"coverage","buildToolVersion":"9.3.0"}}\n'
                '{"finished":{"exitCode":{"code":0}},"lastMessage":true}\n'
            )
            capture(root, paths, report, events, fingerprint, root)
            open_evidence(root, paths, root)
            src.write_text("def run(): return 2\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "sources"):
                open_evidence(root, paths, root)
            (root / "coverage.lcov").write_bytes(b"altered")
            with self.assertRaisesRegex(ValueError, "LCOV"):
                open_evidence(root, paths, root)


if __name__ == "__main__":
    unittest.main()
