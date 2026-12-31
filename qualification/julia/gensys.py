"""Run FRBNY's fixed source solver against same-commit institutional fixtures."""

import sys
import tempfile
from pathlib import Path

from runtime import install

from qualification.dsge.frbny_gensys import qualify

if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        archive, script, solver, inputs, transition = (
            Path(arg).absolute() for arg in sys.argv[1:]
        )
        binary, env = install(Path(directory), archive)
        qualify(binary, env, script, solver, inputs, transition)
