"""Reproduce the audited linear replication with the native Linux preprocessor."""

import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

from galadril_plugins.economics.dynare import (
    Acquisition,
    compare,
    export_model,
    guest,
    import_model,
    solve,
)

OUTPUTS = (
    "c6b0dc74d7b26390c089794d6d49e09a1527dc0a3d688e95cd38f959f2ed2fa8",
    "b66f61f2fa81c98ee3213e86bc5b1d67927332d416896285f0e256c473dfcae8",
    "665d24177d96713397a2d7298666f633fd42581e9c63700f584f451acd756fa2",
)


def workspace(*, dir: str) -> tempfile.TemporaryDirectory[str]:
    """Create a fresh BuildBuddy workspace in place of the guest mount."""
    if dir != "/work":
        raise ValueError("Unexpected guest mount point")
    return tempfile.TemporaryDirectory()


def replicate(binary: Path, source: Path) -> None:
    """Check capture parity and a fresh export across isolated working directories."""
    with (
        patch.object(guest, "_BINARY", binary.resolve(strict=True)),
        patch.object(guest, "TemporaryDirectory", workspace),
    ):
        capture = guest.preprocess(Acquisition.capture(source.read_bytes()))
        assert capture.pins[2:] == OUTPUTS, capture.pins[2:]
        model = import_model(capture, sw2007_initial=True)
        assert len(model.rows) == 40 and len(model.shocks) == 7
        policy = solve(model)
        errors = compare(policy)
        print(errors)
        assert policy.equilibrium.radius < 1
        for error in (
            model.jacobian_error,
            policy.steady_residual,
            policy.equilibrium.residual,
            errors.transition,
            errors.impact,
            errors.steady,
            errors.irf,
            errors.forecast,
        ):
            assert 0 <= error < 1e-8, error
        restored = import_model(
            guest.preprocess(Acquisition.capture(export_model(model)))
        )
        assert model.variables == restored.variables
        assert model.shocks == restored.shocks
        assert model.deviations == restored.deviations
        other = solve(restored)
        assert policy.steady == other.steady
        assert policy.transition == other.transition
        assert policy.impact == other.impact


if __name__ == "__main__":
    replicate(Path(sys.argv[1]), Path(sys.argv[2]))
