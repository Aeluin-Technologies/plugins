"""Round-trip a typed economics proposal through the native model."""

import asyncio
import sys
import tempfile
from pathlib import Path

from galadril_plugins.economics.abm.qualification import experiment, verify
from reference import execute


def main() -> None:
    """Check native reference behavior and the Python observation decoder."""
    job = asyncio.run(experiment())
    with tempfile.TemporaryDirectory() as directory:
        receipt = execute(
            Path(directory),
            "beforeit",
            Path(sys.argv[2]),
            list(map(Path, sys.argv[3:])),
            job.arguments(),
        )
    verify(job, receipt)


if __name__ == "__main__":
    main()
