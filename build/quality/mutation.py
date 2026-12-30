"""Run focused mutation probes in a disposable copy of the exact source tree."""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from gate import DEPENDENCIES


@dataclass(frozen=True)
class Probe:
    """Bind one semantic change to the test expected to detect it."""

    plugin: str
    path: str
    before: str
    after: str
    target: str
    test: str


ADMIN = "contentieux_administratif"
JUDICIAL = "contentieux_judiciaire"
PROBES = (
    Probe(
        "economics",
        "src/galadril_plugins/economics/handlers.py",
        "if sha256(raw).hexdigest() != capture.sha256:",
        "if sha256(raw).hexdigest() == '':",
        "//:test_economics_proposals",
        "test_reject_future_or_substituted_capture",
    ),
    Probe(
        "law",
        "src/galadril_plugins/law/pipelines/cases.py",
        '"title": opening.title',
        '"title": opening.title + "!"',
        "//:test_law_foundation",
        "test_only_the_reviewable_case_fields_survive",
    ),
    Probe(
        ADMIN,
        f"src/galadril_plugins/{ADMIN}/pipelines/evidence.py",
        "start_offset=str(reading.start_offset)",
        "start_offset=str(reading.start_offset + 1)",
        "//:test_law_evidence",
        "test_source_offsets_count_unicode_scalars_and_pin_the_exact_occurrence",
    ),
    Probe(
        JUDICIAL,
        f"src/galadril_plugins/{JUDICIAL}/plugin.json",
        '"requires_context": "contentieux_judiciaire.judiciaire",\n        "isolation": "sealed"',
        '"requires_context": "contentieux_judiciaire.judiciaire",\n        "isolation": "standard"',
        "//:test_judicial_contexts",
        "test_scoped_reviewers_and_legacy_aliases",
    ),
    Probe(
        "utils",
        "src/galadril_plugins/utils/pipelines/proposals.py",
        "UUID(hex=value).int == 0",
        "UUID(hex=value).int == 1",
        "//:test_utils_proposals",
        "test_message_keeps_occurrence_distinct_from_reused_header",
    ),
    Probe(
        "utils",
        "tracker/src/policy.rs",
        "if !peer.is_loopback()",
        "if peer.is_unspecified()",
        "//plugins/utils/tracker:tracker_test",
        "cloudflare_capture_requires_a_loopback_peer_and_one_valid_address",
    ),
)


def killed(status: int, output: str, expected: str) -> bool:
    """Accept only a test assertion on the expected behavior."""
    name = re.escape(expected)
    return status == 3 and bool(
        re.search(
            rf"FAIL: {name}\b[^\n]*\n(?:(?!\n={{20}}).)*?AssertionError:",
            output,
            re.DOTALL,
        )
        or re.search(
            rf"thread '[^']*{name}'(?: \(\d+\))? panicked at [^\n]*\nassertion failed:",
            output,
        )
    )


def run(root: Path, targets: list[str]) -> subprocess.CompletedProcess[str]:
    """Collect output in memory only, never archive transport diagnostics."""
    return subprocess.run(
        [
            os.environ.get("BAZEL", "bazel"),
            *os.environ.get("BAZEL_STARTUP", "").split(),
            "test",
            "--config=ci",
            "--noannounce_rc",
            "--color=no",
            "--nocache_test_results",
            "--test_output=errors",
            *targets,
        ],
        cwd=root,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        check=False,
    )


def qualify(root: Path, probes: list[Probe], output: Path) -> None:
    """Require a green baseline and a killed mutant for every selected probe."""
    if run(root, [probe.target for probe in probes]).returncode != 0:
        raise RuntimeError("Baseline failed before mutations")
    for probe in probes:
        source = root / "plugins" / probe.plugin / probe.path
        original = source.read_text(encoding="utf-8")
        if original.count(probe.before) != 1:
            raise ValueError(f"Stale mutation for {probe.path}")
        mutant = original.replace(probe.before, probe.after)
        source.write_text(mutant, encoding="utf-8")
        try:
            result = run(root, [probe.target])
        finally:
            source.write_text(original, encoding="utf-8")
        detected = killed(result.returncode, result.stdout, probe.test)
        report = {
            "test": probe.test,
            "target": probe.target,
            "plugin": probe.plugin,
            "source": probe.path,
            "killed": detected,
            "before": hashlib.sha256(original.encode()).hexdigest(),
            "after": hashlib.sha256(mutant.encode()).hexdigest(),
            "invocations": sorted(
                set(
                    re.findall(
                        r"app.buildbuddy.io/invocation/([a-f0-9-]{36})",
                        result.stdout,
                    )
                )
            ),
        }
        (output / (probe.test + ".json")).write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(report), flush=True)
        if not detected:
            raise RuntimeError(
                f"Mutation not proven killed for {probe.path} (exit {result.returncode})"
            )


def main(output: Path, selected: set[str]) -> None:
    """Prevent any mutation of a working checkout, even on interruption."""
    probes = [probe for probe in PROBES if probe.plugin in selected]
    if (
        not probes
        or {probe.plugin for probe in probes} != selected
        or not selected <= DEPENDENCIES.keys()
    ):
        raise ValueError("Missing or unknown mutation probe")
    output.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory() as work:
        root = Path(work) / "plugins"
        startup = os.environ.get("BAZEL_STARTUP", "")
        os.environ["BAZEL_STARTUP"] = f"{startup} --output_base={work}/output"
        shutil.copytree(
            Path.cwd(),
            root,
            ignore=shutil.ignore_patterns(
                ".git",
                ".venv",
                "bazel-*",
                "target",
                "dist",
                "__pycache__",
                ".bazelrc.local",
                ".ruff_cache",
            ),
            symlinks=True,
        )
        try:
            qualify(root, probes, output)
        finally:
            subprocess.run(
                [
                    os.environ.get("BAZEL", "bazel"),
                    *os.environ.get("BAZEL_STARTUP", "").split(),
                    "shutdown",
                ],
                cwd=root,
                check=False,
            )


if __name__ == "__main__":
    main(Path(sys.argv[1]), set(sys.argv[2:]))
