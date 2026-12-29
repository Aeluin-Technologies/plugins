"""Capture stable Bazel evidence and produce per-function distribution reports."""

import ast
import json
import os
import sys
from dataclasses import asdict
from pathlib import Path

from check import LANGUAGES
from evidence import capture, open_evidence, source_fingerprint
from gate import DEPENDENCIES, blockers
from metrics import findings_for, measure, summarize


def sources(root: Path) -> list[str]:
    """Include every shipped implementation, deployment program and tracker."""
    return sorted(
        path.relative_to(root).as_posix()
        for plugin in DEPENDENCIES
        for path in (root / "plugins" / plugin).rglob("*")
        if path.is_file() and path.suffix in LANGUAGES
    )


def resource_only(root: Path, paths: list[str], plugin: str) -> bool:
    """A package containing only Python module documentation has no callables."""
    owned = [path for path in paths if path.startswith(f"plugins/{plugin}/")]
    return bool(owned) and all(
        path.endswith("/__init__.py")
        and all(
            isinstance(stmt, ast.Expr)
            and isinstance(stmt.value, ast.Constant)
            and isinstance(stmt.value.value, str)
            for stmt in ast.parse(
                (root / path).read_text(encoding="utf-8")
            ).body
        )
        for path in owned
    )


def main(args: list[str]) -> int:
    """Check evidence before publishing a measurement or interpreting thresholds."""
    root = Path(
        os.environ.get("BUILD_WORKSPACE_DIRECTORY", os.getcwd())
    ).resolve()
    paths = sources(root)
    if not paths:
        raise ValueError("Empty inventory")
    match args:
        case ["fingerprint"]:
            print(source_fingerprint(root, paths))
            return 0
        case ["capture", before, raw, events, output, execution_root]:
            receipt = capture(
                root,
                paths,
                Path(raw),
                Path(events).read_text(encoding="utf-8"),
                before,
                Path(output),
                (execution_root, "/buildbuddy-execroot"),
            )
            return receipt.exit_code
        case ["report", output]:
            directory = Path(output)
        case _:
            raise ValueError("Expected fingerprint, capture or report")
    receipt, lcov = open_evidence(root, paths, directory)
    roots = (root, *map(Path, receipt.execution_roots))
    metrics = measure(root, paths, lcov, roots)
    for plugin in DEPENDENCIES:
        entries = [
            m for m in metrics if m.path.startswith(f"plugins/{plugin}/")
        ]
        report = {
            "invocation": str(receipt.invocation),
            "source_sha256": receipt.source_sha256,
            "lcov_sha256": receipt.lcov_sha256,
            "components": summarize(entries),
            "functions": [asdict(metric) for metric in entries],
            "resource_only": resource_only(root, paths, plugin),
        }
        (directory / f"{plugin}.json").write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8"
        )
        if not entries and not resource_only(root, paths, plugin):
            raise ValueError(f"No functions measured for {plugin}")
    findings = findings_for(metrics)
    for finding in findings:
        print(f"{finding.path}:{finding.line} {finding.rule} {finding.detail}")
    return int(receipt.exit_code != 0 or bool(blockers(findings)))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
