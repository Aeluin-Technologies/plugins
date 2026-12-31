"""Recompile the coupled schedule and submit invalid variants to native GOL."""

import re
import subprocess
import sys
from pathlib import Path

from generate import BASE, recipe
from link import verify_plan


def verify(compiler: Path) -> None:
    """Compare the effective program byte-for-byte before accepting the archive."""
    raw = recipe()
    command = [compiler, "--effective"]
    program = subprocess.run(
        command, input=raw, capture_output=True, check=True, timeout=10
    )
    verify_plan(program.stdout)
    if program.stdout != (BASE / "plan.json").read_bytes():
        raise ValueError("Archived compilation differs")
    before, marker, after = raw.rpartition(b'"shift":-1')
    if not before or not marker:
        raise ValueError("Missing second debt read")
    invalid = {
        "immediate cycle": before + b'"shift":0' + after,
        "unbound history": re.sub(rb'"history":"[a-f0-9]{64}",', b"", raw),
        "unversioned contributor": raw.replace(
            b'"version":"0.1.0"', b'"version":""'
        ),
        "frequency mismatch": raw.replace(b'"annual"', b'"quarterly"', 1),
    }
    expected = {
        "immediate cycle": b"Error: Cycle",
        "unbound history": b"Error: Contract",
        "unversioned contributor": b"Error: Syntax",
        "frequency mismatch": b"Error: Contract",
    }
    for reason, payload in invalid.items():
        check = subprocess.run(
            command, input=payload, capture_output=True, timeout=10
        )
        if (
            payload == raw
            or check.returncode <= 0
            or check.stdout
            or check.stderr.strip() != expected[reason]
        ):
            raise ValueError("Expected compilation rejection for " + reason)
        print(reason, check.stderr.decode().strip()[:100])


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
